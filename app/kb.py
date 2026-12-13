"""Мост Python - Prolog (PySWIP).

Вся работа с базой знаний идёт через класс KnowledgeBase. SWI-Prolog
однопоточен с точки зрения PySWIP, поэтому каждый вызов защищён
блокировкой (Flask может обслуживать запросы из разных потоков).
"""
from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KB_FILE = ROOT / 'kb' / 'music.pl'
SWIPL_HOME = Path(os.environ.get('SWIPL_HOME', r'C:\Program Files\swipl'))

# PySWIP ищет libswipl через PATH - добавляем каталог bin до импорта.
os.environ['PATH'] = str(SWIPL_HOME / 'bin') + os.pathsep + os.environ.get('PATH', '')

from pyswip import Prolog  # noqa: E402

NUMERIC_KEYS = ('year', 'bpm', 'energy', 'acoustic', 'duration')
MODES = ('major', 'minor')


@dataclass
class Case:
    """Описание произведения, которое классифицирует система.

    Числовые признаки могут отсутствовать (None) - это и есть
    неполные данные, с которыми должен справляться вывод.
    instruments/traits: код -> коэффициент уверенности пользователя.
    """
    year: int | None = None
    bpm: float | None = None
    mode: str | None = None
    energy: float | None = None
    acoustic: float | None = None
    duration: float | None = None
    instruments: dict[str, float] = field(default_factory=dict)
    traits: dict[str, float] = field(default_factory=dict)


class KnowledgeBase:
    def __init__(self, kb_file: Path = KB_FILE):
        self._lock = threading.RLock()
        self._pl = Prolog()
        # consult понимает только прямые слэши
        self._pl.consult(kb_file.as_posix())
        self.instruments = self._vocab('instr')
        self.traits = self._vocab('trait')
        self.genres = self._genres()

    # helpers
    def _one(self, goal: str) -> dict:
        with self._lock:
            res = list(self._pl.query(goal, maxresult=1))
        if not res:
            raise RuntimeError(f'Prolog-запрос не выполнен: {goal}')
        return res[0]

    def _run(self, goal: str) -> bool:
        with self._lock:
            return bool(list(self._pl.query(goal, maxresult=1)))

    def _vocab(self, kind: str) -> dict[str, tuple[str, str]]:
        r = self._one(f'py_vocab({kind}, C, N, G)')
        return {c: (n, g) for c, n, g in zip(r['C'], r['N'], r['G'])}

    def _genres(self) -> dict[str, tuple[str, str]]:
        r = self._one('py_genres(C, N, P)')
        return {c: (n, p) for c, n, p in zip(r['C'], r['N'], r['P'])}

    def leaf_genres(self) -> list[str]:
        parents = {p for _, p in self.genres.values()}
        return [g for g in self.genres if g not in parents]

    def name(self, code: str) -> str:
        r = self._one(f'name_of({code}, N)')
        return r['N']

    # случай
    def set_case(self, case: Case) -> None:
        """Записать случай в рабочую память Prolog.

        Коды проверяются по словарю, числа приводятся к float - в
        запрос не попадает произвольный текст пользователя.
        """
        with self._lock:
            self._run('clear_case')
            for key in NUMERIC_KEYS:
                value = getattr(case, key)
                if value is not None and math.isfinite(value):
                    self._run(f'assertz(case_value({key}, {float(value)!r}))')
            if case.mode in MODES:
                self._run(f'assertz(case_value(mode, {case.mode}))')
            for code, cf in case.instruments.items():
                if code in self.instruments:
                    self._run(f'assertz(case_fact(instr, {code}, {float(cf)!r}))')
            for code, cf in case.traits.items():
                if code in self.traits:
                    self._run(f'assertz(case_fact(trait, {code}, {float(cf)!r}))')

    def load_track(self, track_id: int) -> None:
        self._run(f'load_track({int(track_id)})')

    # вывод
    def classify(self, mode: str = 'backward') -> list[tuple[str, float]]:
        assert mode in ('backward', 'forward')
        with self._lock:
            self._run('reset_inference')
            r = self._one(f'py_classify({mode}, G, C)')
        return list(zip(r['G'], map(float, r['C'])))

    def timed_classify(self, mode: str) -> dict:
        """Классификация с замером времени и числа проверенных правил."""
        with self._lock:
            self._run('reset_inference')
            t0 = time.perf_counter()
            r = self._one(f'py_classify({mode}, G, C)')
            elapsed = time.perf_counter() - t0
            s = self._one('py_stats(R, Gl)')
        return {'ranking': list(zip(r['G'], map(float, r['C']))),
                'seconds': elapsed, 'rule_checks': s['R'], 'goals': s['Gl']}

    def rule_scores(self) -> dict[str, float]:
        """КУ правил для всех листовых жанров (включая <= 0)."""
        r = self._one('py_rule_scores(G, C)')
        return dict(zip(r['G'], map(float, r['C'])))

    def hybrid(self, ml_probs: dict[str, float]) -> list[dict]:
        genres = '[' + ','.join(g for g in ml_probs if g in self.genres) + ']'
        probs = '[' + ','.join(repr(float(ml_probs[g])) for g in ml_probs if g in self.genres) + ']'
        with self._lock:
            self._run(f'py_set_ml({genres}, {probs})')
            r = self._one('py_hybrid(G, F, R, M)')
        return [{'genre': g, 'final': float(f), 'rules': float(rc), 'ml': float(m)}
                for g, f, rc, m in zip(r['G'], r['F'], r['R'], r['M'])]

    def axes(self) -> dict[str, list[tuple[str, str, float]]]:
        out = {}
        for axis in ('era', 'tempo', 'sound', 'ensemble', 'idiom', 'mood'):
            r = self._one(f'py_axis({axis}, V, N, C)')
            out[axis] = list(zip(r['V'], r['N'], map(float, r['C'])))
        return out

    def explain(self, genre: str) -> list[str]:
        self._check_genre(genre)
        return self._one(f'explain(genre({genre}), L)')['L']

    def why_not(self, genre: str) -> list[str]:
        self._check_genre(genre)
        return self._one(f'why_not({genre}, L)')['L']

    def agenda(self) -> list[dict]:
        """Журнал прямого вывода (после classify('forward'))."""
        r = self._one('py_agenda(S, R, C, X)')
        return [{'step': s, 'rule': rule, 'concept': c, 'contribution': float(x)}
                for s, rule, c, x in zip(r['S'], r['R'], r['C'], r['X'])]

    # фреймы, таксономия
    def path(self, genre: str) -> list[tuple[str, str]]:
        self._check_genre(genre)
        r = self._one(f'py_path({genre}, P, N)')
        return list(zip(r['P'], r['N']))

    def frame(self, genre: str) -> list[tuple[str, str, str]]:
        self._check_genre(genre)
        r = self._one(f'py_frame({genre}, S, V, Src)')
        return list(zip(r['S'], r['V'], r['Src']))

    def typicality(self, genre: str) -> float:
        self._check_genre(genre)
        return float(self._one(f'py_typicality({genre}, S)')['S'])

    # семантическая сеть
    def links(self) -> list[tuple[str, str, str]]:
        r = self._one('py_links(F, R, T)')
        return list(zip(r['F'], r['R'], r['T']))

    def semantic_path(self, a: str, b: str) -> list[str]:
        self._check_node(a)
        self._check_node(b)
        return self._one(f'py_semantic_path({a}, {b}, L)')['L']

    def nearest(self, genre: str) -> list[tuple[str, float]]:
        self._check_genre(genre)
        r = self._one(f'py_nearest({genre}, G, S)')
        return list(zip(r['G'], map(float, r['S'])))

    def influence(self, a: str, b: str) -> list[str]:
        self._check_genre(a)
        self._check_genre(b)
        return self._one(f'py_influence({a}, {b}, C)')['C']

    # прочее
    def rules(self) -> list[dict]:
        r = self._one('py_rules(I, C, F, T)')
        return [{'id': i, 'conclusion': c, 'cf': float(f), 'text': t}
                for i, c, f, t in zip(r['I'], r['C'], r['F'], r['T'])]

    def check(self) -> list[str]:
        return [str(p) for p in self._one('check_kb(P)')['P']]

    def _check_genre(self, g: str) -> None:
        if g not in self.genres:
            raise ValueError(f'неизвестный жанр: {g}')

    def _check_node(self, x: str) -> None:
        eras = {'baroque_era', 'classical_era', 'romantic_era', 'early_20th', 'postwar', 'digital_era'}
        if x not in self.genres and x not in self.instruments and x not in self.traits and x not in eras:
            raise ValueError(f'неизвестное понятие: {x}')


_kb: KnowledgeBase | None = None


def get_kb() -> KnowledgeBase:
    """Единственный экземпляр: PySWIP не поддерживает несколько машин Prolog."""
    global _kb
    if _kb is None:
        _kb = KnowledgeBase()
    return _kb
