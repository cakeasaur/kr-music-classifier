"""Эксперименты для главы 3: точность, устойчивость к неполным данным,
сравнение прямого и обратного вывода, время ответа.

Запуск:  python -m experiments.run_experiments
Результаты: results/experiments.json, графики в figures/.
"""
from __future__ import annotations

import copy
import json
import statistics
import time

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import confusion_matrix  # noqa: E402

from app.data import CATALOG, CONTROL, read_tracks  # noqa: E402
from app.kb import ROOT, Case, get_kb  # noqa: E402
from app.ml import RESULTS_DIR, feature_names, load_model, predict_proba  # noqa: E402

FIG = ROOT / 'figures'
DROP_LEVELS = [0.0, 0.2, 0.4, 0.6]
REPEATS = 20
TIMING_REPEATS = 5


def degrade(case: Case, q: float, rng: np.random.Generator) -> Case:
    """Неполное описание: каждый признак независимо теряется с вероятностью q."""
    c = copy.deepcopy(case)
    for key in ('year', 'bpm', 'mode', 'energy', 'acoustic', 'duration'):
        if rng.random() < q:
            setattr(c, key, None)
    c.instruments = {k: v for k, v in c.instruments.items() if rng.random() >= q}
    c.traits = {k: v for k, v in c.traits.items() if rng.random() >= q}
    return c


def predict_all(kb, model, case: Case) -> dict[str, list[str]]:
    kb.set_case(case)
    rules = [g for g, _ in kb.classify('backward')]
    probs = predict_proba(model, case)
    ml = sorted(probs, key=probs.get, reverse=True)
    hybrid = [h['genre'] for h in kb.hybrid(probs)]
    return {'rules': rules, 'ml': ml, 'hybrid': hybrid}


def topk(pred: list[str], truth: str, k: int) -> bool:
    return truth in pred[:k]


def accuracy_table(kb, model, tracks) -> tuple[dict, dict]:
    hits = {m: {'top1': 0, 'top3': 0} for m in ('rules', 'ml', 'hybrid')}
    preds = {m: [] for m in hits}
    for t in tracks:
        p = predict_all(kb, model, t.case)
        for m in hits:
            hits[m]['top1'] += topk(p[m], t.genre, 1)
            hits[m]['top3'] += topk(p[m], t.genre, 3)
            preds[m].append(p[m][0] if p[m] else 'none')
    n = len(tracks)
    return {m: {k: v / n for k, v in d.items()} for m, d in hits.items()}, preds


def robustness(kb, model, tracks) -> dict:
    out = {}
    for q in DROP_LEVELS:
        acc = {m: [] for m in ('rules', 'ml', 'hybrid')}
        for rep in range(REPEATS if q > 0 else 1):
            rng = np.random.default_rng(1000 + rep)
            hits = {m: 0 for m in acc}
            for t in tracks:
                p = predict_all(kb, model, degrade(t.case, q, rng))
                for m in acc:
                    hits[m] += topk(p[m], t.genre, 1)
            for m in acc:
                acc[m].append(hits[m] / len(tracks))
        out[str(q)] = {m: {'mean': statistics.mean(v), 'std': statistics.pstdev(v)} for m, v in acc.items()}
        print(f'  пропуски {q:.0%}: ' + ', '.join(f"{m} {out[str(q)][m]['mean']:.3f}" for m in acc))
    return out


def inference_comparison(kb, tracks) -> dict:
    """Прямой и обратный вывод: число проверок правил и время.
    Для обратного вывода два режима: полная классификация (все жанры)
    и проверка одной гипотезы (эталонного жанра)."""
    res = {'backward_all': [], 'forward_all': [], 'backward_one': []}
    times = {k: [] for k in res}
    agree = 0
    for t in tracks:
        kb.set_case(t.case)
        b = kb.timed_classify('backward')
        f = kb.timed_classify('forward')
        agree += b['ranking'] == f['ranking']
        res['backward_all'].append(b['rule_checks'])
        res['forward_all'].append(f['rule_checks'])
        for _ in range(TIMING_REPEATS):
            times['backward_all'].append(kb.timed_classify('backward')['seconds'])
            times['forward_all'].append(kb.timed_classify('forward')['seconds'])
        # одна гипотеза
        kb._run('reset_inference')
        t0 = time.perf_counter()
        kb._run(f'backward(genre({t.genre}), _, _)')
        times['backward_one'].append(time.perf_counter() - t0)
        res['backward_one'].append(kb._one('py_stats(R, _)')['R'])
    return {
        'agreement': agree / len(tracks),
        'rule_checks_mean': {k: statistics.mean(v) for k, v in res.items()},
        'time_ms_mean': {k: 1000 * statistics.mean(v) for k, v in times.items()},
        'time_ms_max': {k: 1000 * max(v) for k, v in times.items()},
        'total_rules': len(kb.rules()),
    }


def hybrid_corrections(kb, model, tracks, q=0.4) -> list[dict]:
    """Примеры, где гибрид исправил ошибку одного из компонентов."""
    rng = np.random.default_rng(7)
    out = []
    for t in tracks:
        c = degrade(t.case, q, rng)
        p = predict_all(kb, model, c)
        top = {m: (p[m][0] if p[m] else 'none') for m in p}
        if top['hybrid'] == t.genre and (top['rules'] != t.genre or top['ml'] != t.genre):
            out.append({'track': f'{t.artist} - {t.title}', 'truth': t.genre, **top})
    return out


# графики
def plot_robustness(rob: dict) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=160)
    names = {'rules': 'Правила (Prolog)', 'ml': 'Случайный лес', 'hybrid': 'Гибрид'}
    styles = {'rules': ('#3E5C8A', 'o'), 'ml': ('#A0681C', 's'), 'hybrid': ('#3C7A3A', '^')}
    xs = [float(q) * 100 for q in rob]
    for m, label in names.items():
        ys = [rob[q][m]['mean'] * 100 for q in rob]
        es = [rob[q][m]['std'] * 100 for q in rob]
        color, marker = styles[m]
        ax.errorbar(xs, ys, yerr=es, label=label, color=color, marker=marker, capsize=3, linewidth=1.6)
    ax.set_xlabel('Доля потерянных признаков, %')
    ax.set_ylabel('Точность (top-1), %')
    ax.set_xticks(xs)
    ax.set_ylim(0, 105)
    ax.grid(alpha=.3)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / 'robustness.png')
    plt.close(fig)


def plot_models(ml_report: dict) -> None:
    names = list(ml_report)
    cv = [ml_report[n]['cv_accuracy'] * 100 for n in names]
    cat = [ml_report[n]['catalog']['f1'] * 100 for n in names]
    fig, ax = plt.subplots(figsize=(7.5, 4), dpi=160)
    x = np.arange(len(names))
    ax.bar(x - .18, cv, .36, label='Точность, кросс-валидация (синтетика)', color='#9DB8DE')
    ax.bar(x + .18, cat, .36, label='F1 (макро), каталог', color='#3E5C8A')
    for i, (a, b) in enumerate(zip(cv, cat)):
        ax.text(i - .18, a + 1, f'{a:.1f}', ha='center', fontsize=8)
        ax.text(i + .18, b + 1, f'{b:.1f}', ha='center', fontsize=8)
    ax.set_xticks(x, [n.replace(' (', '\n(') for n in names], fontsize=8)
    ax.set_ylim(60, 112)
    ax.set_ylabel('%')
    ax.legend(frameon=False, fontsize=8, loc='upper center', ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / 'ml_models.png')
    plt.close(fig)


def plot_importance(model) -> list[tuple[str, float]]:
    kb = get_kb()
    rf = model.steps[-1][1]
    pairs = sorted(zip(feature_names(), rf.feature_importances_), key=lambda p: -p[1])[:15]

    def ru(f):
        base = {'bpm': 'темп', 'year': 'год', 'minor': 'минор', 'energy': 'энергия',
                'acoustic': 'акустичность', 'duration': 'длительность'}
        if f in base:
            return base[f]
        code = f[2:]
        return (kb.instruments.get(code) or kb.traits.get(code))[0].split(' (')[0]

    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=160)
    ax.barh([ru(f) for f, _ in pairs][::-1], [v for _, v in pairs][::-1], color='#3E5C8A')
    ax.set_xlabel('Важность признака (уменьшение неоднородности Джини)')
    fig.tight_layout()
    fig.savefig(FIG / 'feature_importance.png')
    plt.close(fig)
    return [(ru(f), float(v)) for f, v in pairs]


def plot_confusion(truth, pred, labels, fname, title) -> None:
    kb = get_kb()
    cm = confusion_matrix(truth, pred, labels=labels)
    fig, ax = plt.subplots(figsize=(7.5, 6.5), dpi=160)
    ax.imshow(cm, cmap='Blues')
    names = [kb.genres[g][0] for g in labels]
    ax.set_xticks(range(len(labels)), names, rotation=60, ha='right', fontsize=7)
    ax.set_yticks(range(len(labels)), names, fontsize=7)
    for i in range(len(labels)):
        for j in range(len(labels)):
            if cm[i, j]:
                ax.text(j, i, cm[i, j], ha='center', va='center', fontsize=7,
                        color='white' if cm[i, j] > cm.max() / 2 else 'black')
    ax.set_xlabel('Ответ системы')
    ax.set_ylabel('Эталонный жанр')
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / fname)
    plt.close(fig)


def main() -> None:
    FIG.mkdir(exist_ok=True)
    kb = get_kb()
    model = load_model()
    catalog, control = read_tracks(CATALOG), read_tracks(CONTROL)
    everything = catalog + control
    results = {}

    print('1. Точность на полных описаниях')
    for name, ts in (('catalog', catalog), ('control', control)):
        acc, preds = accuracy_table(kb, model, ts)
        results[f'accuracy_{name}'] = acc
        print(f'  {name}: ' + ', '.join(f"{m} top1 {a['top1']:.3f} top3 {a['top3']:.3f}" for m, a in acc.items()))
        if name == 'catalog':
            labels = kb.leaf_genres()
            truth = [t.genre for t in ts]
            plot_confusion(truth, preds['rules'], labels, 'confusion_rules.png',
                           'Матрица ошибок правил на каталоге (69 произведений)')
            results['rule_errors_catalog'] = [
                {'track': f'{t.artist} - {t.title}', 'truth': t.genre, 'pred': p}
                for t, p in zip(ts, preds['rules']) if p != t.genre]

    print('2. Устойчивость к неполным данным (каталог + контроль)')
    results['robustness'] = robustness(kb, model, everything)
    results['hybrid_corrections_q40'] = hybrid_corrections(kb, model, everything)

    print('3. Прямой и обратный вывод')
    results['inference'] = inference_comparison(kb, everything)
    print('  ', results['inference'])

    ml_report = json.loads((RESULTS_DIR / 'ml_models.json').read_text(encoding='utf-8'))
    results['ml_models'] = ml_report
    results['feature_importance'] = plot_importance(model)
    plot_robustness(results['robustness'])
    plot_models(ml_report)

    (RESULTS_DIR / 'experiments.json').write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                                  encoding='utf-8')
    print('готово: results/experiments.json, figures/*.png')


if __name__ == '__main__':
    main()
