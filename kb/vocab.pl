% =====================================================================
% Словарь предметной области: инструменты, музыкальные приёмы, жанры,
% эпохи, классы темпа, составы, настроения.
% Каждое понятие имеет русскую подпись - её используют интерфейс и
% модуль объяснений, поэтому подписи хранятся только здесь.
% =====================================================================
:- encoding(utf8).

% instrument(Код, Подпись, Группа)
% Группы нужны онтологии и семантической сети (классификация Хорнбостеля -
% Закса здесь упрощена до привычных групп).
instrument(strings,          'струнные смычковые',     string).
instrument(harpsichord,      'клавесин',               keyboard).
instrument(organ,            'орган',                  keyboard).
instrument(piano,            'фортепиано',             keyboard).
instrument(choir,            'хор',                    voice).
instrument(vocals,           'вокал',                  voice).
instrument(rap_vocals,       'речитатив (рэп)',        voice).
instrument(orchestra,        'симфонический оркестр',  ensemble).
instrument(brass_section,    'медная духовая группа',  wind).
instrument(trumpet,          'труба',                  wind).
instrument(saxophone,        'саксофон',               wind).
instrument(clarinet,         'кларнет',                wind).
instrument(flute,            'флейта',                 wind).
instrument(harmonica,        'губная гармоника',       wind).
instrument(double_bass,      'контрабас',              string).
instrument(acoustic_guitar,  'акустическая гитара',    string).
instrument(electric_guitar,  'электрогитара (чистый звук)', electric).
instrument(distorted_guitar, 'электрогитара с перегрузом',  electric).
instrument(bass_guitar,      'бас-гитара',             electric).
instrument(drum_kit,         'ударная установка',      percussion).
instrument(drum_machine,     'драм-машина',            electronic).
instrument(synthesizer,      'синтезатор',             electronic).
instrument(sampler,          'сэмплер',                electronic).

% trait(Код, Подпись, Аспект)
trait(counterpoint,      'полифония (контрапункт)',          texture).
trait(homophony,         'гомофония (мелодия и аккомпанемент)', texture).
trait(basso_continuo,    'генерал-бас (basso continuo)',     harmony).
trait(chromatic_harmony, 'хроматическая гармония',           harmony).
trait(extended_harmony,  'расширенные аккорды (септ-, нонаккорды)', harmony).
trait(modal_harmony,     'модальная гармония',               harmony).
trait(blue_notes,        'блюзовые ноты',                    harmony).
trait(power_chords,      'квинтовые аккорды (power chords)', harmony).
trait(terraced_dynamics, 'террасообразная динамика',         dynamics).
trait(wide_dynamics,     'широкий динамический диапазон',    dynamics).
trait(long_build,        'долгое нарастание',                dynamics).
trait(steady_pulse,      'ровная метрическая пульсация',     rhythm).
trait(rubato,            'рубато (свободный темп)',          rhythm).
trait(triple_meter,      'трёхдольный размер',               rhythm).
trait(odd_meter,         'нечётный размер (5/4, 7/8)',       rhythm).
trait(swing_feel,        'свинговая ритмика',                rhythm).
trait(shuffle,           'шаффл',                            rhythm).
trait(backbeat,          'бэкбит (акцент на 2 и 4)',         rhythm).
trait(four_on_floor,     'бочка на каждую долю',             rhythm).
trait(breakbeat,         'брейкбит',                         rhythm).
trait(boom_bap,          'бум-бэп',                          rhythm).
trait(gallop_rhythm,     'галопирующий ритм',                rhythm).
trait(double_bass_drum,  'двойная бас-бочка',                rhythm).
trait(latin_rhythm,      'латиноамериканская ритмика',       rhythm).
trait(syncopation,       'синкопы',                          rhythm).
trait(no_pulse,          'отсутствие выраженного пульса',    rhythm).
trait(walking_bass,      'шагающий бас (walking bass)',      technique).
trait(improvisation,     'импровизация',                     technique).
trait(call_and_response, 'вопросно-ответная перекличка',     technique).
trait(guitar_solo,       'гитарное соло',                    technique).
trait(riff_based,        'построение на рифе',               technique).
trait(palm_muting,       'глушение ладонью (palm muting)',   technique).
trait(sampling,          'сэмплирование',                    technique).
trait(rap_flow,          'рэп-читка (флоу)',                 technique).
trait(sub_bass,          'суб-бас',                          sound).
trait(sustained_pads,    'протяжные пэды',                   sound).
trait(drone,             'бурдон (тянущийся тон)',           sound).
trait(repetition,        'многократное повторение паттерна', form).
trait(sonata_form,       'сонатная форма',                   form).
trait(verse_chorus,      'куплетно-припевная форма',         form).
trait(twelve_bar,        '12-тактовый блюзовый квадрат',     form).
trait(hook,              'запоминающийся «крючок» (hook)',   form).

% Подписи жанров, эпох и прочих выводимых понятий.
label(music,         'музыка').
label(academic_music,'академическая музыка').
label(popular_music, 'популярная музыка').
label(baroque,       'барокко').
label(classicism,    'венский классицизм').
label(romanticism,   'романтизм').
label(jazz,          'джаз').
label(swing,         'свинг').
label(bebop,         'бибоп').
label(cool_jazz,     'кул-джаз').
label(blues,         'блюз').
label(rock,          'рок').
label(classic_rock,  'классический рок').
label(hard_rock,     'хард-рок').
label(heavy_metal,   'хэви-метал').
label(pop,           'поп').
label(electronic,    'электронная музыка').
label(house,         'хаус').
label(techno,        'техно').
label(ambient,       'эмбиент').
label(drum_and_bass, 'драм-н-бэйс').
label(hip_hop,       'хип-хоп').

label(baroque_era,   'эпоха барокко (1600-1750)').
label(classical_era, 'эпоха классицизма (1750-1820)').
label(romantic_era,  'эпоха романтизма (1815-1910)').
label(early_20th,    'первая половина XX века (1900-1945)').
label(postwar,       'послевоенный период (1945-1979)').
label(digital_era,   'цифровая эпоха (с 1980)').

label(largo,    'ларго (медленно, < 60 уд/мин)').
label(adagio,   'адажио (60-75 уд/мин)').
label(andante,  'анданте (76-107 уд/мин)').
label(moderato, 'модерато (108-119 уд/мин)').
label(allegro,  'аллегро (120-167 уд/мин)').
label(presto,   'престо (>= 168 уд/мин)').

label(orchestra_ens,    'оркестр').
label(chamber,          'камерный ансамбль').
label(keyboard_solo,    'сольный клавишный инструмент').
label(big_band,         'биг-бэнд').
label(jazz_combo,       'джазовый комбо').
label(rock_band,        'рок-группа').
label(electronic_setup, 'электронная студия').
label(solo_with_guitar, 'исполнитель с гитарой').

label(acoustic_sound,   'акустическое звучание').
label(electronic_sound, 'электронное звучание').
label(amplified_sound,  'усиленное (электрическое) звучание').

label(idiom_academic,   'идиома академической музыки').
label(idiom_jazz,       'джазовая идиома').
label(idiom_blues,      'блюзовая идиома').
label(idiom_rock,       'роковая идиома').
label(idiom_pop,        'поп-идиома').
label(idiom_dance,      'идиома танцевальной электроники').
label(idiom_hiphop,     'хип-хоп-идиома').

label(calm,        'спокойное').
label(melancholic, 'меланхоличное').
label(joyful,      'радостное').
label(energetic,   'энергичное').
label(dramatic,    'драматичное').
label(aggressive,  'агрессивное').

label(composer,  'композитор').
label(soloist,   'солист').
label(band,      'группа').
label(orchestra, 'оркестр').

label(major, 'мажор').
label(minor, 'минор').

% Подпись любого кода: сначала словарь, затем сам код.
name_of(X, N) :- label(X, N), !.
name_of(X, N) :- instrument(X, N, _), !.
name_of(X, N) :- trait(X, N, _), !.
name_of(X, X) :- atomic(X), !.
name_of(X, N) :- term_to_atom(X, N).
