% =====================================================================
% Интерфейс для Python (PySWIP).
% PySWIP возвращает составные термы строками, поэтому здесь результаты
% разворачиваются в плоские списки атомов и чисел.
% =====================================================================
:- encoding(utf8).

py_classify(Mode, Genres, CFs) :-
    classify(Mode, R),
    findall(G, member(g(G, _), R), Genres),
    findall(C, member(g(_, C), R), CFs).

py_hybrid(Genres, Finals, RuleCFs, MLCFs) :-
    hybrid_classify(R),
    findall(G, member(h(G, _, _, _), R), Genres),
    findall(F, member(h(_, F, _, _), R), Finals),
    findall(X, member(h(_, _, X, _), R), RuleCFs),
    findall(M, member(h(_, _, _, M), R), MLCFs).

py_rule_scores(Genres, CFs) :-
    findall(G, leaf_genre(G), Genres),
    findall(C, ( leaf_genre(G), backward(genre(G), C, _) ), CFs).

py_axis(Axis, Values, Names, CFs) :-
    axis_values(Axis, Sorted),
    findall(V, member(_-V, Sorted), Values),
    findall(N, ( member(_-V, Sorted), name_of(V, N) ), Names),
    findall(C, member(C-_, Sorted), CFs).

py_stats(RuleChecks, Goals) :- count(rule_checks, RuleChecks), count(goals, Goals).

py_agenda(Steps, Rules, Concepts, Contribs) :-
    findall(S, agenda_log(S, _, _, _), Steps),
    findall(R, agenda_log(_, R, _, _), Rules),
    findall(T, ( agenda_log(_, _, C, _), concept_text(C, T) ), Concepts),
    findall(X, agenda_log(_, _, _, X), Contribs).

py_set_ml(Genres, Probs) :-
    retractall(ml_prob(_, _)),
    forall(nth1(I, Genres, G), ( nth1(I, Probs, P), assertz(ml_prob(G, P)) )).

py_path(Genre, Path, Names) :-
    genre_path(Genre, Path),
    maplist(name_of, Path, Names).

py_frame(Genre, Slots, Values, Sources) :-
    describe_frame(Genre, Pairs),
    findall(S, member(S-_-_, Pairs), Slots),
    findall(T, ( member(_-V-_, Pairs), value_text(V, T) ), Values),
    findall(Src, member(_-_-Src, Pairs), Sources).

value_text(L, T) :- is_list(L), !, maplist(value_text, L, Ts), atomic_list_concat(Ts, ', ', T).
value_text(range(A, B), T) :- !, format(atom(T), '~w-~w уд/мин', [A, B]).
value_text(yes, 'да') :- !.
value_text(no, 'нет') :- !.
value_text(none, 'нет выраженного темпа') :- !.
value_text(any, 'любой') :- !.
value_text(V, T) :- atom(V), !, name_of(V, T).
value_text(V, V).

py_typicality(G, Share) :- typicality(G, Share), !.
py_typicality(_, 0.0).

py_vocab(Kind, Codes, Names, Groups) :-
    (   Kind == instr
    ->  findall(C-N-G, instrument(C, N, G), L)
    ;   findall(C-N-G, trait(C, N, G), L)
    ),
    findall(C, member(C-_-_, L), Codes),
    findall(N, member(_-N-_, L), Names),
    findall(G, member(_-_-G, L), Groups).

py_genres(Codes, Names, Parents) :-
    findall(G-P, subgenre_of(G, P), L),
    findall(G, member(G-_, L), Codes),
    findall(N, ( member(G-_, L), name_of(G, N) ), Names),
    findall(P, member(_-P, L), Parents).

py_links(Froms, Rels, Tos) :-
    findall(F-R-T, ( link(F, R, T0), node_key(T0, T) ), L),
    findall(F, member(F-_-_, L), Froms),
    findall(R, member(_-R-_, L), Rels),
    findall(T, member(_-_-T, L), Tos).

node_key(group(G), K) :- !, atom_concat('group_', G, K).
node_key(X, X).

py_semantic_path(A, B, Lines) :- path_text(A, B, Lines), !.
py_semantic_path(_, _, []).

py_nearest(G, Genres, Sims) :-
    nearest_genres(G, Top),
    findall(H, member(_-H, Top), Genres),
    findall(S, member(S-_, Top), Sims).

py_influence(A, B, Chain) :- once(influence_chain(A, B, Chain)), !.
py_influence(_, _, []).

py_rules(Ids, Concls, CFs, Texts) :-
    findall(Id-C-CF-T, ( rule(Id, C0, _, CF, T), concept_text(C0, C) ), L),
    findall(Id, member(Id-_-_-_, L), Ids),
    findall(C, member(_-C-_-_, L), Concls),
    findall(CF, member(_-_-CF-_, L), CFs),
    findall(T, member(_-_-_-T, L), Texts).
