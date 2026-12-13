% =====================================================================
% Семантическая сеть предметной области.
% Узлы - жанры, эпохи, инструменты, группы инструментов, приёмы.
% Дуги - именованные отношения link(Откуда, Отношение, Куда).
% Сеть строится из таксономии и фреймов (без дублирования знаний)
% и дополняется отношением влияния между жанрами.
% =====================================================================
:- encoding(utf8).

% influenced(Источник, Наследник): исторически подтверждённые влияния.
influenced(blues, swing).
influenced(blues, classic_rock).
influenced(blues, hard_rock).
influenced(swing, bebop).
influenced(bebop, cool_jazz).
influenced(classic_rock, hard_rock).
influenced(hard_rock, heavy_metal).
influenced(pop, house).
influenced(house, techno).
influenced(techno, drum_and_bass).
influenced(hip_hop, drum_and_bass).
influenced(blues, hip_hop).
influenced(romanticism, ambient).
influenced(classicism, romanticism).
influenced(baroque, classicism).

relation_label(is_a,               'является').
relation_label(period,             'относится к эпохе').
relation_label(typical_instrument, 'типичный инструмент').
relation_label(typical_trait,      'характерный приём').
relation_label(instrument_group,   'входит в группу').
relation_label(influenced,         'повлиял на').
relation_label(has_genre,          'имеет жанр').

% Дуги сети. Для фреймовых слотов берутся только СОБСТВЕННЫЕ значения
% фрейма: унаследованные связи и так восстанавливаются через is_a.
link(G, is_a, P)       :- subgenre_of(G, P).
link(G, period, E)     :- slot(G, period, E).
link(G, typical_instrument, I) :- slot(G, typical_instruments, Is), member(I, Is).
link(G, typical_trait, T)      :- slot(G, typical_traits, Ts), member(T, Ts).
link(I, instrument_group, group(Gr)) :- instrument(I, _, Gr).
link(A, influenced, B) :- influenced(A, B).

% Ребро без учёта направления (для поиска пути).
edge(A, B, R, fwd) :- link(A, R, B).
edge(A, B, R, back) :- link(B, R, A).

% ---------------------------------------------------------------------
% path(A, B, Путь): кратчайшая цепочка связей между понятиями
% (поиск в ширину с учётом посещённых узлов - защита от циклов).
% ---------------------------------------------------------------------
path(A, B, Steps) :-
    bfs([[A]-[]], [A], B, RevSteps),
    reverse(RevSteps, Steps).

bfs([[B|_]-Steps|_], _, B, Steps) :- !.
bfs([[N|Ns]-Steps|Queue], Visited, B, Result) :-
    findall([M,N|Ns]-[step(N, R, Dir, M)|Steps],
            ( edge(N, M, R, Dir), \+ memberchk(M, Visited) ),
            Next),
    findall(M, member([M|_]-_, Next), NewNodes0),
    sort(NewNodes0, NewNodes),
    append(Visited, NewNodes, Visited1),
    append(Queue, Next, Queue1),
    bfs(Queue1, Visited1, B, Result).

% path_text(A, B, Строки) - путь словами.
path_text(A, B, Lines) :-
    path(A, B, Steps),
    findall(L, ( member(step(X, R, Dir, Y), Steps), step_text(X, R, Dir, Y, L) ), Lines).

step_text(X, R, fwd, Y, L) :-
    node_name(X, XN), node_name(Y, YN), relation_label(R, RN),
    fmt(L, '~w -[~w]-> ~w', [XN, RN, YN]).
step_text(X, R, back, Y, L) :-
    node_name(X, XN), node_name(Y, YN), relation_label(R, RN),
    fmt(L, '~w <-[~w]- ~w', [XN, RN, YN]).

node_name(group(G), N) :- !, fmt(N, 'группа «~w»', [G]).
node_name(X, N) :- name_of(X, N).

% ---------------------------------------------------------------------
% influence_chain(A, B, Цепочка): транзитивное влияние (рекурсия
% с базовым случаем - прямым влиянием).
% ---------------------------------------------------------------------
influence_chain(A, B, [A, B]) :- influenced(A, B).
influence_chain(A, B, [A|Chain]) :-
    influenced(A, C),
    influence_chain(C, B, Chain).

% genres_using(Инструмент, Жанры): жанры, для которых инструмент
% типичен с учётом наследования слотов.
genres_using(I, Genres) :-
    findall(G, ( leaf_genre(G), get_slot(G, typical_instruments, Is), memberchk(I, Is) ), Genres).

% similarity(G1, G2, Мера, Общее): сходство жанров по Жаккару на
% множестве типичных инструментов и приёмов (с наследованием).
genre_features(G, Set) :-
    ( get_slot(G, typical_instruments, Is) -> true ; Is = [] ),
    ( get_slot(G, typical_traits, Ts) -> true ; Ts = [] ),
    append(Is, Ts, L), sort(L, Set).

similarity(G1, G2, Sim, Common) :-
    genre_features(G1, S1), genre_features(G2, S2),
    ord_intersection(S1, S2, Common), ord_union(S1, S2, U),
    length(Common, NC), length(U, NU),
    ( NU =:= 0 -> Sim = 0 ; Sim is NC / NU ).

% nearest_genres(G, Список Мера-Жанр): соседи жанра по сходству.
nearest_genres(G, Top) :-
    findall(S-H, ( leaf_genre(H), H \== G, similarity(G, H, S, _), S > 0 ), Ps),
    sort(1, @>=, Ps, Top).
