"""Генерация kb/catalog.pl из data/tracks.csv.

CSV - единственный источник данных о произведениях; Prolog-факты
пересобираются из него, чтобы не держать две копии вручную.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'data' / 'tracks.csv'
DST = ROOT / 'kb' / 'catalog.pl'

NUMERIC = ('year', 'bpm', 'duration_s', 'energy', 'acousticness')
# Имена признаков в базе знаний короче, чем в CSV.
KB_NAME = {'duration_s': 'duration', 'acousticness': 'acoustic'}


def quote(text: str) -> str:
    """Атом Prolog в одинарных кавычках с экранированием."""
    return "'" + text.replace('\\', '\\\\').replace("'", "\\'") + "'"


def main() -> None:
    rows = list(csv.DictReader(SRC.open(encoding='utf-8')))
    out = [
        '% Каталог произведений. ФАЙЛ СГЕНЕРИРОВАН tools/build_catalog.py',
        '% из data/tracks.csv - правки вносить в CSV.',
        ':- encoding(utf8).',
        '',
        '% track(Ид, Название, Исполнитель, Год, ЭталонныйЖанр)',
    ]
    for r in rows:
        out.append(f"track({r['id']}, {quote(r['title'])}, {quote(r['artist'])}, "
                   f"{r['year']}, {r['genre']}).")
    out += ['', '% track_performer(Ид, Тип): composer | soloist | band | orchestra']
    for r in rows:
        out.append(f"track_performer({r['id']}, {r['performer']}).")
    out += ['', '% track_value(Ид, Признак, Значение)']
    for r in rows:
        for key in NUMERIC:
            out.append(f"track_value({r['id']}, {KB_NAME.get(key, key)}, {r[key]}).")
        out.append(f"track_value({r['id']}, mode, {r['mode']}).")
    out += ['', '% track_instr(Ид, Инструмент)']
    for r in rows:
        for instr in filter(None, r['instruments'].split(';')):
            out.append(f"track_instr({r['id']}, {instr}).")
    out += ['', '% track_trait(Ид, Приём)']
    for r in rows:
        for trait in filter(None, r['traits'].split(';')):
            out.append(f"track_trait({r['id']}, {trait}).")
    DST.write_text('\n'.join(out) + '\n', encoding='utf-8')
    print(f'{DST.name}: {len(rows)} произведений')


if __name__ == '__main__':
    main()
