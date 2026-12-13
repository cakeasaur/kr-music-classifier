"""Тесты интеграции Python ↔ Prolog, ML и онтологии.

Запуск:  python -m pytest tests -q
"""
from pathlib import Path

import pytest

from app.data import CATALOG, CONTROL, read_tracks
from app.kb import Case, get_kb
from app.ml import cases_to_frame, feature_names, load_model, predict_proba


@pytest.fixture(scope='module')
def kb():
    return get_kb()


def test_kb_selfcheck(kb):
    assert kb.check() == []


def test_vocabulary_loaded(kb):
    assert len(kb.instruments) == 23
    assert len(kb.leaf_genres()) == 16


def test_case_roundtrip_classifies(kb):
    kb.set_case(Case(bpm=172, mode='minor', energy=0.9, acoustic=0.02,
                     instruments={'drum_machine': 1, 'sampler': 1},
                     traits={'breakbeat': 1, 'sub_bass': 1}))
    assert kb.classify()[0][0] == 'drum_and_bass'


def test_unknown_codes_are_ignored(kb):
    # Неизвестный код не должен попасть в запрос Prolog.
    kb.set_case(Case(instruments={'x), halt, (y': 1.0}))
    assert kb.classify() == []


def test_forward_matches_backward(kb):
    for t in read_tracks(CATALOG)[::7]:
        kb.set_case(t.case)
        assert kb.classify('backward') == kb.classify('forward')


def test_uncertain_input_lowers_cf(kb):
    sure = Case(instruments={'rap_vocals': 1.0}, traits={'rap_flow': 1.0})
    unsure = Case(instruments={'rap_vocals': 0.6}, traits={'rap_flow': 0.6})
    kb.set_case(sure)
    cf_sure = dict(kb.classify())['hip_hop']
    kb.set_case(unsure)
    cf_unsure = dict(kb.classify())['hip_hop']
    assert cf_unsure < cf_sure


def test_explanation_mentions_rule(kb):
    kb.load_track(1)
    lines = kb.explain('baroque')
    assert any('[g2]' in line for line in lines)


def test_ml_features_and_probs():
    tracks = read_tracks(CONTROL)
    X = cases_to_frame([t.case for t in tracks])
    assert list(X.columns) == feature_names()
    probs = predict_proba(load_model(), tracks[0].case)
    assert abs(sum(probs.values()) - 1) < 1e-6


def test_hybrid_returns_ranked(kb):
    t = read_tracks(CONTROL)[0]
    kb.set_case(t.case)
    hyb = kb.hybrid(predict_proba(load_model(), t.case))
    finals = [h['final'] for h in hyb]
    assert finals == sorted(finals, reverse=True)
    assert hyb[0]['genre'] == t.genre


def test_nonfinite_input_ignored(kb):
    kb.set_case(Case(bpm=float('nan'), year=float('inf'), instruments={'rap_vocals': 1.0}))
    assert kb.classify()[0][0] == 'hip_hop'


def test_typicality_in_range(kb):
    kb.load_track(56)
    assert 0 < kb.typicality('techno') <= 1


def test_web_bad_track_param():
    from app.web import app
    assert app.test_client().get('/?track=abc').status_code == 404


def test_web_unsure_flag_lowers_cf():
    from app.web import app, case_from_form
    from werkzeug.datastructures import MultiDict
    form = MultiDict([('trait', 'no_pulse'), ('trait', 'drone'), ('unsure', 'drone')])
    with app.test_request_context():
        case = case_from_form(form)
    assert case.traits == {'no_pulse': 1.0, 'drone': 0.6}


def test_ontology_rejects_impossible_result():
    from app.ontology import check_case
    bad = check_case(Case(year=1995, instruments={'drum_machine': 1.0, 'strings': 1.0}), 'baroque')
    good = check_case(Case(year=1720, instruments={'harpsichord': 1.0, 'strings': 1.0}), 'baroque')
    assert bad['consistent'] is False
    assert good['consistent'] is True


# Анализ звука (синтезированные фрагменты из tools/make_test_audio.py)

AUDIO_DIR = Path(__file__).resolve().parent.parent / 'data' / 'audio'


def test_audio_key_and_pulse():
    from app.audio import analyze
    r = analyze(AUDIO_DIR / 'techno_132_minor.wav')
    assert r.key == 'ля минор'
    assert 'four_on_floor' in r.traits
    # темп либо верный, либо в вариантах x2 / x1/2
    assert any(abs(b - 132) <= 132 * 0.04 for b in [r.bpm, *r.bpm_alternatives])


def test_audio_ambient_has_no_pulse():
    from app.audio import analyze
    r = analyze(AUDIO_DIR / 'ambient_pads.wav')
    assert r.bpm is None and 'no_pulse' in r.traits
    case = r.to_case({'synthesizer': 1})
    kb = get_kb()
    kb.set_case(case)
    assert kb.classify()[0][0] == 'ambient'


def test_audio_rejects_silence(tmp_path):
    import numpy as np
    import soundfile as sf
    from app.audio import analyze
    f = tmp_path / 'silence.wav'
    sf.write(f, np.zeros(22050), 22050)
    with pytest.raises(ValueError):
        analyze(f)
