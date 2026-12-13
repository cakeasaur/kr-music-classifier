"""Веб-интерфейс экспертной системы (Flask).

Запуск:  python -m app.web   ->  http://127.0.0.1:5000
"""
from __future__ import annotations

import json
import math
import tempfile
from pathlib import Path
import time
from functools import lru_cache

from flask import Flask, Response, abort, render_template, request, send_file

from . import audio, ontology, semnet_viz
from .data import CATALOG, CONTROL, read_tracks
from .kb import ROOT, Case, get_kb
from .ml import load_model, predict_proba

app = Flask(__name__, template_folder='templates', static_folder='static')
app.config['MAX_CONTENT_LENGTH'] = 40 * 1024 * 1024
AUDIO_EXT = {'.wav', '.mp3', '.flac', '.ogg'}

AXIS_RU = {'era': 'Эпоха', 'tempo': 'Темп', 'sound': 'Звучание', 'ensemble': 'Состав',
           'idiom': 'Музыкальная идиома', 'mood': 'Настроение'}
SLOT_RU = {'description': 'Описание', 'period': 'Эпоха', 'sound': 'Звучание',
           'typical_ensemble': 'Типичный состав', 'improvisation': 'Импровизация',
           'typical_instruments': 'Типичные инструменты', 'typical_traits': 'Характерные приёмы',
           'typical_bpm': 'Типичный темп', 'representatives': 'Представители'}
GROUP_RU = {'string': 'Струнные', 'keyboard': 'Клавишные', 'wind': 'Духовые', 'voice': 'Голос',
            'electric': 'Электроинструменты', 'percussion': 'Ударные',
            'electronic': 'Электронные', 'ensemble': 'Коллективы'}
ASPECT_RU = {'texture': 'Фактура', 'harmony': 'Гармония', 'dynamics': 'Динамика',
             'rhythm': 'Ритм', 'technique': 'Техника исполнения', 'sound': 'Звук', 'form': 'Форма'}
MODE_RU = {'backward': 'обратный вывод', 'forward': 'прямой вывод', 'hybrid': 'гибридный вывод'}


@lru_cache(maxsize=1)
def tracks() -> dict[int, object]:
    return {t.id: t for t in read_tracks(CATALOG) + read_tracks(CONTROL)}


@lru_cache(maxsize=1)
def model():
    return load_model()


def grouped(vocab: dict, names: dict) -> list[tuple[str, list[tuple[str, str]]]]:
    groups: dict[str, list] = {}
    for code, (label, group) in vocab.items():
        groups.setdefault(group, []).append((code, label))
    return [(names.get(g, g), items) for g, items in groups.items()]


def case_from_form(form) -> Case:
    def num(key, cast=float):
        v = form.get(key, '').strip().replace(',', '.')
        try:
            x = float(v) if v else None
        except ValueError:
            return None
        # nan и inf отбрасываем: это не измерение, а мусор ввода
        return cast(x) if x is not None and math.isfinite(x) else None

    unsure = set(form.getlist('unsure'))
    kb = get_kb()

    def facts(prefix: str, vocab) -> dict[str, float]:
        # Отмеченное «не уверен» получает КУ 0,6 вместо 1,0.
        return {c: (0.6 if c in unsure else 1.0) for c in form.getlist(prefix) if c in vocab}

    mode = form.get('mode')
    return Case(year=num('year', int), bpm=num('bpm'), mode=mode if mode in ('major', 'minor') else None,
                energy=num('energy'), acoustic=num('acoustic'), duration=num('duration'),
                instruments=facts('instr', kb.instruments), traits=facts('trait', kb.traits))


def case_to_form(case: Case) -> dict:
    return {'year': case.year, 'bpm': case.bpm, 'mode': case.mode, 'energy': case.energy,
            'acoustic': case.acoustic, 'duration': case.duration,
            'instr': set(case.instruments), 'trait': set(case.traits), 'unsure': set()}


def run_inference(case: Case, mode: str) -> dict:
    kb = get_kb()
    kb.set_case(case)
    t0 = time.perf_counter()
    probs = predict_proba(model(), case)
    ml_rank = sorted(probs.items(), key=lambda p: -p[1])
    if mode == 'hybrid':
        hyb = kb.hybrid(probs)
        ranking = [(h['genre'], h['final']) for h in hyb]
    else:
        hyb = None
        ranking = kb.classify(mode)
    agenda = kb.agenda() if mode == 'forward' else []
    elapsed = (time.perf_counter() - t0) * 1000
    best = ranking[0][0] if ranking else None
    result = {
        'mode': mode, 'mode_ru': MODE_RU[mode], 'ranking': ranking, 'ml': ml_rank[:5], 'hybrid': hyb,
        'agenda': agenda, 'ms': elapsed, 'best': best, 'axes': kb.axes(),
        'stats': kb._one('py_stats(R, G)'),
    }
    if best:
        result['path'] = kb.path(best)
        result['explain'] = kb.explain(best)
        result['frame'] = kb.frame(best)
        result['typicality'] = kb.typicality(best)
        result['nearest'] = kb.nearest(best)[:3]
    # «Почему не …» - для ближайших альтернатив и для лучшего ответа ML.
    alts = [g for g, _ in ranking[1:3]]
    if ml_rank and ml_rank[0][0] not in alts and ml_rank[0][0] != best:
        alts.append(ml_rank[0][0])
    result['why_not'] = [(g, kb.why_not(g)) for g in alts]
    return result


@app.context_processor
def inject():
    kb = get_kb()
    return {'gname': lambda g: kb.genres.get(g, (g,))[0], 'AXIS_RU': AXIS_RU, 'SLOT_RU': SLOT_RU}


@app.route('/', methods=['GET', 'POST'])
def index():
    kb = get_kb()
    mode = request.values.get('inference', 'backward')
    if mode not in MODE_RU:
        mode = 'backward'
    result, form, track, report, audio_error = None, None, None, None, None
    if request.method == 'POST':
        case = case_from_form(request.form)
        upload = request.files.get('audio')
        if upload and upload.filename:
            report, audio_error = analyze_upload(upload)
            if report:
                merge_audio(case, report)
        form = case_to_form(case)
        form['unsure'] = set(request.form.getlist('unsure'))
        result = run_inference(case, mode)
    elif request.args.get('track'):
        arg = request.args['track']
        track = tracks().get(int(arg)) if arg.isdigit() else None
        if track is None:
            abort(404)
        form = case_to_form(track.case)
        result = run_inference(track.case, mode)
    return render_template(
        'index.html', result=result, form=form or case_to_form(Case()),
        track=track, mode=mode, modes=MODE_RU, report=report, audio_error=audio_error,
        all_tracks=sorted(tracks().values(), key=lambda t: t.id),
        instr_groups=grouped(kb.instruments, GROUP_RU), trait_groups=grouped(kb.traits, ASPECT_RU))


def analyze_upload(upload):
    ext = Path(upload.filename).suffix.lower()
    if ext not in AUDIO_EXT:
        return None, f'формат {ext or "?"} не поддерживается (нужен WAV, MP3, FLAC или OGG)'
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / ('upload' + ext)
        upload.save(path)
        try:
            return audio.analyze(path), None
        except Exception as e:  # битый файл, неизвестный кодек и т. п.
            return None, f'не удалось разобрать файл: {e}'


def merge_audio(case: Case, report) -> None:
    """Измеренное по звуку заменяет числа из формы; приёмы добавляются
    к отмеченным вручную. Год, акустичность и инструменты - из формы."""
    case.bpm = report.bpm
    case.mode = report.mode
    case.energy = report.energy
    case.duration = report.duration
    for t, cf in report.traits.items():
        case.traits.setdefault(t, cf)


@app.post('/ontology-check')
def ontology_check():
    case = case_from_form(request.form)
    genre = request.form.get('genre', '')
    if genre not in get_kb().genres:
        abort(400)
    t0 = time.perf_counter()
    res = ontology.check_case(case, genre)
    res['seconds'] = time.perf_counter() - t0
    res['genre'] = get_kb().genres[genre][0]
    return res


@app.route('/catalog')
def catalog():
    kb = get_kb()
    rows = []
    for t in sorted(tracks().values(), key=lambda t: t.id):
        kb.set_case(t.case)
        rules = kb.classify('backward')
        probs = predict_proba(model(), t.case)
        hyb = kb.hybrid(probs)
        ml_best = max(probs, key=probs.get)
        rows.append({'t': t, 'set': 'каталог' if t.id < 100 else 'контроль',
                     'rules': rules[0] if rules else ('-', 0.0),
                     'ml': (ml_best, probs[ml_best]),
                     'hybrid': (hyb[0]['genre'], hyb[0]['final']) if hyb else ('-', 0.0)})
    n = len(rows) or 1
    acc = {k: sum(r[k][0] == r['t'].genre for r in rows) / n for k in ('rules', 'ml', 'hybrid')}
    return render_template('catalog.html', rows=rows, acc=acc)


@app.route('/network')
def network():
    kb = get_kb()
    a, b = request.args.get('a', 'bebop'), request.args.get('b', 'heavy_metal')
    center = request.args.get('center', 'jazz')
    nodes = sorted(set(kb.genres) | set(kb.instruments) | set(kb.traits))
    try:
        path = kb.semantic_path(a, b)
    except ValueError:
        path = []
    chain = []
    if a in kb.genres and b in kb.genres:
        chain = kb.influence(a, b)
    nearest = kb.nearest(center) if center in kb.genres else []
    return render_template('network.html', a=a, b=b, center=center, nodes=nodes, path=path,
                           chain=chain, nearest=nearest, name=kb.name)


@app.route('/network.png')
def network_png():
    kb = get_kb()
    g = semnet_viz.build_graph()
    center = request.args.get('center')
    if center:
        if center not in g:
            abort(404)
        h = semnet_viz.subgraph(g, None, center, 1)
        png = semnet_viz.render(h, f'Окрестность понятия «{kb.name(center)}»', size=(10, 7))
    else:
        png = semnet_viz.render(semnet_viz.subgraph(g, {'is_a', 'influenced', 'period'}),
                                'Жанры, эпохи и влияния')
    return Response(png, mimetype='image/png')


@lru_cache(maxsize=1)
def ontology_summary() -> dict:
    world, onto, _ = ontology.build()
    ontology.save(onto)
    t0 = time.perf_counter()
    ontology.reason(onto, world)
    elapsed = time.perf_counter() - t0
    tree = []

    def walk(cls, depth):
        label = cls.label.first() or cls.name
        n = len(list(cls.instances())) if depth else None
        tree.append((depth, cls.name, str(label), n))
        for sub in sorted(cls.subclasses(), key=lambda c: c.name):
            walk(sub, depth + 1)

    for root in ('Track', 'Performer', 'Instrument', 'Trait'):
        walk(onto[root], 0)
    return {
        'stats': {'Классы': len(list(onto.classes())), 'Индивиды': len(list(onto.individuals())),
                  'Объектные свойства': len(list(onto.object_properties())),
                  'Свойства-данные': len(list(onto.data_properties()))},
        'tree': tree, 'defined': ontology.defined_memberships(onto),
        'defined_ru': ontology.DEFINED, 'reason_s': elapsed,
        'inconsistent_detected': ontology.inconsistency_demo(),
    }


@app.route('/ontology')
def onto_page():
    return render_template('ontology.html', s=ontology_summary())


@app.route('/ontology/music.owl')
def onto_file():
    ontology_summary()
    return send_file(ontology.ONTO_FILE, as_attachment=True)


@app.route('/kb')
def kb_page():
    kb = get_kb()
    return render_template('kb.html', rules=kb.rules(), problems=kb.check())


@app.route('/experiments')
def experiments():
    path = ROOT / 'results' / 'experiments.json'
    if not path.exists():
        return render_template('experiments.html', r=None)
    return render_template('experiments.html', r=json.loads(path.read_text(encoding='utf-8')))


@app.route('/figures/<name>')
def figure(name):
    p = (ROOT / 'figures' / name).resolve()
    if p.parent != (ROOT / 'figures').resolve() or not p.exists():
        abort(404)
    return send_file(p)


def main() -> None:
    get_kb()
    # PySWIP не потокобезопасен: однопоточный сервер.
    app.run(host='127.0.0.1', port=5000, debug=False, threaded=False)


if __name__ == '__main__':
    main()
