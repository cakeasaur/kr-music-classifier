% =====================================================================
% Таксономия жанров (отношение «подвид - вид») и рекурсивные правила
% обхода иерархии.
% =====================================================================
:- encoding(utf8).

% subgenre_of(Подвид, Вид)
subgenre_of(academic_music, music).
subgenre_of(popular_music,  music).

subgenre_of(baroque,     academic_music).
subgenre_of(classicism,  academic_music).
subgenre_of(romanticism, academic_music).

subgenre_of(jazz,       popular_music).
subgenre_of(blues,      popular_music).
subgenre_of(rock,       popular_music).
subgenre_of(pop,        popular_music).
subgenre_of(electronic, popular_music).
subgenre_of(hip_hop,    popular_music).

subgenre_of(swing,     jazz).
subgenre_of(bebop,     jazz).
subgenre_of(cool_jazz, jazz).

subgenre_of(classic_rock, rock).
subgenre_of(hard_rock,    rock).
subgenre_of(heavy_metal,  rock).

subgenre_of(house,         electronic).
subgenre_of(techno,        electronic).
subgenre_of(ambient,       electronic).
subgenre_of(drum_and_bass, electronic).

% Конечный (листовой) жанр - тот, у которого нет подвидов.
% Именно листовые жанры назначает классификатор.
leaf_genre(G) :-
    subgenre_of(G, _),
    \+ subgenre_of(_, G).

% is_a(X, Y): X является разновидностью Y на любом уровне иерархии.
% Базовый случай - прямая связь, рекурсивный - через промежуточный жанр.
is_a(X, Y) :- subgenre_of(X, Y).
is_a(X, Y) :- subgenre_of(X, Z), is_a(Z, Y).

% genre_path(Жанр, Путь): путь от корня «музыка» до жанра.
genre_path(music, [music]) :- !.
genre_path(G, Path) :-
    subgenre_of(G, Parent),
    genre_path(Parent, ParentPath),
    append(ParentPath, [G], Path).

% genre_depth(Жанр, Глубина) - глубина узла в дереве.
genre_depth(G, D) :-
    genre_path(G, P),
    length(P, L),
    D is L - 1.

% siblings(X, Y): жанры с общим непосредственным родителем.
siblings(X, Y) :-
    subgenre_of(X, P),
    subgenre_of(Y, P),
    X \== Y.

% common_ancestor(X, Y, A): ближайший общий предок двух жанров.
common_ancestor(X, Y, A) :-
    genre_path(X, PX),
    genre_path(Y, PY),
    common_prefix(PX, PY, Prefix),
    last(Prefix, A).

common_prefix([H|T1], [H|T2], [H|T]) :- !, common_prefix(T1, T2, T).
common_prefix(_, _, []).

% leaves_under(Узел, Листья): все листовые жанры поддерева.
leaves_under(Node, Leaves) :-
    findall(L, (leaf_genre(L), (L == Node ; is_a(L, Node))), Leaves).

% ---------------------------------------------------------------------
% Эпохи. Границы перекрываются намеренно: композиторы переходных лет
% (например, поздний Бетховен) законно относятся к двум эпохам.
% era_range(Эпоха, НачальныйГод, КонечныйГод)
% ---------------------------------------------------------------------
era_range(baroque_era,   1600, 1750).
era_range(classical_era, 1750, 1820).
era_range(romantic_era,  1815, 1910).
era_range(early_20th,    1900, 1945).
era_range(postwar,       1945, 1979).
era_range(digital_era,   1980, 2100).
