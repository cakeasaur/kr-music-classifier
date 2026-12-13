% =====================================================================
% Машина логического вывода.
%   * обратный вывод (от цели к фактам) с мемоизацией;
%   * прямой вывод (от фактов к заключениям) по уровням понятий;
%   * коэффициенты уверенности и их комбинирование по схеме MYCIN;
%   * гибридный вывод: правила + вероятности модели машинного обучения;
%   * модуль объяснений: «как получено» и «почему не получено».
% =====================================================================
:- encoding(utf8).

:- dynamic case_fact/3.     % case_fact(instr|trait, Код, КУ)
:- dynamic case_value/2.    % case_value(bpm|year|mode|energy|acoustic|duration, Значение)
:- dynamic memo/3.          % memo(Понятие, КУ, Доказательство) - кэш обратного вывода
:- dynamic wm/3.            % wm(Понятие, КУ, Сработавшие) - рабочая память прямого вывода
:- dynamic agenda_log/4.    % agenda_log(Шаг, Правило, Понятие, Вклад)
:- dynamic ml_prob/2.       % ml_prob(Жанр, Вероятность) - передаётся из Python
:- dynamic counter/2.
:- dynamic infer_mode/1.

% Порог, начиная с которого условие считается выполненным
% (как в MYCIN: 0,2).
threshold(0.2).
% Вес модели машинного обучения в гибридном выводе.
ml_weight(0.7).
% Порог отрицательной уверенности правил, при котором жанр
% исключается независимо от мнения модели (вето).
veto_threshold(-0.5).

infer_mode(backward).

% ---------------------------------------------------------------------
% Работа со случаем (описанием произведения)
% ---------------------------------------------------------------------
clear_case :-
    retractall(case_fact(_, _, _)),
    retractall(case_value(_, _)),
    retractall(ml_prob(_, _)),
    reset_inference.

reset_inference :-
    retractall(memo(_, _, _)),
    retractall(wm(_, _, _)),
    retractall(agenda_log(_, _, _, _)),
    retractall(counter(_, _)).

add_instr(I)        :- add_instr(I, 1.0).
add_instr(I, CF)    :- assertz(case_fact(instr, I, CF)), reset_inference.
add_trait(T)        :- add_trait(T, 1.0).
add_trait(T, CF)    :- assertz(case_fact(trait, T, CF)), reset_inference.
set_value(K, V)     :- retractall(case_value(K, _)), assertz(case_value(K, V)), reset_inference.

% load_track(Ид): перенести признаки произведения из каталога в случай.
load_track(Id) :-
    clear_case,
    forall(track_value(Id, K, V), assertz(case_value(K, V))),
    forall(track_instr(Id, I), assertz(case_fact(instr, I, 1.0))),
    forall(track_trait(Id, T), assertz(case_fact(trait, T, 1.0))).

% ---------------------------------------------------------------------
% Счётчики (для экспериментов: сколько правил проверено)
% ---------------------------------------------------------------------
inc(Name) :-
    ( retract(counter(Name, N)) -> N1 is N + 1 ; N1 = 1 ),
    assertz(counter(Name, N1)).
count(Name, N) :- ( counter(Name, N) -> true ; N = 0 ).

% ---------------------------------------------------------------------
% Комбинирование коэффициентов уверенности (MYCIN)
% ---------------------------------------------------------------------
cf_combine(A, B, C) :- A >= 0, B >= 0, !, C is A + B * (1 - A).
cf_combine(A, B, C) :- A < 0, B < 0, !, C is A + B * (1 + A).
cf_combine(A, B, C) :-
    M is min(abs(A), abs(B)),
    ( M =:= 1 -> C = 0 ; C is (A + B) / (1 - M) ).

cf_combine_list([], 0).
cf_combine_list([X|Xs], C) :- foldl([B, A0, A1]>>cf_combine(A0, B, A1), Xs, X, C).

% ---------------------------------------------------------------------
% Оценка элементарных условий.
% prove(Условие, КУ, Доказательство)
% ---------------------------------------------------------------------
prove(Conds, CF, and(Ps)) :-
    is_list(Conds), !,
    maplist(prove, Conds, CFs, Ps),
    ( CFs == [] -> CF = 1.0 ; min_list(CFs, CF) ).
prove(any(Alts), CF, any(Best)) :- !,
    maplist(prove, Alts, CFs, Ps),
    pairs_keys_values(Pairs, CFs, Ps),
    max_member(CF-Best, Pairs).
prove(not(C), CF, not(P, CF0)) :- !,
    prove(C, CF0, P),
    threshold(Th),
    ( CF0 >= Th -> CF = 0.0 ; CF = 1.0 ).
prove(has(I), CF, fact(has(I), CF)) :- !,
    ( case_fact(instr, I, CF) -> true ; CF = 0.0 ).
prove(trait(T), CF, fact(trait(T), CF)) :- !,
    ( case_fact(trait, T, CF) -> true ; CF = 0.0 ).
prove(mode(M), CF, value(mode, V, CF)) :- !,
    ( case_value(mode, V) -> ( V == M -> CF = 1.0 ; CF = 0.0 )
    ; V = unknown, CF = 0.0 ).
prove(bpm(A, B), CF, value(bpm(A, B), V, CF)) :- !, range_cf(bpm, A, B, V, CF).
prove(year(A, B), CF, value(year(A, B), V, CF)) :- !, range_cf(year, A, B, V, CF).
prove(energy(Op, X), CF, value(energy(Op, X), V, CF)) :- !, cmp_cf(energy, Op, X, V, CF).
prove(acoustic(Op, X), CF, value(acoustic(Op, X), V, CF)) :- !, cmp_cf(acoustic, Op, X, V, CF).
prove(C, CF, P) :-
    derived_concept(C), !,
    infer_mode(Mode),
    derived_cf(Mode, C, CF, P).

range_cf(K, A, B, V, CF) :-
    ( case_value(K, V) -> ( V >= A, V =< B -> CF = 1.0 ; CF = 0.0 )
    ; V = unknown, CF = 0.0 ).

cmp_cf(K, Op, X, V, CF) :-
    ( case_value(K, V) ->
        ( Op == (>=) -> ( V >= X -> CF = 1.0 ; CF = 0.0 )
        ; ( V =< X -> CF = 1.0 ; CF = 0.0 ) )
    ; V = unknown, CF = 0.0 ).

% В обратном режиме выводимое понятие доказывается рекурсивно,
% в прямом - берётся из рабочей памяти.
derived_cf(backward, C, CF, P) :- backward(C, CF, P).
derived_cf(forward, C, CF, wm_ref(C, CF)) :-
    ( wm(C, CF, _) -> true ; CF = 0.0 ).

% ---------------------------------------------------------------------
% Применение правила: КУ заключения = КУ правила * КУ условий,
% если условия выполнены не ниже порога.
% ---------------------------------------------------------------------
apply_rule(Id, Conds, RCF, Contribution, fired(Id, RCF, CCF, Contribution, P)) :-
    inc(rule_checks),
    prove(Conds, CCF, P),
    threshold(Th),
    CCF >= Th,
    Contribution is RCF * CCF.

% ---------------------------------------------------------------------
% ОБРАТНЫЙ ВЫВОД: от гипотезы к фактам.
% backward(Понятие, КУ, Доказательство)
% ---------------------------------------------------------------------
backward(C, CF, P) :-
    memo(C, CF, P), !.
backward(C, CF, concl(C, CF, Fired)) :-
    inc(goals),
    findall(Contr-F,
            ( rule(Id, C, Conds, RCF, _),
              apply_rule(Id, Conds, RCF, Contr, F) ),
            Pairs),
    pairs_keys_values(Pairs, Contrs, Fired),
    ( Contrs == [] -> CF = 0.0 ; cf_combine_list(Contrs, CF) ),
    assertz(memo(C, CF, concl(C, CF, Fired))).

% ---------------------------------------------------------------------
% ПРЯМОЙ ВЫВОД: от фактов к заключениям.
% Правила перебираются по уровням понятий; на каждом уровне все
% применимые правила срабатывают, вклады в одно заключение
% комбинируются, результат заносится в рабочую память.
% ---------------------------------------------------------------------
% Режим возвращается в backward и при исключении внутри вывода,
% иначе следующий обратный вывод читал бы пустую рабочую память.
forward_chain :-
    reset_inference,
    nb_setval(step, 0),
    findall(L, concept_level(_, L), Ls0), sort(Ls0, Levels),
    setup_call_cleanup(
        ( retractall(infer_mode(_)), assertz(infer_mode(forward)) ),
        forall(member(L, Levels), forward_level(L)),
        ( retractall(infer_mode(_)), assertz(infer_mode(backward)) )).

forward_level(L) :-
    findall(C-(Contr-F),
            ( rule(Id, C, Conds, RCF, _),
              concept_level(C, L),
              apply_rule(Id, Conds, RCF, Contr, F),
              log_step(Id, C, Contr) ),
            Firings),
    findall(C, member(C-_, Firings), Cs0), sort(Cs0, Cs),
    forall(member(C, Cs),
           ( findall(Contr-F, member(C-(Contr-F), Firings), Pairs),
             pairs_keys_values(Pairs, Contrs, Fs),
             cf_combine_list(Contrs, CF),
             assertz(wm(C, CF, Fs)) )).

log_step(Id, C, Contr) :-
    nb_getval(step, S0), S is S0 + 1, nb_setval(step, S),
    assertz(agenda_log(S, Id, C, Contr)).

% ---------------------------------------------------------------------
% Классификация
% ---------------------------------------------------------------------
% genre_cf(Mode, Жанр, КУ) для листового жанра.
genre_cf(backward, G, CF) :- backward(genre(G), CF, _).
genre_cf(forward, G, CF)  :- ( wm(genre(G), CF, _) -> true ; CF = 0.0 ).

% classify(Режим, Ранжированный список g(Жанр, КУ)) - только КУ > 0.
classify(Mode, Ranked) :-
    ( Mode == forward -> forward_chain ; true ),
    findall(CF-G, ( leaf_genre(G), genre_cf(Mode, G, CF), CF > 0 ), Pairs),
    sort(1, @>=, Pairs, Sorted),
    findall(g(G, CF), member(CF-G, Sorted), Ranked).

classify(Ranked) :- classify(backward, Ranked).

% best_genre(Жанр, КУ, Путь) - лучший жанр и его место в таксономии.
best_genre(G, CF, Path) :-
    classify(backward, [g(G, CF)|_]),
    genre_path(G, Path).

% node_cf(Узел, КУ): уверенность для внутреннего узла таксономии -
% максимум по листьям его поддерева (жанр «джаз» не менее уверен,
% чем его лучший подвид).
node_cf(Node, CF) :-
    leaves_under(Node, Leaves),
    findall(C, ( member(L, Leaves), backward(genre(L), C, _) ), Cs),
    ( Cs == [] -> CF = 0.0 ; max_list(Cs, CF) ).

% Остальные оси классификации: эпоха, темп, звучание, состав, идиома,
% настроение. axis_values(Ось, [Значение-КУ]) по убыванию КУ.
axis(era). axis(tempo). axis(sound). axis(ensemble). axis(idiom). axis(mood).

axis_values(Axis, Sorted) :-
    findall(V, ( rule(_, C, _, _, _), C =.. [Axis, V] ), Vs0), sort(Vs0, Vs),
    findall(CF-V, ( member(V, Vs), C =.. [Axis, V], backward(C, CF, _), CF > 0 ), Pairs),
    sort(1, @>=, Pairs, Sorted).

describe_case(Desc) :-
    findall(Axis-Values, ( axis(Axis), axis_values(Axis, Values) ), Desc).

% ---------------------------------------------------------------------
% ГИБРИДНЫЙ ВЫВОД
% Модель машинного обучения выдаёт вероятности ml_prob(Жанр, P).
% Вероятность переводится в КУ (P * вес модели) и комбинируется
% с КУ правил по MYCIN. Если правила дают сильное свидетельство
% против жанра (КУ <= порога вето), жанр исключается.
% ---------------------------------------------------------------------
hybrid_score(G, Final, RuleCF, MLCF) :-
    leaf_genre(G),
    backward(genre(G), RuleCF, _),
    ( ml_prob(G, P) -> true ; P = 0.0 ),
    ml_weight(W),
    MLCF is P * W,
    veto_threshold(V),
    (   RuleCF =< V
    ->  Final = RuleCF
    ;   cf_combine(RuleCF, MLCF, Final)
    ).

hybrid_classify(Ranked) :-
    findall(F-h(G, F, R, M),
            ( hybrid_score(G, F, R, M), F > 0 ),
            Pairs),
    sort(1, @>=, Pairs, Sorted),
    pairs_values(Sorted, Ranked).

% ---------------------------------------------------------------------
% МОДУЛЬ ОБЪЯСНЕНИЙ
% explain(Понятие, Строки): как получено заключение (дерево вывода).
% ---------------------------------------------------------------------
explain(C, Lines) :-
    backward(C, CF, concl(C, CF, Fired)),
    concept_text(C, CT),
    fmt(Head, '~w: КУ = ~2f', [CT, CF]),
    nb_setval(explained, []),
    (   Fired == []
    ->  Lines = [Head, '  ни одно правило не сработало']
    ;   foldl(explain_fired(1), Fired, [Head], Rev),
        reverse(Rev, Lines)
    ).

explain_fired(Depth, fired(Id, RCF, CCF, Contr, P), Acc0, Acc) :-
    rule(Id, _, _, _, Text),
    indent(Depth, Ind),
    ( RCF < 0 -> Sign = 'ПРОТИВ' ; Sign = 'ЗА' ),
    fmt(L, '~w~w [~w] ~w (КУ правила ~2f * условия ~2f = ~2f)',
        [Ind, Sign, Id, Text, RCF, CCF, Contr]),
    D1 is Depth + 1,
    explain_proof(D1, P, [L|Acc0], Acc).

explain_proof(D, and(Ps), A0, A) :- !, foldl(explain_proof(D), Ps, A0, A).
explain_proof(D, any(P), A0, A)  :- !, explain_proof(D, P, A0, A).
explain_proof(D, not(P, CF0), A0, [L|A0]) :- !,
    proof_text(P, T), indent(D, Ind),
    fmt(L, '~w+ отсутствует: ~w (КУ ~2f)', [Ind, T, CF0]).
explain_proof(D, fact(F, CF), A0, [L|A0]) :- !,
    proof_text(fact(F, CF), T), indent(D, Ind),
    fmt(L, '~w+ факт: ~w', [Ind, T]).
explain_proof(D, value(Cond, V, _), A0, [L|A0]) :- !,
    cond_text(Cond, CT), indent(D, Ind),
    fmt(L, '~w+ ~w (значение: ~w)', [Ind, CT, V]).
explain_proof(D, concl(C, CF, _), A0, [L|A0]) :-
    nb_getval(explained, Done), memberchk(C, Done), !,
    concept_text(C, CT), indent(D, Ind),
    fmt(L, '~w+ выведено: ~w (КУ ~2f) - см. выше', [Ind, CT, CF]).
explain_proof(D, concl(C, CF, Fired), A0, A) :- !,
    nb_getval(explained, Done), nb_setval(explained, [C|Done]),
    concept_text(C, CT), indent(D, Ind),
    fmt(L, '~w+ выведено: ~w (КУ ~2f)', [Ind, CT, CF]),
    D1 is D + 1,
    include([fired(_, R, _, _, _)]>>(R > 0), Fired, Pos),
    foldl(explain_fired(D1), Pos, [L|A0], A).
explain_proof(D, wm_ref(C, CF), A0, [L|A0]) :- !,
    concept_text(C, CT), indent(D, Ind),
    fmt(L, '~w+ из рабочей памяти: ~w (КУ ~2f)', [Ind, CT, CF]).
explain_proof(_, none, A, A).

% why_not(Жанр, Строки): почему жанр НЕ получен (или получен слабо) -
% какие условия правил «за» не выполнены.
why_not(G, Lines) :-
    backward(genre(G), CF, _),
    name_of(G, GN),
    fmt(Head, 'Жанр «~w»: итоговый КУ = ~2f', [GN, CF]),
    findall(Ls,
            ( rule(Id, genre(G), Conds, RCF, Text), RCF > 0,
              rule_status(Id, Conds, Text, Ls) ),
            Groups),
    append(Groups, Body),
    findall(L,
            ( rule(Id, genre(G), Conds, RCF, Text), RCF < 0,
              prove(Conds, CCF, _), threshold(Th), CCF >= Th,
              fmt(L, '  ПРОТИВ [~w] ~w (КУ ~2f)', [Id, Text, RCF]) ),
            Against),
    append([[Head], Body, Against], Lines).

rule_status(Id, Conds, Text, [L|Missing]) :-
    prove(Conds, CCF, _), threshold(Th),
    (   CCF >= Th
    ->  fmt(L, '  [~w] сработало: ~w', [Id, Text]), Missing = []
    ;   fmt(L, '  [~w] не сработало: ~w', [Id, Text]),
        findall(M,
                ( member(C, Conds), prove(C, CF1, _), CF1 < Th,
                  cond_text(C, CT), fmt(M, '      - не выполнено: ~w', [CT]) ),
                Missing)
    ).

% ---------------------------------------------------------------------
% Текстовые формы условий и понятий
% ---------------------------------------------------------------------
concept_text(genre(G), T)    :- !, name_of(G, N), fmt(T, 'жанр «~w»', [N]).
concept_text(era(E), T)      :- !, name_of(E, N), fmt(T, '~w', [N]).
concept_text(tempo(X), T)    :- !, name_of(X, N), fmt(T, 'темп ~w', [N]).
concept_text(sound(X), T)    :- !, name_of(X, N), fmt(T, '~w', [N]).
concept_text(ensemble(X), T) :- !, name_of(X, N), fmt(T, 'состав: ~w', [N]).
concept_text(idiom(X), T)    :- !, name_of(X, N), fmt(T, '~w', [N]).
concept_text(mood(X), T)     :- !, name_of(X, N), fmt(T, 'настроение: ~w', [N]).
concept_text(C, T)           :- term_to_atom(C, T).

proof_text(fact(has(I), _), T)   :- !, name_of(I, N), fmt(T, 'инструмент «~w»', [N]).
proof_text(fact(trait(X), _), T) :- !, name_of(X, N), fmt(T, 'приём «~w»', [N]).
proof_text(concl(C, _, _), T)    :- !, concept_text(C, T).
proof_text(wm_ref(C, _), T)      :- !, concept_text(C, T).
proof_text(value(C, _, _), T)    :- !, cond_text(C, T).
proof_text(any(P), T)            :- !, proof_text(P, T).
proof_text(P, T)                 :- term_to_atom(P, T).

cond_text(has(I), T)         :- !, name_of(I, N), fmt(T, 'инструмент «~w»', [N]).
cond_text(trait(X), T)       :- !, name_of(X, N), fmt(T, 'приём «~w»', [N]).
cond_text(mode(M), T)        :- !, name_of(M, N), fmt(T, 'лад: ~w', [N]).
cond_text(bpm(A, B), T)      :- !, fmt(T, 'темп ~w-~w уд/мин', [A, B]).
cond_text(year(A, B), T)     :- !, fmt(T, 'год ~w-~w', [A, B]).
cond_text(energy(Op, X), T)  :- !, fmt(T, 'энергия ~w ~w', [Op, X]).
cond_text(acoustic(Op, X), T):- !, fmt(T, 'акустичность ~w ~w', [Op, X]).
cond_text(not(C), T)         :- !, cond_text(C, CT), fmt(T, 'нет: ~w', [CT]).
cond_text(any(Cs), T)        :- !, maplist(cond_text, Cs, Ts),
                                atomic_list_concat(Ts, ' или ', J), fmt(T, '(~w)', [J]).
cond_text(C, T)              :- derived_concept(C), !, concept_text(C, T).
cond_text(C, T)              :- term_to_atom(C, T).

indent(D, Ind) :- N is D * 2, length(Cs, N), maplist(=(' '), Cs), atom_chars(Ind, Cs).

fmt(Atom, F, Args) :- format(atom(Atom), F, Args).
