% =====================================================================
% Модульные тесты базы знаний (plunit).
% Запуск:  swipl -g "run_tests,halt" music.pl tests.pl
% =====================================================================
:- encoding(utf8).
:- use_module(library(plunit)).

:- begin_tests(kb_integrity).
test(no_problems) :- check_kb(P), assertion(P == []).
test(every_leaf_has_rules, [forall(leaf_genre(G))]) :-
    once(rule(_, genre(G), _, CF, _)), CF > 0.
test(no_rule_cycles) :-
    \+ ( rule(_, C, Conds, _, _), concept_level(C, L),
         cond_atom(Conds, D), concept_level(D, LD), LD >= L ).
:- end_tests(kb_integrity).

:- begin_tests(taxonomy).
test(is_a_transitive) :- is_a(bebop, popular_music).
test(is_a_not_reflexive, [fail]) :- is_a(jazz, jazz).
test(path) :- genre_path(heavy_metal, P), P == [music, popular_music, rock, heavy_metal].
test(common_ancestor) :- common_ancestor(bebop, hard_rock, A), A == popular_music.
test(leaves_of_jazz) :- leaves_under(jazz, L), msort(L, S), S == [bebop, cool_jazz, swing].
:- end_tests(taxonomy).

:- begin_tests(frames).
test(own_slot) :- get_slot(baroque, typical_ensemble, V, Src), V == chamber, Src == baroque.
test(inherited_slot) :- get_slot(romanticism, typical_ensemble, V, Src),
    V == orchestra_ens, Src == academic_music.
test(exception_overrides) :- get_slot(bebop, improvisation, V), V == yes.
test(default_from_root) :- get_slot(house, improvisation, V), V == no.
:- end_tests(frames).

:- begin_tests(cf).
test(combine_pos) :- cf_combine(0.6, 0.5, C), abs(C - 0.8) < 1e-9.
test(combine_neg) :- cf_combine(-0.6, -0.5, C), abs(C + 0.8) < 1e-9.
test(combine_mixed) :- cf_combine(0.8, -0.4, C), abs(C - 0.6667) < 1e-3.
test(combine_commutative) :- cf_combine(0.3, -0.7, A), cf_combine(-0.7, 0.3, B), abs(A - B) < 1e-9.
:- end_tests(cf).

:- begin_tests(inference).
test(bebop) :- load_track(23), classify([g(G, _)|_]), G == bebop.
test(baroque) :- load_track(1), classify([g(G, _)|_]), G == baroque.
test(ambient) :- load_track(59), classify([g(G, _)|_]), G == ambient.
% Прямой и обратный вывод обязаны давать одинаковый результат.
test(forward_equals_backward, [forall(member(Id, [1, 12, 23, 39, 47, 56, 62, 68]))]) :-
    load_track(Id), classify(backward, B), classify(forward, F),
    assertion(B == F).
% Отрицательное правило снижает уверенность.
test(negative_evidence) :-
    load_track(1), backward(genre(baroque), C1, _),
    add_trait(chromatic_harmony), backward(genre(baroque), C2, _),
    assertion(C2 < C1).
% Неполные данные: без года вывод всё равно возможен.
test(missing_year) :-
    load_track(43), user:retract(case_value(year, _)), reset_inference,
    classify([g(G, _)|_]), G == heavy_metal.
test(explain_nonempty) :- load_track(23), explain(genre(bebop), L), length(L, N), N > 3.
test(hybrid_veto) :-
    load_track(59), user:assertz(ml_prob(techno, 0.9)),
    hybrid_score(techno, F, R, _), assertion(R =< -0.5), assertion(F =< 0).
:- end_tests(inference).

:- begin_tests(semnet).
test(path_exists) :- path(bebop, heavy_metal, P), P \== [].
test(influence_chain) :- once(influence_chain(baroque, romanticism, C)), C == [baroque, classicism, romanticism].
test(similarity_self) :- similarity(techno, techno, S, _), S =:= 1.
:- end_tests(semnet).
