% =====================================================================
% Экспертная система классификации музыкальных произведений.
% Главный файл базы знаний: подключает все модули.
%
% Пример работы в консоли SWI-Prolog:
%   ?- [music].
%   ?- load_track(23), classify(R).
%   ?- explain(genre(bebop), L), forall(member(X, L), writeln(X)).
% =====================================================================
:- encoding(utf8).

:- discontiguous rule/5.

:- ensure_loaded(vocab).
:- ensure_loaded(taxonomy).
:- ensure_loaded(frames).
:- ensure_loaded(rules).
:- ensure_loaded(engine).
:- ensure_loaded(semnet).
:- ensure_loaded(catalog).
:- ensure_loaded(py_api).

% check_kb(Проблемы): самопроверка базы знаний - каждое правило
% ссылается только на известные инструменты, приёмы и понятия
% младших уровней.
check_kb(Problems) :-
    findall(P, kb_problem(P), Problems).

kb_problem(unknown_instrument(Id, I)) :-
    rule(Id, _, Conds, _, _), cond_atom(Conds, has(I)), \+ instrument(I, _, _).
kb_problem(unknown_trait(Id, T)) :-
    rule(Id, _, Conds, _, _), cond_atom(Conds, trait(T)), \+ trait(T, _, _).
kb_problem(level_violation(Id, C)) :-
    rule(Id, Concl, Conds, _, _), concept_level(Concl, L),
    cond_atom(Conds, C), concept_level(C, LC), LC >= L.
kb_problem(unknown_genre(Id, G)) :-
    rule(Id, genre(G), _, _, _), \+ leaf_genre(G).
kb_problem(duplicate_rule_id(Id)) :-
    rule(Id, _, _, _, _), aggregate_all(count, rule(Id, _, _, _, _), N), N > 1.
kb_problem(catalog_unknown_instrument(T, I)) :-
    track_instr(T, I), \+ instrument(I, _, _).
kb_problem(catalog_unknown_trait(T, X)) :-
    track_trait(T, X), \+ trait(X, _, _).
kb_problem(catalog_unknown_genre(T, G)) :-
    track(T, _, _, _, G), \+ leaf_genre(G).

% cond_atom(Условия, Элементарное): обход дерева условий.
cond_atom(L, A) :- is_list(L), !, member(X, L), cond_atom(X, A).
cond_atom(any(L), A) :- !, member(X, L), cond_atom(X, A).
cond_atom(not(C), A) :- !, cond_atom(C, A).
cond_atom(A, A).
