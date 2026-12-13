"""Чтение каталогов произведений и перевод строки CSV в Case."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .kb import ROOT, Case

CATALOG = ROOT / 'data' / 'tracks.csv'
CONTROL = ROOT / 'data' / 'tracks_control.csv'


@dataclass
class Track:
    id: int
    title: str
    artist: str
    genre: str
    case: Case


def read_tracks(path: Path = CATALOG) -> list[Track]:
    out = []
    with path.open(encoding='utf-8') as f:
        for r in csv.DictReader(f):
            case = Case(
                year=int(r['year']),
                bpm=float(r['bpm']),
                mode=r['mode'],
                energy=float(r['energy']),
                acoustic=float(r['acousticness']),
                duration=float(r['duration_s']),
                instruments={i: 1.0 for i in r['instruments'].split(';') if i},
                traits={t: 1.0 for t in r['traits'].split(';') if t},
            )
            out.append(Track(int(r['id']), r['title'], r['artist'], r['genre'], case))
    return out
