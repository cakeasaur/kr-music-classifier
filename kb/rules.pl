% =====================================================================
% Продукционные правила классификации.
%
% rule(Ид, Заключение, Условия, КУ, Текст)
%   Заключение - выводимое понятие: era/1, tempo/1, sound/1, ensemble/1,
%                idiom/1, mood/1, genre/1.
%   Условия    - список (конъюнкция) элементарных условий:
%       has(Инструмент), trait(Приём), mode(major|minor),
%       bpm(Мин, Макс), year(Мин, Макс),
%       energy(Оп, Порог), acoustic(Оп, Порог), Оп ∈ {>=, =<},
%       any([У1, У2, ...]) - дизъюнкция, not(У) - отрицание,
%       выводимое понятие (era(...), idiom(...) и т. д.).
%   КУ         - коэффициент уверенности правила в духе MYCIN, [-1; 1].
%                Отрицательный КУ - свидетельство ПРОТИВ заключения.
%   Текст      - словесная формулировка для модуля объяснений.
%
% Понятия разбиты на уровни (concept_level/2). Правило уровня N
% ссылается только на понятия уровней < N - это даёт прямому выводу
% корректный порядок срабатывания и исключает циклы в обратном выводе.
% =====================================================================
:- encoding(utf8).

concept_level(era(_),      1).
concept_level(tempo(_),    1).
concept_level(sound(_),    1).
concept_level(ensemble(_), 1).
concept_level(idiom(_),    2).
concept_level(mood(_),     2).
concept_level(genre(_),    3).

derived_concept(C) :- concept_level(C, _).

% ------------------------- Уровень 1: эпоха ---------------------------
rule(e1, era(baroque_era),   [year(1600, 1750)], 0.9, 'год создания 1600-1750 -> эпоха барокко').
rule(e2, era(classical_era), [year(1750, 1820)], 0.9, 'год создания 1750-1820 -> эпоха классицизма').
rule(e3, era(romantic_era),  [year(1815, 1910)], 0.9, 'год создания 1815-1910 -> эпоха романтизма').
rule(e4, era(early_20th),    [year(1900, 1945)], 0.9, 'год создания 1900-1945 -> первая половина XX века').
rule(e5, era(postwar),       [year(1945, 1979)], 0.9, 'год создания 1945-1979 -> послевоенный период').
rule(e6, era(digital_era),   [year(1980, 2100)], 0.9, 'год создания с 1980 -> цифровая эпоха').

% ------------------------- Уровень 1: темп ----------------------------
% Пьеса без выраженного пульса не получает класса темпа.
rule(t1, tempo(largo),    [not(trait(no_pulse)), bpm(1, 59)],    1.0, 'темп ниже 60 уд/мин -> ларго').
rule(t2, tempo(adagio),   [not(trait(no_pulse)), bpm(60, 75)],   1.0, 'темп 60-75 уд/мин -> адажио').
rule(t3, tempo(andante),  [not(trait(no_pulse)), bpm(76, 107)],  1.0, 'темп 76-107 уд/мин -> анданте').
rule(t4, tempo(moderato), [not(trait(no_pulse)), bpm(108, 119)], 1.0, 'темп 108-119 уд/мин -> модерато').
rule(t5, tempo(allegro),  [not(trait(no_pulse)), bpm(120, 167)], 1.0, 'темп 120-167 уд/мин -> аллегро').
rule(t6, tempo(presto),   [not(trait(no_pulse)), bpm(168, 400)], 1.0, 'темп от 168 уд/мин -> престо').

% ------------------------- Уровень 1: звучание ------------------------
rule(s1, sound(acoustic_sound),
     [acoustic(>=, 0.7), not(has(drum_machine)), not(has(synthesizer))], 0.9,
     'акустичность >= 0,7 и нет электронных инструментов -> акустическое звучание').
rule(s2, sound(electronic_sound),
     [any([has(drum_machine), has(synthesizer), has(sampler)]), acoustic(=<, 0.3)], 0.85,
     'есть драм-машина, синтезатор или сэмплер и акустичность <= 0,3 -> электронное звучание').
% s4 добавлено при подключении анализа звука: акустичность из записи
% не оценивается, и без этого правила электронное звучание не выводилось.
rule(s4, sound(electronic_sound),
     [any([has(drum_machine), has(synthesizer), has(sampler)]),
      not(any([has(strings), has(piano), has(acoustic_guitar), has(drum_kit), has(double_bass),
               has(orchestra), has(organ), has(harpsichord), has(brass_section), has(saxophone),
               has(trumpet), has(clarinet), has(flute)]))], 0.7,
     'только электронные инструменты, без акустических -> электронное звучание').
rule(s3, sound(amplified_sound),
     [any([has(electric_guitar), has(distorted_guitar), has(bass_guitar)])], 0.8,
     'есть электрогитара или бас-гитара -> усиленное звучание').

% ------------------------- Уровень 1: состав --------------------------
rule(n1, ensemble(orchestra_ens), [has(orchestra)], 0.95,
     'указан симфонический оркестр -> оркестровый состав').
rule(n2, ensemble(orchestra_ens), [has(strings), has(brass_section), not(has(drum_kit))], 0.7,
     'струнные и медь без ударной установки -> оркестровый состав').
rule(n3, ensemble(chamber),
     [any([has(strings), has(harpsichord)]), not(has(orchestra)), not(has(drum_kit)),
      not(has(brass_section))], 0.8,
     'струнные или клавесин без оркестра, меди и ударной установки -> камерный ансамбль').
rule(n4, ensemble(keyboard_solo),
     [any([has(piano), has(organ)]), not(has(strings)), not(has(orchestra)), not(has(drum_kit)),
      not(has(drum_machine)), not(has(double_bass)), not(has(synthesizer))], 0.8,
     'только фортепиано или орган без других групп -> сольный клавишный инструмент').
rule(n5, ensemble(big_band), [has(brass_section), has(saxophone), has(drum_kit)], 0.9,
     'медная группа, саксофоны и ударная установка -> биг-бэнд').
rule(n6, ensemble(jazz_combo),
     [has(double_bass), any([has(saxophone), has(trumpet), has(piano)]), not(has(brass_section)),
      not(has(electric_guitar)), not(has(distorted_guitar))], 0.8,
     'контрабас с саксофоном, трубой или фортепиано без медной группы -> джазовый комбо').
rule(n7, ensemble(rock_band),
     [any([has(electric_guitar), has(distorted_guitar)]), has(bass_guitar), has(drum_kit)], 0.9,
     'электрогитара, бас-гитара и ударная установка -> рок-группа').
rule(n8, ensemble(electronic_setup),
     [any([has(drum_machine), has(synthesizer)]), not(has(drum_kit)),
      not(has(electric_guitar)), not(has(distorted_guitar))], 0.85,
     'драм-машина или синтезатор без живых барабанов и гитар -> электронная студия').
rule(n9, ensemble(solo_with_guitar),
     [any([has(acoustic_guitar), has(electric_guitar)]), has(vocals), not(has(drum_kit)),
      not(has(bass_guitar))], 0.7,
     'голос с гитарой без ритм-секции -> исполнитель с гитарой').

% ------------------------- Уровень 2: идиома --------------------------
rule(i1, idiom(idiom_academic),
     [sound(acoustic_sound), any([ensemble(orchestra_ens), ensemble(chamber), ensemble(keyboard_solo),
                                  has(choir)]),
      not(has(drum_kit)), not(trait(backbeat)), not(trait(improvisation))], 0.9,
     'акустическое звучание, академический состав, нет ударной установки, бэкбита и импровизации').
rule(i2, idiom(idiom_academic),
     [any([trait(counterpoint), trait(sonata_form), trait(basso_continuo)]), not(has(drum_kit))], 0.7,
     'полифония, сонатная форма или генерал-бас без ударной установки').
rule(i3, idiom(idiom_jazz), [trait(swing_feel), trait(improvisation)], 0.9,
     'свинговая ритмика вместе с импровизацией').
rule(i4, idiom(idiom_jazz),
     [trait(improvisation), any([trait(extended_harmony), trait(modal_harmony)]), has(double_bass)], 0.75,
     'импровизация, джазовая гармония и контрабас').
rule(i5, idiom(idiom_jazz), [trait(walking_bass), any([has(saxophone), has(trumpet)])], 0.6,
     'шагающий бас и саксофон/труба').
rule(i6, idiom(idiom_blues), [trait(blue_notes), any([trait(twelve_bar), trait(shuffle)])], 0.85,
     'блюзовые ноты в 12-тактовом квадрате или шаффле').
rule(i7, idiom(idiom_blues), [trait(blue_notes), has(vocals), any([has(electric_guitar), has(acoustic_guitar)])], 0.6,
     'блюзовые ноты, голос и гитара').
rule(i8, idiom(idiom_rock),
     [any([has(electric_guitar), has(distorted_guitar)]), trait(backbeat), has(drum_kit)], 0.85,
     'электрогитара, бэкбит и живая ударная установка').
rule(i9, idiom(idiom_rock), [has(distorted_guitar), trait(riff_based)], 0.8,
     'перегруженная гитара и построение на рифе').
rule(i10, idiom(idiom_pop), [trait(hook), trait(verse_chorus)], 0.8,
     'куплетно-припевная форма с запоминающимся «крючком»').
rule(i11, idiom(idiom_dance), [trait(four_on_floor), sound(electronic_sound)], 0.9,
     'бочка на каждую долю при электронном звучании').
rule(i12, idiom(idiom_dance), [trait(four_on_floor), trait(repetition), has(drum_machine)], 0.7,
     'бочка в каждую долю, повтор паттерна, драм-машина').
rule(i13, idiom(idiom_hiphop), [has(rap_vocals)], 0.9, 'есть рэп-вокал').
rule(i14, idiom(idiom_hiphop), [trait(rap_flow)], 0.85, 'есть рэп-читка').

% ------------------------- Уровень 2: настроение ----------------------
rule(m1, mood(calm),        [energy(=<, 0.25)], 0.8, 'энергия <= 0,25 -> спокойное').
rule(m2, mood(melancholic), [mode(minor), any([tempo(largo), tempo(adagio), tempo(andante)]),
                             energy(=<, 0.6)], 0.75,
     'минор, медленный или умеренный темп, энергия <= 0,6 -> меланхоличное').
rule(m3, mood(joyful),      [mode(major), any([tempo(moderato), tempo(allegro), tempo(presto)]),
                             energy(>=, 0.4)], 0.75,
     'мажор, подвижный темп, энергия >= 0,4 -> радостное').
rule(m4, mood(energetic),   [energy(>=, 0.75), not(trait(no_pulse))], 0.8,
     'энергия >= 0,75 -> энергичное').
rule(m5, mood(dramatic),    [mode(minor), trait(wide_dynamics), energy(>=, 0.5)], 0.8,
     'минор, широкая динамика, энергия >= 0,5 -> драматичное').
rule(m6, mood(aggressive),  [has(distorted_guitar), mode(minor), energy(>=, 0.88)], 0.8,
     'перегруз, минор и энергия >= 0,88 -> агрессивное').

% ------------------------- Уровень 3: жанр ----------------------------
% Барокко
rule(g1, genre(baroque), [idiom(idiom_academic), era(baroque_era)], 0.8,
     'академическая идиома и эпоха барокко').
rule(g2, genre(baroque),
     [idiom(idiom_academic), any([trait(basso_continuo), has(harpsichord)]), trait(counterpoint)], 0.85,
     'академическая идиома, генерал-бас или клавесин и полифония').
rule(g3, genre(baroque), [has(organ), trait(counterpoint), not(has(drum_kit))], 0.6,
     'органная полифония').
rule(g4, genre(baroque), [idiom(idiom_academic), trait(terraced_dynamics)], 0.4,
     'террасообразная динамика в академической музыке').
rule(g5, genre(baroque), [trait(chromatic_harmony)], -0.4,
     'хроматическая гармония нетипична для барокко').
rule(g6, genre(baroque), [trait(sonata_form)], -0.5,
     'сонатная форма сложилась после барокко').
% Классицизм
rule(g7, genre(classicism), [idiom(idiom_academic), era(classical_era)], 0.75,
     'академическая идиома и эпоха классицизма').
rule(g8, genre(classicism), [trait(sonata_form), trait(homophony), not(trait(chromatic_harmony))], 0.7,
     'сонатная форма и гомофония без хроматики').
rule(g9, genre(classicism),
     [idiom(idiom_academic), trait(homophony), not(trait(chromatic_harmony)), not(trait(counterpoint)),
      not(trait(wide_dynamics))], 0.4,
     'ясная гомофония без хроматики, полифонии и резких контрастов').
rule(g10, genre(classicism), [trait(basso_continuo)], -0.5,
     'генерал-бас - признак барокко, а не классицизма').
% Романтизм
rule(g11, genre(romanticism), [idiom(idiom_academic), era(romantic_era)], 0.75,
     'академическая идиома и эпоха романтизма').
rule(g12, genre(romanticism), [idiom(idiom_academic), trait(chromatic_harmony), trait(wide_dynamics)], 0.7,
     'хроматика и широкая динамика в академической музыке').
rule(g13, genre(romanticism), [idiom(idiom_academic), trait(rubato), any([has(piano), has(orchestra)])], 0.5,
     'рубато у фортепиано или оркестра').
rule(g14, genre(romanticism), [trait(basso_continuo)], -0.6,
     'генерал-бас не применялся в романтизме').
% Свинг
rule(g15, genre(swing), [idiom(idiom_jazz), ensemble(big_band)], 0.85,
     'джазовая идиома в исполнении биг-бэнда').
rule(g16, genre(swing), [trait(swing_feel), trait(call_and_response), has(brass_section)], 0.6,
     'свинг и переклички медной группы').
rule(g17, genre(swing), [idiom(idiom_jazz), era(early_20th)], 0.4,
     'джаз первой половины XX века').
rule(g18, genre(swing), [trait(modal_harmony)], -0.5,
     'модальная гармония появилась позже эпохи свинга').
% Бибоп
rule(g19, genre(bebop), [idiom(idiom_jazz), tempo(presto), trait(extended_harmony)], 0.8,
     'джазовая идиома, темп престо и расширенные аккорды').
rule(g20, genre(bebop), [idiom(idiom_jazz), ensemble(jazz_combo), bpm(160, 400), not(trait(modal_harmony))], 0.6,
     'быстрый джаз малого состава без модальной гармонии').
rule(g21, genre(bebop), [ensemble(big_band)], -0.6,
     'бибоп играли малые составы, а не биг-бэнды').
rule(g22, genre(bebop), [energy(=<, 0.5)], -0.4,
     'низкая энергия нетипична для бибопа').
% Кул-джаз
rule(g23, genre(cool_jazz), [idiom(idiom_jazz), trait(modal_harmony)], 0.8,
     'джазовая идиома и модальная гармония').
rule(g24, genre(cool_jazz), [idiom(idiom_jazz), energy(=<, 0.5)], 0.65,
     'сдержанный джаз с низкой энергией').
rule(g25, genre(cool_jazz), [idiom(idiom_jazz), trait(odd_meter)], 0.6,
     'джаз в нечётном размере').
rule(g26, genre(cool_jazz), [ensemble(big_band)], -0.5,
     'кул-джаз - музыка малых составов').
% Блюз
rule(g27, genre(blues), [idiom(idiom_blues), not(idiom(idiom_jazz)), not(trait(power_chords))], 0.8,
     'блюзовая идиома без джазовой и без квинтовых аккордов').
rule(g28, genre(blues), [has(harmonica), trait(blue_notes)], 0.6,
     'губная гармоника и блюзовые ноты').
rule(g29, genre(blues), [idiom(idiom_blues), ensemble(solo_with_guitar)], 0.7,
     'блюзовая идиома у исполнителя с гитарой').
rule(g30, genre(blues), [trait(riff_based), has(distorted_guitar)], -0.5,
     'риффы на перегрузе уводят в хард-рок').
% Классический рок
rule(g31, genre(classic_rock), [idiom(idiom_rock), era(postwar), not(trait(power_chords))], 0.7,
     'роковая идиома в 1945-1979 гг. без квинтовых аккордов').
rule(g32, genre(classic_rock),
     [idiom(idiom_rock), trait(verse_chorus), not(trait(power_chords)), not(trait(palm_muting))], 0.6,
     'песенная форма рока без квинтовых аккордов и глушения').
rule(g33, genre(classic_rock), [has(piano), idiom(idiom_rock)], 0.4,
     'фортепиано в составе рок-группы').
rule(g34, genre(classic_rock), [trait(palm_muting)], -0.6,
     'глушение ладонью - признак метала').
rule(g35, genre(classic_rock), [has(drum_machine)], -0.4,
     'драм-машина нетипична для классического рока').
% Хард-рок
rule(g36, genre(hard_rock), [idiom(idiom_rock), trait(riff_based), trait(power_chords), not(trait(palm_muting))], 0.8,
     'роковая идиома, риф и квинтовые аккорды без глушения').
rule(g37, genre(hard_rock), [has(distorted_guitar), trait(guitar_solo), trait(backbeat), energy(=<, 0.92)], 0.5,
     'перегруз, гитарное соло, бэкбит и энергия до 0,92').
rule(g38, genre(hard_rock), [trait(riff_based), has(distorted_guitar), any([tempo(andante), tempo(moderato)])], 0.5,
     'рифф на перегрузе в среднем темпе').
rule(g39, genre(hard_rock), [trait(double_bass_drum)], -0.5,
     'двойная бочка характерна для метала').
% Хэви-метал
rule(g40, genre(heavy_metal), [has(distorted_guitar), trait(palm_muting)], 0.8,
     'перегруз с глушением ладонью').
rule(g41, genre(heavy_metal), [has(distorted_guitar), trait(double_bass_drum)], 0.7,
     'перегруз и двойная бас-бочка').
rule(g42, genre(heavy_metal), [trait(gallop_rhythm), has(distorted_guitar)], 0.7,
     'галопирующий ритм на перегрузе').
rule(g43, genre(heavy_metal), [idiom(idiom_rock), mood(aggressive), trait(power_chords)], 0.55,
     'агрессивный рок на квинтовых аккордах').
rule(g44, genre(heavy_metal), [idiom(idiom_rock), tempo(presto), has(distorted_guitar)], 0.4,
     'очень быстрый рок на перегрузе').
% Поп
rule(g45, genre(pop), [idiom(idiom_pop), not(idiom(idiom_rock)), not(idiom(idiom_hiphop))], 0.75,
     'поп-идиома без роковой и хип-хоп-идиомы').
rule(g46, genre(pop), [trait(hook), trait(verse_chorus), era(digital_era)], 0.4,
     'песня с «крючком» цифровой эпохи').
rule(g47, genre(pop), [idiom(idiom_pop), has(synthesizer), has(vocals)], 0.4,
     'поп-форма, синтезатор и вокал').
rule(g48, genre(pop), [trait(rap_flow)], -0.6, 'рэп-читка уводит в хип-хоп').
rule(g49, genre(pop), [trait(power_chords)], -0.5, 'квинтовые аккорды - признак тяжёлого рока').
% Хаус
rule(g50, genre(house), [idiom(idiom_dance), bpm(115, 130)], 0.8,
     'танцевальная электроника в темпе 115-130').
rule(g51, genre(house), [trait(four_on_floor), trait(sampling), has(vocals)], 0.4,
     'бочка в каждую долю, сэмплы и вокал').
rule(g52, genre(house), [idiom(idiom_dance), mode(major)], 0.3,
     'мажорная танцевальная электроника').
rule(g53, genre(house), [bpm(132, 400)], -0.5, 'темп выше 132 нетипичен для хауса').
rule(g67, genre(house), [trait(no_pulse)], -0.7, 'танцевальная музыка невозможна без пульса').
% Техно
rule(g54, genre(techno), [idiom(idiom_dance), bpm(125, 150), mode(minor)], 0.7,
     'минорная танцевальная электроника в темпе 125-150').
rule(g55, genre(techno), [idiom(idiom_dance), not(has(vocals)), trait(repetition)], 0.6,
     'инструментальная повторяющаяся танцевальная электроника').
rule(g56, genre(techno), [trait(four_on_floor), energy(>=, 0.85), not(has(vocals))], 0.5,
     'жёсткая бочка без вокала при энергии >= 0,85').
rule(g57, genre(techno), [trait(sampling), has(vocals)], -0.3,
     'вокальные сэмплы ближе к хаусу').
rule(g68, genre(techno), [trait(no_pulse)], -0.7, 'танцевальная музыка невозможна без пульса').
% Эмбиент
rule(g58, genre(ambient), [trait(no_pulse), any([trait(sustained_pads), trait(drone)])], 0.9,
     'нет пульса, протяжные пэды или бурдон').
rule(g59, genre(ambient), [energy(=<, 0.15), has(synthesizer), not(has(drum_kit)), not(has(drum_machine))], 0.6,
     'тихий синтезатор без ударных').
rule(g60, genre(ambient), [any([trait(four_on_floor), trait(breakbeat), trait(backbeat)])], -0.7,
     'выраженный ритм исключает эмбиент').
% Драм-н-бэйс
rule(g61, genre(drum_and_bass), [trait(breakbeat), bpm(155, 185)], 0.9,
     'брейкбит в темпе 155-185').
rule(g62, genre(drum_and_bass), [trait(breakbeat), trait(sub_bass)], 0.7,
     'брейкбит и суб-бас').
rule(g63, genre(drum_and_bass), [trait(four_on_floor)], -0.5,
     'бочка в каждую долю - не драм-н-бэйс').
% Хип-хоп
rule(g64, genre(hip_hop), [idiom(idiom_hiphop)], 0.9, 'хип-хоп-идиома').
rule(g65, genre(hip_hop), [trait(sampling), has(drum_machine), trait(boom_bap)], 0.6,
     'сэмплы, драм-машина и бум-бэп').
rule(g66, genre(hip_hop), [trait(four_on_floor)], -0.5,
     'бочка в каждую долю нетипична для хип-хопа').
