"""Онтология предметной области (OWL 2) на Owlready2 + рассуждатель HermiT.

Онтология строится из базы знаний Prolog (таксономия жанров, словарь
инструментов и приёмов) и каталога произведений, сохраняется в
onto/music.owl (файл открывается в Protégé). Рассуждатель:
  - относит произведения к определённым (defined) классам -
    «электронное», «вокальное», «быстрое» и т. д.;
  - применяет SWRL-правило;
  - проверяет непротиворечивость: жанры одного уровня объявлены
    непересекающимися, и попытка отнести произведение к двум таким
    жанрам делает онтологию противоречивой.
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

import owlready2
from owlready2 import (AllDisjoint, ConstrainedDatatype, DataProperty, FunctionalProperty, Imp,
                       Not, ObjectProperty, Thing, World, locstr)

from .kb import ROOT, Case, get_kb

ONTO_DIR = ROOT / 'onto'
ONTO_FILE = ONTO_DIR / 'music.owl'
IRI = 'http://tsu.tula.ru/onto/music.owl#'
JAVA = Path(os.environ.get('JAVA_EXE', r'D:\Dev\tools\jdk-25\bin\java.exe'))
owlready2.JAVA_EXE = str(JAVA)

# Порог «быстрого» произведения совпадает с границей престо в правилах.
FAST_BPM = 168
GROUP_CLASS = {
    'string': ('StringInstrument', 'струнный инструмент'),
    'keyboard': ('KeyboardInstrument', 'клавишный инструмент'),
    'wind': ('WindInstrument', 'духовой инструмент'),
    'voice': ('Voice', 'голос'),
    'electric': ('ElectricInstrument', 'электроинструмент'),
    'percussion': ('PercussionInstrument', 'ударный инструмент'),
    'electronic': ('ElectronicInstrument', 'электронный инструмент'),
    'ensemble': ('Ensemble', 'исполнительский коллектив'),
}
# Допустимые годы создания по жанрам (аксиомы composedIn only int[a..b]).
# Границы шире эпох в правилах: это не классификация, а проверка
# правдоподобия - «барокко 1995 года» быть не может.
GENRE_YEARS = {
    'baroque': (1580, 1770), 'classicism': (1740, 1840), 'romanticism': (1800, 1930),
    'jazz': (1910, 2100), 'blues': (1890, 2100), 'rock': (1950, 2100), 'pop': (1950, 2100),
    'electronic': (1950, 2100), 'hip_hop': (1973, 2100),
}
# Тип автора берётся из столбца performer каталога: для академической
# музыки указан композитор, для остальной - исполнитель.
PERFORMER_CLASS = {
    'composer': ('Composer', 'композитор'),
    'orchestra': ('OrchestraPerformer', 'оркестр'),
    'band': ('Band', 'группа (ансамбль)'),
    'soloist': ('Soloist', 'солист'),
}
DEFINED = {
    'ElectronicTrack': 'электронное произведение',
    'VocalTrack': 'вокальное произведение',
    'OrchestralTrack': 'оркестровое произведение',
    'ImprovisedTrack': 'произведение с импровизацией',
    'FastTrack': f'быстрое произведение (>= {FAST_BPM} уд/мин)',
    'HeavyTrack': 'произведение с перегруженной гитарой',
    'DanceTrack': 'танцевальное произведение (SWRL)',
}


def camel(code: str) -> str:
    return ''.join(p.capitalize() for p in code.split('_'))


def build(world: World | None = None, extra_case: tuple[Case, str] | None = None):
    """Построить онтологию. extra_case - (случай, жанр) для проверки
    результата классификации на непротиворечивость."""
    kb = get_kb()
    world = world or World()
    onto = world.get_ontology(IRI)

    with onto:
        class Track(Thing):
            label = [locstr('музыкальное произведение', 'ru')]

        class Instrument(Thing):
            label = [locstr('инструмент', 'ru')]

        class Trait(Thing):
            label = [locstr('музыкальный приём', 'ru')]

        class Performer(Thing):
            label = [locstr('исполнитель / композитор', 'ru')]

        class Era(Thing):
            label = [locstr('эпоха', 'ru')]

        class usesInstrument(ObjectProperty):
            domain = [Track]
            range = [Instrument]

        class hasTrait(ObjectProperty):
            domain = [Track]
            range = [Trait]

        class performedBy(ObjectProperty):
            domain = [Track]
            range = [Performer]

        class belongsToEra(ObjectProperty):
            domain = [Track]
            range = [Era]

        class hasBPM(DataProperty, FunctionalProperty):
            domain = [Track]
            range = [int]

        class composedIn(DataProperty, FunctionalProperty):
            domain = [Track]
            range = [int]

        class hasMode(DataProperty, FunctionalProperty):
            domain = [Track]
            range = [str]

        # --- Таксономия жанров (из Prolog) ---------------------------
        genre_cls = {'music': Track}
        pending = dict(kb.genres)
        while pending:
            for code, (name, parent) in list(pending.items()):
                if parent in genre_cls:
                    cls = type(camel(code), (genre_cls[parent],), {'namespace': onto})
                    cls.label = [locstr(name, 'ru')]
                    genre_cls[code] = cls
                    del pending[code]
        # Аксиомы-ограничения: академическая музыка (до 1930 г.) не
        # использует электро- и электронных инструментов; каждому жанру -
        # допустимый интервал годов создания.
        # Жанры одного родителя не пересекаются.
        children: dict[str, list] = {}
        for code, (_, parent) in kb.genres.items():
            children.setdefault(parent, []).append(genre_cls[code])
        for group in children.values():
            if len(group) > 1:
                AllDisjoint(group)

        # --- Инструменты и приёмы ----------------------------------
        group_cls = {}
        for g, (cname, rus) in GROUP_CLASS.items():
            c = type(cname, (Instrument,), {'namespace': onto})
            c.label = [locstr(rus, 'ru')]
            group_cls[g] = c
        instr_ind = {}
        for code, (name, group) in kb.instruments.items():
            ind = group_cls[group](code)
            ind.label = [locstr(name, 'ru')]
            instr_ind[code] = ind
        aspect_cls = {}
        trait_ind = {}
        for code, (name, aspect) in kb.traits.items():
            if aspect not in aspect_cls:
                aspect_cls[aspect] = type(camel(aspect) + 'Trait', (Trait,), {'namespace': onto})
            ind = aspect_cls[aspect](code)
            ind.label = [locstr(name, 'ru')]
            trait_ind[code] = ind

        eras = {}
        for code in ('baroque_era', 'classical_era', 'romantic_era', 'early_20th', 'postwar',
                     'digital_era'):
            eras[code] = Era(code)
            eras[code].label = [locstr(kb.name(code), 'ru')]

        genre_cls['academic_music'].is_a.append(Not(usesInstrument.some(group_cls['electronic'])))
        genre_cls['academic_music'].is_a.append(Not(usesInstrument.some(group_cls['electric'])))
        for code, (lo, hi) in GENRE_YEARS.items():
            genre_cls[code].is_a.append(
                composedIn.only(ConstrainedDatatype(int, min_inclusive=lo, max_inclusive=hi)))

        # --- Типы исполнителей (вариант: солист, группа, оркестр) ---
        perf_cls = {}
        for key, (cname, rus) in PERFORMER_CLASS.items():
            c = type(cname, (Performer,), {'namespace': onto})
            c.label = [locstr(rus, 'ru')]
            perf_cls[key] = c
        AllDisjoint([perf_cls['orchestra'], perf_cls['band'], perf_cls['soloist']])

        # --- Определённые классы ------------------------------------
        class ElectronicTrack(Track):
            equivalent_to = [Track & usesInstrument.some(group_cls['electronic'])]

        class VocalTrack(Track):
            equivalent_to = [Track & usesInstrument.some(group_cls['voice'])]

        class OrchestralTrack(Track):
            equivalent_to = [Track & usesInstrument.value(instr_ind['orchestra'])]

        class ImprovisedTrack(Track):
            equivalent_to = [Track & hasTrait.value(trait_ind['improvisation'])]

        class FastTrack(Track):
            equivalent_to = [Track & hasBPM.some(ConstrainedDatatype(int, min_inclusive=FAST_BPM))]

        class HeavyTrack(Track):
            equivalent_to = [Track & usesInstrument.value(instr_ind['distorted_guitar'])]

        class DanceTrack(Track):
            pass

        for cname, rus in DEFINED.items():
            onto[cname].label = [locstr(rus, 'ru')]

        # SWRL: электронный инструмент + бочка в каждую долю -> танцевальное.
        rule = Imp()
        rule.set_as_rule(
            'Track(?t), usesInstrument(?t, ?i), ElectronicInstrument(?i), '
            'hasTrait(?t, four_on_floor) -> DanceTrack(?t)')

        # --- Каталог произведений ----------------------------------
        performers = {}
        rows = list(csv.DictReader((ROOT / 'data' / 'tracks.csv').open(encoding='utf-8')))
        for r in rows:
            t = genre_cls[r['genre']](f"track_{r['id']}")
            t.label = [locstr(f"{r['artist']} - {r['title']}", 'ru')]
            _fill(t, int(r['year']), round(float(r['bpm'])), r['mode'],
                  r['instruments'].split(';'), r['traits'].split(';'), instr_ind, trait_ind)
            if r['artist'] not in performers:
                p = perf_cls[r['performer']](f'performer_{len(performers) + 1}')
                p.label = [locstr(r['artist'], 'ru')]
                performers[r['artist']] = p
            t.performedBy = [performers[r['artist']]]
            t.belongsToEra = [eras[_era_of(int(r['year']))]]

        if extra_case is not None:
            case, genre = extra_case
            t = genre_cls[genre]('new_track')
            t.label = [locstr('классифицируемое произведение', 'ru')]
            _fill(t, case.year, None if case.bpm is None else round(case.bpm), case.mode,
                  list(case.instruments), list(case.traits), instr_ind, trait_ind)
    return world, onto, genre_cls


def _fill(t, year, bpm, mode, instruments, traits, instr_ind, trait_ind):
    if year is not None:
        t.composedIn = int(year)
    if bpm is not None and bpm > 0:
        t.hasBPM = int(bpm)
    if mode:
        t.hasMode = mode
    t.usesInstrument = [instr_ind[i] for i in instruments if i in instr_ind]
    t.hasTrait = [trait_ind[x] for x in traits if x in trait_ind]


def _era_of(year: int) -> str:
    bounds = [(1750, 'baroque_era'), (1820, 'classical_era'), (1910, 'romantic_era'),
              (1945, 'early_20th'), (1979, 'postwar')]
    for upper, code in bounds:
        if year <= upper:
            return code
    return 'digital_era'


def reason(onto, world) -> None:
    with onto:
        owlready2.sync_reasoner_hermit(world, infer_property_values=False, debug=0)


def save(onto) -> Path:
    ONTO_DIR.mkdir(exist_ok=True)
    onto.save(file=str(ONTO_FILE), format='rdfxml')
    return ONTO_FILE


def defined_memberships(onto) -> dict[str, list[str]]:
    """Произведения, отнесённые рассуждателем к определённым классам."""
    out = {}
    for cname in DEFINED:
        cls = onto[cname]
        out[cname] = sorted(str(i.label.first()) for i in cls.instances())
    return out


def check_case(case: Case, genre: str) -> dict:
    """Добавить классифицированный случай в онтологию и запустить HermiT.

    Возвращает: непротиворечива ли онтология и в какие определённые
    классы рассуждатель отнёс новое произведение.
    """
    world, onto, _ = build(extra_case=(case, genre))
    try:
        reason(onto, world)
    except owlready2.OwlReadyInconsistentOntologyError:
        return {'consistent': False, 'classes': []}
    ind = onto['new_track']
    classes = [str(c.label.first()) for c in ind.is_a
               if hasattr(c, 'name') and c.name in DEFINED]
    return {'consistent': True, 'classes': classes}


def inconsistency_demo() -> bool:
    """Произведение, объявленное одновременно барокко и хэви-металом,
    должно сделать онтологию противоречивой. True - так и вышло."""
    world, onto, genre_cls = build()
    with onto:
        bad = genre_cls['baroque']('contradiction')
        bad.is_a.append(genre_cls['heavy_metal'])
    try:
        reason(onto, world)
    except owlready2.OwlReadyInconsistentOntologyError:
        return True
    return False


def main() -> None:
    world, onto, _ = build()
    path = save(onto)  # сохраняем ДО рассуждателя: в файле - только утверждённые факты
    reason(onto, world)
    stats = {
        'classes': len(list(onto.classes())),
        'individuals': len(list(onto.individuals())),
        'object_properties': len(list(onto.object_properties())),
        'data_properties': len(list(onto.data_properties())),
    }
    print('онтология:', path, stats)
    for cname, items in defined_memberships(onto).items():
        print(f'{cname}: {len(items)}')
    print('противоречие обнаружено:', inconsistency_demo())


if __name__ == '__main__':
    main()
