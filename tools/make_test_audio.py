"""Синтез тестовых звуковых фрагментов с заранее известными признаками.

Чужие записи брать нельзя (авторские права), поэтому для проверки
модуля app/audio.py фрагменты синтезируются: известны темп, тональность,
наличие бочки на каждую долю и т. д. Эталон пишется в data/audio/truth.json.
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'audio'
SR = 22050
rng = np.random.default_rng(1)


def note(n):
    """Частота по номеру MIDI."""
    return 440.0 * 2 ** ((n - 69) / 12)


def env_adsr(n, a=0.01, r=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4))
    tail = int(r * SR)
    if tail and tail < n:
        e[-tail:] *= np.linspace(1, 0, tail)
    return e


def tone(freq, dur, harmonics=(1, .5, .3, .15), decay=None, a=0.01):
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = sum(h * np.sin(2 * np.pi * freq * (k + 1) * t) for k, h in enumerate(harmonics))
    y *= env_adsr(n, a=a)
    if decay:
        y *= np.exp(-t / decay)
    return y


def kick(dur=0.35):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 50 + 70 * np.exp(-t * 25)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def snare(dur=0.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    return (rng.normal(0, 1, n) * 0.6 + np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18)


def hat(dur=0.05):
    n = int(dur * SR)
    x = rng.normal(0, 1, n)
    x = np.diff(x, prepend=0)          # грубый фильтр верхних частот
    return x * np.exp(-np.arange(n) / SR * 80) * 0.3


def place(buf, sound, at):
    i = int(at * SR)
    j = min(len(buf), i + len(sound))
    if i < len(buf):
        buf[i:j] += sound[:j - i]


def chord(buf, notes, start, dur, **kw):
    for n in notes:
        place(buf, tone(note(n), dur, **kw) * 0.15, start)


def normalize(y, peak=0.8):
    return y / (np.abs(y).max() + 1e-9) * peak


def four_on_floor(bpm, seconds, chords, minor_bass):
    beat = 60 / bpm
    buf = np.zeros(int(seconds * SR))
    for i in range(int(seconds / beat)):
        t = i * beat
        place(buf, kick(), t)
        place(buf, hat(), t + beat / 2)
        if i % 2 == 1:
            place(buf, snare() * 0.5, t)
    for i in range(int(seconds / (4 * beat))):
        notes = chords[i % len(chords)]
        chord(buf, notes, i * 4 * beat, 4 * beat, a=0.02)
        place(buf, tone(note(notes[0] - 24), 4 * beat, (1, .3)) * 0.3, i * 4 * beat)
    return buf


def ambient(seconds):
    buf = np.zeros(int(seconds * SR))
    prog = [[60, 64, 67], [65, 69, 72], [67, 71, 74], [60, 64, 67]]   # до мажор: C-F-G-C
    seg = seconds / len(prog)
    for i, notes in enumerate(prog):
        chord(buf, notes, i * seg, seg + 2, harmonics=(1, .2), a=2.5)
    place(buf, tone(note(36), seconds, (1, .4)) * 0.4, 0)            # бурдон «до»
    return buf


def breakbeat(bpm, seconds):
    beat = 60 / bpm
    buf = np.zeros(int(seconds * SR))
    for bar in range(int(seconds / (4 * beat))):
        t0 = bar * 4 * beat
        for b in (0, 2.5):
            place(buf, kick(), t0 + b * beat)
        for b in (1, 3):
            place(buf, snare(), t0 + b * beat)
        for k in range(8):
            place(buf, hat(), t0 + k * beat / 2)
    sub = tone(note(28), seconds, (1,)) * 0.5                       # ми, 41 Гц
    return buf + sub


def piano_piece(bpm, seconds, scale_notes):
    beat = 60 / bpm
    buf = np.zeros(int(seconds * SR))
    for i in range(int(seconds / (beat / 2))):
        n = scale_notes[i % len(scale_notes)]
        place(buf, tone(note(n), 1.2, (1, .6, .3, .2, .1), decay=0.5, a=0.003) * 0.5, i * beat / 2)
    return buf


CLIPS = {
    'techno_132_minor.wav': (lambda: four_on_floor(132, 30, [[57, 60, 64], [53, 57, 60], [55, 59, 62]], True),
                             {'bpm': 132, 'mode': 'minor', 'key': 'ля минор', 'traits': ['four_on_floor']}),
    'house_124_major.wav': (lambda: four_on_floor(124, 30, [[60, 64, 67], [65, 69, 72], [67, 71, 74]], False),
                            {'bpm': 124, 'mode': 'major', 'key': 'до мажор', 'traits': ['four_on_floor']}),
    'ambient_pads.wav': (lambda: ambient(40),
                         {'bpm': None, 'mode': 'major', 'key': 'до мажор',
                          'traits': ['no_pulse', 'sustained_pads', 'drone']}),
    'dnb_174_breakbeat.wav': (lambda: breakbeat(174, 30),
                              {'bpm': 174, 'mode': None, 'key': None, 'traits': ['sub_bass']}),
    'piano_100_dmajor.wav': (lambda: piano_piece(100, 30, [62, 66, 69, 74, 69, 66, 64, 67, 71, 67, 62, 61]),
                             {'bpm': 100, 'mode': 'major', 'key': 'ре мажор', 'traits': []}),
    'piano_80_aminor.wav': (lambda: piano_piece(80, 30, [57, 60, 64, 69, 64, 60, 57, 60, 64, 69, 64, 60, 52, 56, 59, 64, 59, 56]),
                            {'bpm': 80, 'mode': 'minor', 'key': 'ля минор', 'traits': []}),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    truth = {}
    for name, (make, info) in CLIPS.items():
        sf.write(OUT / name, normalize(make()), SR)
        truth[name] = info
    (OUT / 'truth.json').write_text(json.dumps(truth, ensure_ascii=False, indent=2), encoding='utf-8')
    print('записано:', ', '.join(CLIPS))


if __name__ == '__main__':
    main()
