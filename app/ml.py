"""Машинное обучение: синтетический датасет, обучение и сравнение моделей.

Реальных размеченных аудиопризнаков нет, поэтому обучающая выборка
генерируется из вероятностных «профилей» жанров. Профиль задаёт
распределения числовых признаков (темп, год, энергия, акустичность,
длительность), вероятность минора и вероятности появления каждого
инструмента и приёма. Профили сознательно перекрываются (хард-рок и
метал, хаус и техно, кул-джаз и бибоп), чтобы задача не была тривиальной.

Проверка - на двух реальных наборах (каталог и контрольная выборка),
которые в обучении не участвуют.
"""
from __future__ import annotations

import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.naive_bayes import BernoulliNB
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .kb import ROOT, Case, get_kb

MODEL_FILE = ROOT / 'models' / 'genre_model.joblib'
DATASET_FILE = ROOT / 'data' / 'synthetic_train.csv'
RESULTS_DIR = ROOT / 'results'

SAMPLES_PER_GENRE = 200
NOISE_P = 0.02          # вероятность «случайного» инструмента или приёма
MISSING_P = 0.15        # доля пропусков числовых признаков при обучении
SEED = 42
NUMERIC = ['bpm', 'year', 'minor', 'energy', 'acoustic', 'duration']

# genre: (bpm μ, σ), (год от, до), P(минор), (энергия μ, σ), (акустичность μ, σ),
#        (длительность μ, σ), {инструмент: p}, {приём: p}
PROFILES = {
    'baroque': ((85, 20), (1650, 1755), .4, (.4, .15), (.97, .02), (300, 120),
                {'strings': .9, 'harpsichord': .6, 'organ': .2, 'choir': .15, 'trumpet': .15, 'flute': .15},
                {'counterpoint': .8, 'basso_continuo': .75, 'terraced_dynamics': .5, 'steady_pulse': .5,
                 'rubato': .05, 'homophony': .1}),
    'classicism': ((115, 30), (1755, 1825), .3, (.45, .15), (.97, .02), (400, 150),
                   {'strings': .85, 'orchestra': .6, 'piano': .35, 'flute': .15, 'clarinet': .1, 'trumpet': .1},
                   {'sonata_form': .6, 'homophony': .8, 'wide_dynamics': .2, 'rubato': .1,
                    'chromatic_harmony': .05, 'counterpoint': .1}),
    'romanticism': ((95, 30), (1815, 1910), .55, (.5, .2), (.97, .02), (420, 200),
                    {'orchestra': .6, 'strings': .7, 'piano': .5, 'brass_section': .35, 'flute': .2,
                     'vocals': .1, 'choir': .05},
                    {'chromatic_harmony': .7, 'wide_dynamics': .65, 'rubato': .55, 'homophony': .35,
                     'triple_meter': .15, 'sonata_form': .15}),
    'swing': ((165, 25), (1932, 1948), .25, (.7, .12), (.9, .04), (200, 60),
              {'brass_section': .9, 'saxophone': .9, 'drum_kit': .95, 'double_bass': .8, 'piano': .7,
               'clarinet': .35, 'vocals': .25, 'trumpet': .3, 'electric_guitar': .05},
              {'swing_feel': .95, 'walking_bass': .6, 'improvisation': .5, 'call_and_response': .7,
               'twelve_bar': .2, 'blue_notes': .1}),
    'bebop': ((240, 45), (1944, 1958), .35, (.75, .1), (.9, .04), (220, 70),
              {'saxophone': .85, 'trumpet': .7, 'piano': .85, 'double_bass': .95, 'drum_kit': .95},
              {'swing_feel': .85, 'improvisation': .95, 'extended_harmony': .85, 'walking_bass': .7,
               'latin_rhythm': .1, 'twelve_bar': .15}),
    'cool_jazz': ((120, 40), (1949, 1965), .5, (.35, .12), (.9, .04), (300, 120),
                  {'trumpet': .55, 'saxophone': .7, 'piano': .7, 'double_bass': .95, 'drum_kit': .8,
                   'vocals': .1, 'flute': .1},
                  {'swing_feel': .6, 'improvisation': .9, 'modal_harmony': .45, 'extended_harmony': .6,
                   'walking_bass': .55, 'odd_meter': .15}),
    'blues': ((105, 30), (1925, 1975), .3, (.5, .15), (.6, .25), (200, 70),
              {'electric_guitar': .6, 'acoustic_guitar': .35, 'vocals': .95, 'harmonica': .45, 'piano': .3,
               'double_bass': .3, 'bass_guitar': .3, 'drum_kit': .55, 'saxophone': .1},
              {'blue_notes': .95, 'twelve_bar': .6, 'shuffle': .55, 'call_and_response': .4,
               'guitar_solo': .3, 'backbeat': .2, 'riff_based': .15}),
    'classic_rock': ((115, 25), (1963, 1980), .35, (.65, .12), (.25, .12), (270, 80),
                     {'electric_guitar': .9, 'distorted_guitar': .25, 'bass_guitar': .9, 'drum_kit': .95,
                      'vocals': .95, 'piano': .3, 'organ': .2, 'acoustic_guitar': .3},
                     {'backbeat': .9, 'verse_chorus': .8, 'guitar_solo': .5, 'riff_based': .3, 'hook': .3,
                      'power_chords': .1, 'blue_notes': .15, 'improvisation': .05}),
    'hard_rock': ((118, 20), (1968, 1992), .4, (.85, .06), (.04, .03), (290, 70),
                  {'distorted_guitar': .95, 'electric_guitar': .3, 'bass_guitar': .95, 'drum_kit': .97,
                   'vocals': .95, 'organ': .1},
                  {'riff_based': .9, 'power_chords': .75, 'backbeat': .85, 'guitar_solo': .75,
                   'verse_chorus': .6, 'blue_notes': .25, 'hook': .2, 'palm_muting': .1,
                   'double_bass_drum': .05}),
    'heavy_metal': ((175, 35), (1970, 2000), .85, (.94, .04), (.02, .02), (330, 100),
                    {'distorted_guitar': .99, 'bass_guitar': .95, 'drum_kit': .99, 'vocals': .9},
                    {'riff_based': .95, 'power_chords': .85, 'palm_muting': .65, 'double_bass_drum': .55,
                     'gallop_rhythm': .3, 'guitar_solo': .75, 'backbeat': .3, 'verse_chorus': .3}),
    'pop': ((110, 18), (1975, 2023), .45, (.72, .1), (.15, .15), (230, 30),
            {'vocals': .99, 'synthesizer': .7, 'drum_machine': .65, 'drum_kit': .35, 'bass_guitar': .5,
             'piano': .35, 'acoustic_guitar': .2, 'strings': .15, 'electric_guitar': .2,
             'brass_section': .1, 'saxophone': .1},
            {'verse_chorus': .95, 'hook': .9, 'backbeat': .75, 'syncopation': .3, 'four_on_floor': .15,
             'repetition': .2}),
    'house': ((123, 3), (1985, 2023), .5, (.75, .1), (.03, .03), (400, 90),
              {'synthesizer': .9, 'drum_machine': .97, 'vocals': .65, 'sampler': .45, 'piano': .25,
               'bass_guitar': .05},
              {'four_on_floor': .97, 'repetition': .85, 'sampling': .45, 'long_build': .3,
               'syncopation': .2, 'hook': .15}),
    'techno': ((135, 6), (1987, 2023), .8, (.87, .07), (.02, .02), (420, 120),
               {'drum_machine': .99, 'synthesizer': .85, 'vocals': .15, 'sampler': .2},
               {'four_on_floor': .97, 'repetition': .95, 'long_build': .4, 'sub_bass': .1,
                'syncopation': .15}),
    'ambient': ((60, 10), (1975, 2023), .4, (.08, .05), (.3, .2), (600, 250),
                {'synthesizer': .9, 'piano': .3, 'choir': .1, 'strings': .1, 'sampler': .15},
                {'no_pulse': .85, 'sustained_pads': .85, 'drone': .5, 'repetition': .4, 'long_build': .2}),
    'drum_and_bass': ((172, 5), (1993, 2023), .8, (.8, .12), (.05, .05), (330, 80),
                      {'drum_machine': .9, 'sampler': .7, 'synthesizer': .85, 'vocals': .5,
                       'double_bass': .1, 'piano': .1},
                      {'breakbeat': .97, 'sub_bass': .85, 'sampling': .55, 'sustained_pads': .2,
                       'long_build': .2}),
    'hip_hop': ((90, 12), (1985, 2023), .65, (.68, .1), (.12, .1), (260, 50),
                {'rap_vocals': .97, 'drum_machine': .9, 'sampler': .55, 'synthesizer': .5, 'piano': .4,
                 'vocals': .35, 'bass_guitar': .2, 'double_bass': .05},
                {'rap_flow': .95, 'sampling': .55, 'boom_bap': .35, 'backbeat': .6, 'repetition': .45,
                 'hook': .35}),
}


def feature_names() -> list[str]:
    kb = get_kb()
    return NUMERIC + [f'i_{c}' for c in kb.instruments] + [f't_{c}' for c in kb.traits]


def case_to_row(case: Case) -> dict[str, float]:
    """Признаки случая; отсутствующие числовые значения - NaN."""
    kb = get_kb()

    def num(v):
        return np.nan if v is None else float(v)

    row = {
        'bpm': num(case.bpm), 'year': num(case.year),
        'minor': np.nan if case.mode is None else float(case.mode == 'minor'),
        'energy': num(case.energy), 'acoustic': num(case.acoustic), 'duration': num(case.duration),
    }
    for c in kb.instruments:
        row[f'i_{c}'] = float(case.instruments.get(c, 0.0) >= 0.5)
    for c in kb.traits:
        row[f't_{c}'] = float(case.traits.get(c, 0.0) >= 0.5)
    return row


def cases_to_frame(cases: list[Case]) -> pd.DataFrame:
    return pd.DataFrame([case_to_row(c) for c in cases], columns=feature_names())


def generate(n_per_genre: int = SAMPLES_PER_GENRE, seed: int = SEED) -> pd.DataFrame:
    kb = get_kb()
    rng = np.random.default_rng(seed)
    rows = []
    for genre, (bpm, years, p_minor, energy, acoustic, dur, instr, traits) in PROFILES.items():
        for _ in range(n_per_genre):
            row = {
                'bpm': float(np.clip(rng.normal(*bpm), 40, 320)),
                'year': float(rng.integers(years[0], years[1] + 1)),
                'minor': float(rng.random() < p_minor),
                'energy': float(np.clip(rng.normal(*energy), 0, 1)),
                'acoustic': float(np.clip(rng.normal(*acoustic), 0, 1)),
                'duration': float(np.clip(rng.normal(*dur), 60, 1800)),
            }
            for c in kb.instruments:
                row[f'i_{c}'] = float(rng.random() < instr.get(c, NOISE_P))
            for c in kb.traits:
                row[f't_{c}'] = float(rng.random() < traits.get(c, NOISE_P))
            # Пропуски: обучаем модель работать с неполными описаниями.
            for k in NUMERIC:
                if rng.random() < MISSING_P:
                    row[k] = np.nan
            row['genre'] = genre
            rows.append(row)
    df = pd.DataFrame(rows, columns=feature_names() + ['genre'])
    return df


def candidate_models() -> dict:
    return {
        'Дерево решений': make_pipeline(SimpleImputer(strategy='median'),
                                        DecisionTreeClassifier(max_depth=10, random_state=SEED)),
        'Случайный лес': make_pipeline(SimpleImputer(strategy='median'),
                                       RandomForestClassifier(n_estimators=300, random_state=SEED)),
        'Логистическая регрессия': make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),
                                                 LogisticRegression(max_iter=3000)),
        'Наивный Байес (Бернулли)': make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),
                                                  BernoulliNB()),
    }


def score(y_true, y_pred) -> dict:
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average='macro', zero_division=0)
    return {'accuracy': accuracy_score(y_true, y_pred), 'precision': p, 'recall': r, 'f1': f}


def train_and_compare(df: pd.DataFrame, holdouts: dict[str, tuple[pd.DataFrame, list[str]]]):
    """Кросс-валидация на синтетике + проверка на реальных наборах."""
    X, y = df[feature_names()], df['genre']
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    report, fitted = {}, {}
    for name, model in candidate_models().items():
        cvr = cross_validate(model, X, y, cv=cv, scoring=['accuracy', 'f1_macro'])
        model.fit(X, y)
        entry = {'cv_accuracy': float(cvr['test_accuracy'].mean()),
                 'cv_accuracy_std': float(cvr['test_accuracy'].std()),
                 'cv_f1': float(cvr['test_f1_macro'].mean())}
        for hname, (hX, hy) in holdouts.items():
            entry[hname] = {k: float(v) for k, v in score(hy, model.predict(hX)).items()}
        report[name] = entry
        fitted[name] = model
    return report, fitted


def predict_proba(model, case: Case) -> dict[str, float]:
    X = cases_to_frame([case])
    probs = model.predict_proba(X)[0]
    return {g: float(p) for g, p in zip(model.classes_, probs)}


def load_model():
    return joblib.load(MODEL_FILE)


def main() -> None:
    from .data import CATALOG, CONTROL, read_tracks

    df = generate()
    DATASET_FILE.parent.mkdir(exist_ok=True)
    df.to_csv(DATASET_FILE, index=False)
    holdouts = {}
    for hname, path in (('catalog', CATALOG), ('control', CONTROL)):
        tracks = read_tracks(path)
        holdouts[hname] = (cases_to_frame([t.case for t in tracks]), [t.genre for t in tracks])
    report, fitted = train_and_compare(df, holdouts)
    best = 'Случайный лес'
    MODEL_FILE.parent.mkdir(exist_ok=True)
    joblib.dump(fitted[best], MODEL_FILE)
    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / 'ml_models.json').write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                encoding='utf-8')
    print(f'датасет: {len(df)} строк, {len(feature_names())} признаков')
    for name, e in report.items():
        print(f"{name:28s} CV acc {e['cv_accuracy']:.3f}±{e['cv_accuracy_std']:.3f}  F1 {e['cv_f1']:.3f} | "
              f"каталог acc {e['catalog']['accuracy']:.3f} F1 {e['catalog']['f1']:.3f} | "
              f"контроль acc {e['control']['accuracy']:.3f} F1 {e['control']['f1']:.3f}")


if __name__ == '__main__':
    main()
