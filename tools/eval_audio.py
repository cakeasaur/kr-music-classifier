"""Проверка модуля анализа звука на синтезированных фрагментах.

Темп оценивается двумя мерами, как принято при оценке алгоритмов темпа:
  точность 1 - ошибка не больше 4 %;
  точность 2 - то же, но ошибка в 2 или 3 раза тоже засчитывается.
Затем каждый фрагмент классифицируется: признаки из звука плюс
инструменты, которые отметил бы пользователь.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.audio import analyze  # noqa: E402
from app.kb import get_kb  # noqa: E402
from app.ml import load_model, predict_proba  # noqa: E402

AUDIO = ROOT / 'data' / 'audio'
# что пользователь отметил бы руками (инструменты по звуку не определяются)
USER_INSTRUMENTS = {
    'techno_132_minor.wav': ('techno', {'drum_machine': 1, 'synthesizer': 1}),
    'house_124_major.wav': ('house', {'drum_machine': 1, 'synthesizer': 1}),
    'ambient_pads.wav': ('ambient', {'synthesizer': 1}),
    'dnb_174_breakbeat.wav': ('drum_and_bass', {'drum_machine': 1, 'sampler': 1, 'synthesizer': 1}),
    'piano_100_dmajor.wav': ('classicism', {'piano': 1}),
    'piano_80_aminor.wav': ('romanticism', {'piano': 1}),
}


def tempo_ok(est, true, factors):
    return any(abs(est - true * f) <= 0.04 * true * f for f in factors)


def main():
    kb, model = get_kb(), load_model()
    truth = json.loads((AUDIO / 'truth.json').read_text(encoding='utf-8'))
    rows = []
    for name, t in truth.items():
        r = analyze(AUDIO / name)
        genre, instr = USER_INSTRUMENTS[name]
        case = r.to_case(instr)
        kb.set_case(case)
        rules = kb.classify()
        hyb = kb.hybrid(predict_proba(model, case))
        # пользователь поправил темп (выбрал верный из вариантов x2 / x1/2)
        fixed = r.to_case(instr)
        if t['bpm'] is not None:
            fixed.bpm = t['bpm']
        kb.set_case(fixed)
        hyb_fixed = kb.hybrid(predict_proba(model, fixed))
        row = {
            'file': name, 'bpm_true': t['bpm'], 'bpm_est': r.bpm,
            'tempo_acc1': None if t['bpm'] is None else tempo_ok(r.bpm or 0, t['bpm'], [1]),
            'tempo_acc2': None if t['bpm'] is None else tempo_ok(r.bpm or 0, t['bpm'], [1, 2, 3, .5, 1 / 3]),
            'key_true': t['key'], 'key_est': r.key,
            'key_ok': None if t['key'] is None else r.key == t['key'],
            'traits_true': sorted(t['traits']), 'traits_est': sorted(r.traits),
            'energy': r.energy, 'expected_genre': genre,
            'rules_top': rules[0][0] if rules else None, 'hybrid_top': hyb[0]['genre'] if hyb else None,
            'hybrid_top_fixed_tempo': hyb_fixed[0]['genre'] if hyb_fixed else None,
        }
        rows.append(row)
        print(f"{name:24s} темп {r.bpm} ({t['bpm']}) тон. {r.key} ({t['key']}) "
              f"приёмы {row['traits_est']} -> правила {row['rules_top']}, гибрид {row['hybrid_top']}, с темпом {row['hybrid_top_fixed_tempo']} ({genre})")

    def share(key):
        vals = [x[key] for x in rows if x[key] is not None]
        return sum(vals) / len(vals)

    summary = {'tempo_acc1': share('tempo_acc1'), 'tempo_acc2': share('tempo_acc2'), 'key_acc': share('key_ok'),
               'traits_exact': sum(x['traits_true'] == x['traits_est'] for x in rows) / len(rows),
               'hybrid_acc': sum(x['hybrid_top'] == x['expected_genre'] for x in rows) / len(rows),
               'rules_acc': sum(x['rules_top'] == x['expected_genre'] for x in rows) / len(rows),
               'hybrid_acc_fixed_tempo': sum(x['hybrid_top_fixed_tempo'] == x['expected_genre']
                                             for x in rows) / len(rows)}
    print(summary)
    (ROOT / 'results' / 'audio_eval.json').write_text(
        json.dumps({'rows': rows, 'summary': summary}, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
