% =====================================================================
% Фреймовая модель жанров.
% Фрейм - узел таксономии; слоты наследуются от родительских фреймов
% по связи subgenre_of, а слот, заданный у потомка, перекрывает
% унаследованное значение (наследование с исключениями).
% slot(Фрейм, Слот, Значение)
% =====================================================================
:- encoding(utf8).

% --- Корень -----------------------------------------------------------
slot(music, description, 'музыкальное произведение').
slot(music, improvisation, no).
slot(music, typical_ensemble, any).

% --- Академическая музыка ---------------------------------------------
slot(academic_music, description,
     'нотированная музыка европейской композиторской традиции').
slot(academic_music, sound, acoustic_sound).
slot(academic_music, notation, written_score).
slot(academic_music, typical_ensemble, orchestra_ens).
slot(academic_music, typical_instruments, [strings, piano, orchestra]).

slot(baroque, description,
     'музыка XVII - середины XVIII в.: полифония, генерал-бас, террасообразная динамика').
slot(baroque, period, baroque_era).
slot(baroque, typical_ensemble, chamber).          % исключение: не оркестр
slot(baroque, typical_instruments, [harpsichord, organ, strings]).
slot(baroque, typical_traits, [counterpoint, basso_continuo, terraced_dynamics]).
slot(baroque, typical_bpm, range(60, 110)).
slot(baroque, representatives, ['И. С. Бах', 'А. Вивальди', 'Г. Ф. Гендель']).

slot(classicism, description,
     'венская классическая школа: ясная гомофония, сонатная форма, симфония').
slot(classicism, period, classical_era).
slot(classicism, typical_traits, [sonata_form, homophony]).
slot(classicism, typical_bpm, range(70, 150)).
slot(classicism, representatives, ['Й. Гайдн', 'В. А. Моцарт', 'Л. ван Бетховен']).

slot(romanticism, description,
     'музыка XIX в.: выразительность, хроматика, рубато, большой оркестр').
slot(romanticism, period, romantic_era).
slot(romanticism, typical_traits, [chromatic_harmony, wide_dynamics, rubato]).
slot(romanticism, typical_bpm, range(50, 150)).
slot(romanticism, representatives, ['Ф. Шопен', 'П. И. Чайковский', 'Р. Вагнер']).

% --- Популярная музыка ------------------------------------------------
slot(popular_music, description, 'музыка массовой культуры XX-XXI вв.').
slot(popular_music, notation, recording).
slot(popular_music, sound, amplified_sound).

slot(jazz, description, 'афроамериканская музыка с импровизацией и свингом').
slot(jazz, improvisation, yes).                     % исключение для всего поддерева
slot(jazz, sound, acoustic_sound).
slot(jazz, typical_ensemble, jazz_combo).
slot(jazz, typical_instruments, [saxophone, trumpet, piano, double_bass, drum_kit]).
slot(jazz, typical_traits, [swing_feel, improvisation, walking_bass]).

slot(swing, description, 'танцевальный джаз 1930-40-х в исполнении биг-бэндов').
slot(swing, period, early_20th).
slot(swing, typical_ensemble, big_band).
slot(swing, typical_instruments, [brass_section, saxophone, clarinet, drum_kit]).
slot(swing, typical_bpm, range(140, 220)).
slot(swing, representatives, ['Б. Гудмен', 'Г. Миллер', 'Д. Эллингтон']).

slot(bebop, description, 'быстрый виртуозный джаз малых составов 1940-х').
slot(bebop, period, postwar).
slot(bebop, typical_traits, [improvisation, extended_harmony, swing_feel]).
slot(bebop, typical_bpm, range(180, 320)).
slot(bebop, representatives, ['Ч. Паркер', 'Д. Гиллеспи', 'Т. Монк']).

slot(cool_jazz, description, 'сдержанный, «прохладный» джаз 1950-х, модальная гармония').
slot(cool_jazz, period, postwar).
slot(cool_jazz, typical_traits, [modal_harmony, improvisation, extended_harmony]).
slot(cool_jazz, typical_bpm, range(60, 180)).
slot(cool_jazz, representatives, ['М. Дэвис', 'Д. Брубек', 'Ч. Бейкер']).

slot(blues, description, 'афроамериканская песенная традиция: блюзовые ноты, 12-тактовый квадрат').
slot(blues, period, early_20th).
slot(blues, typical_ensemble, solo_with_guitar).
slot(blues, typical_instruments, [acoustic_guitar, electric_guitar, harmonica, vocals]).
slot(blues, typical_traits, [blue_notes, twelve_bar, shuffle]).
slot(blues, typical_bpm, range(60, 170)).
slot(blues, representatives, ['Р. Джонсон', 'М. Уотерс', 'Б. Б. Кинг']).

slot(rock, description, 'гитарная музыка с бэкбитом, сложившаяся в 1950-60-е').
slot(rock, typical_ensemble, rock_band).
slot(rock, typical_instruments, [electric_guitar, bass_guitar, drum_kit, vocals]).
slot(rock, typical_traits, [backbeat, verse_chorus, guitar_solo]).

slot(classic_rock, period, postwar).
slot(classic_rock, description, 'рок 1960-70-х: песенная форма, мелодичность').
slot(classic_rock, typical_bpm, range(70, 140)).
slot(classic_rock, representatives, ['The Beatles', 'The Rolling Stones', 'Queen']).

slot(hard_rock, description, 'тяжёлый рок на гитарных рифах с перегрузом').
slot(hard_rock, period, postwar).
slot(hard_rock, typical_instruments, [distorted_guitar, bass_guitar, drum_kit, vocals]).
slot(hard_rock, typical_traits, [riff_based, power_chords, guitar_solo]).
slot(hard_rock, typical_bpm, range(85, 140)).
slot(hard_rock, representatives, ['Led Zeppelin', 'Deep Purple', 'AC/DC']).

slot(heavy_metal, description, 'предельно громкий и плотный рок, глушение струн, высокие темпы').
slot(heavy_metal, typical_instruments, [distorted_guitar, bass_guitar, drum_kit]).
slot(heavy_metal, typical_traits, [palm_muting, double_bass_drum, power_chords]).
slot(heavy_metal, typical_bpm, range(140, 260)).
slot(heavy_metal, representatives, ['Black Sabbath', 'Iron Maiden', 'Metallica']).

slot(pop, description, 'коммерческая песенная музыка, ориентированная на запоминаемость').
slot(pop, typical_instruments, [vocals, synthesizer, drum_machine]).
slot(pop, typical_traits, [hook, verse_chorus, backbeat]).
slot(pop, typical_bpm, range(90, 130)).
slot(pop, representatives, ['M. Jackson', 'ABBA', 'Madonna']).

slot(electronic, description, 'музыка, созданная электронными инструментами').
slot(electronic, sound, electronic_sound).
slot(electronic, typical_ensemble, electronic_setup).
slot(electronic, typical_instruments, [synthesizer, drum_machine, sampler]).
slot(electronic, period, digital_era).

slot(house, description, 'танцевальная электроника из Чикаго: бочка в каждую долю, 118-130 уд/мин').
slot(house, typical_traits, [four_on_floor, repetition, sampling]).
slot(house, typical_bpm, range(118, 130)).
slot(house, representatives, ['F. Knuckles', 'Daft Punk']).

slot(techno, description, 'жёсткая повторяющаяся танцевальная электроника из Детройта').
slot(techno, typical_traits, [four_on_floor, repetition]).
slot(techno, typical_bpm, range(125, 150)).
slot(techno, representatives, ['D. May', 'J. Mills', 'Underworld']).

slot(ambient, description, 'атмосферная музыка без выраженного ритма').
slot(ambient, typical_traits, [no_pulse, sustained_pads, drone]).
slot(ambient, typical_bpm, none).
slot(ambient, representatives, ['B. Eno', 'Aphex Twin']).

slot(drum_and_bass, description, 'электроника на быстрых брейкбитах и суб-басе').
slot(drum_and_bass, typical_traits, [breakbeat, sub_bass, sampling]).
slot(drum_and_bass, typical_bpm, range(160, 180)).
slot(drum_and_bass, representatives, ['Goldie', 'Roni Size', 'Pendulum']).

slot(hip_hop, description, 'речитатив поверх битов и сэмплов').
slot(hip_hop, period, digital_era).
slot(hip_hop, sound, electronic_sound).
slot(hip_hop, typical_instruments, [rap_vocals, drum_machine, sampler]).
slot(hip_hop, typical_traits, [rap_flow, sampling, boom_bap]).
slot(hip_hop, typical_bpm, range(70, 100)).
slot(hip_hop, representatives, ['Dr. Dre', 'Nas', 'Eminem']).

% get_slot(Фрейм, Слот, Значение, Источник):
% собственное значение фрейма или ближайшее унаследованное.
% Источник показывает, из какого фрейма пришло значение.
get_slot(Frame, Slot, Value, Frame) :-
    slot(Frame, Slot, Value), !.
get_slot(Frame, Slot, Value, Source) :-
    subgenre_of(Frame, Parent),
    get_slot(Parent, Slot, Value, Source).

get_slot(Frame, Slot, Value) :- get_slot(Frame, Slot, Value, _).

frame_slots([description, period, sound, typical_ensemble, improvisation,
             typical_instruments, typical_traits, typical_bpm, representatives]).

% describe_frame(Жанр, Список Слот-Значение-Источник) - полный фрейм
% с учётом наследования.
describe_frame(Genre, Pairs) :-
    frame_slots(Slots),
    findall(S-V-Src,
            (member(S, Slots), get_slot(Genre, S, V, Src)),
            Pairs).

% typicality(Жанр, Доля): доля типичных (с учётом наследования)
% инструментов и приёмов жанра, присутствующих в текущем случае.
% Показывается рядом с фреймом как мера сходства с «прототипом» жанра.
typicality(Genre, Share) :-
    ( get_slot(Genre, typical_instruments, Is) -> true ; Is = [] ),
    ( get_slot(Genre, typical_traits, Ts) -> true ; Ts = [] ),
    append(Is, Ts, All),
    length(All, N), N > 0,
    include(case_has_any, All, Present),
    length(Present, K),
    Share is K / N.

case_has_any(X) :- case_fact(instr, X, _), !.
case_has_any(X) :- case_fact(trait, X, _).
