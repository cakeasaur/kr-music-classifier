"""Анализ звукового файла: признаки для базы знаний из самой записи.

Что считается:
  темп       - автокорреляция огибающей атак (librosa.feature.tempo);
               темп часто получается вдвое больше или меньше настоящего
               (такт и доля путаются), поэтому выдаются и варианты x2, x1/2;
  тональность- хромаграмма + профили Крумхансла (major/minor);
  энергия    - доля ударной части (HPSS), плотность атак, громкость;
  приёмы     - бочка на каждую долю, нет пульса, суб-бас, пэды, бурдон.

Инструменты по звуку не определяются (для этого нужна модель,
обученная на размеченных записях, а их нет) - их отмечает пользователь.
Акустичность тоже не оцениваем: остаётся неизвестной.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np

from .kb import Case

SR = 22050
HOP = 512
MAX_SECONDS = 120          # длинные файлы режем, для признаков хватает 2 минут

# Профили Крумхансла - Кесслер (вес каждой ступени в мажоре и миноре)
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
NOTES = ['до', 'до-диез', 'ре', 'ми-бемоль', 'ми', 'фа', 'фа-диез', 'соль', 'ля-бемоль', 'ля',
         'си-бемоль', 'си']

# Пороги подобраны на тестовых файлах из data/audio (см. tools/make_test_audio.py)
PULSE_MIN = 0.30           # ниже - пульса нет
FOUR_ON_FLOOR_MIN = 0.80   # доля долей, на которых есть удар бочки
SUB_BASS_MIN = 0.25        # доля энергии ниже 60 Гц
PAD_ONSETS_MAX = 1.0       # атак в секунду у протяжных пэдов (без пульса - вдвое больше)
DRONE_CHROMA_MIN = 0.22    # доля одной ноты в хромаграмме


@dataclass
class AudioReport:
    duration: float
    bpm: float | None
    bpm_alternatives: list[float]
    key: str
    mode: str
    key_corr: float
    energy: float
    rms_db: float
    onset_rate: float
    perc_share: float
    pulse_clarity: float
    kick_on_beats: float
    sub_bass_share: float
    centroid_hz: float
    traits: dict[str, float] = field(default_factory=dict)

    def to_case(self, instruments: dict[str, float] | None = None) -> Case:
        return Case(bpm=self.bpm, mode=self.mode, energy=self.energy, duration=self.duration,
                    instruments=dict(instruments or {}), traits=dict(self.traits))


def estimate_key(y: np.ndarray, sr: int) -> tuple[str, str, float]:
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP).mean(axis=1)
    best = (-2.0, 0, 'major')
    for shift in range(12):
        for mode, profile in (('major', MAJOR_PROFILE), ('minor', MINOR_PROFILE)):
            r = np.corrcoef(chroma, np.roll(profile, shift))[0, 1]
            if r > best[0]:
                best = (r, shift, mode)
    r, tonic, mode = best
    name = f"{NOTES[tonic]} {'мажор' if mode == 'major' else 'минор'}"
    return name, mode, float(r)


def pulse_clarity(onset_env: np.ndarray, sr: int) -> float:
    """Максимум нормированной автокорреляции огибающей атак
    на лагах 40-240 уд/мин. 1 - строгая пульсация, около 0 - нет пульса."""
    env = onset_env - onset_env.mean()
    ac = librosa.autocorrelate(env)
    if ac[0] <= 0:
        return 0.0
    ac = ac / ac[0]
    fps = sr / HOP
    lo, hi = int(fps * 60 / 240), int(fps * 60 / 40)
    return float(max(0.0, ac[lo:hi].max()))


def kick_on_beats(y: np.ndarray, sr: int, beats: np.ndarray) -> float:
    """Доля долей, на которых есть удар бочки: всплеск энергии ниже 150 Гц,
    причём низ в этот момент заметен и на фоне всего спектра.
    Нормировать низкую полосу саму на себя нельзя - тогда любая утечка
    (например, у фортепиано) выглядит как удар."""
    if len(beats) < 4:
        return 0.0
    spec = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
    low = spec[freqs < 150].sum(axis=0)
    share = low / (spec.sum(axis=0) + 1e-12)
    base = np.median(low) + 1e-12
    hits = []
    for b in beats:
        w = slice(max(0, b - 2), b + 3)
        if b >= len(low):
            continue
        hits.append(low[w].max() > 4 * base and share[w].max() > 0.3)
    return float(np.mean(hits)) if hits else 0.0


def sub_bass_share(y: np.ndarray, sr: int) -> float:
    spec = np.abs(librosa.stft(y, n_fft=4096, hop_length=HOP)) ** 2
    freqs = librosa.fft_frequencies(sr=sr, n_fft=4096)
    total = spec.sum()
    return float(spec[freqs < 60].sum() / total) if total > 0 else 0.0


def analyze(path: str | Path) -> AudioReport:
    y, sr = librosa.load(path, sr=SR, mono=True, duration=MAX_SECONDS)
    if y.size == 0 or not np.any(y):
        raise ValueError('пустой или беззвучный файл')
    duration = float(librosa.get_duration(path=path))

    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    clarity = pulse_clarity(onset_env, sr)
    # стандартный априорный закон librosa (около 120 уд/мин) снижает
    # ошибки «в два раза»; с равномерным темп чаще уезжал на октаву
    tempo = float(librosa.feature.tempo(onset_envelope=onset_env, sr=sr, hop_length=HOP)[0])
    _, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=HOP, bpm=tempo)
    onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=HOP)
    onset_rate = len(onsets) / (len(y) / sr)

    key, mode, key_corr = estimate_key(y, sr)
    rms = librosa.feature.rms(y=y, hop_length=HOP)[0]
    rms_db = float(20 * np.log10(rms.mean() + 1e-9))
    # Громкость сама по себе мало что говорит (записи сводят «в ноль»),
    # поэтому энергия - это в основном доля ударной составляющей (HPSS)
    # и плотность атак, громкость - с малым весом.
    harm, perc = librosa.effects.hpss(y)
    perc_share = float((perc ** 2).sum() / ((harm ** 2).sum() + (perc ** 2).sum() + 1e-12))
    energy = (0.5 * np.clip(perc_share / 0.5, 0, 1) + 0.3 * np.clip(onset_rate / 6, 0, 1)
              + 0.2 * np.clip((rms_db + 40) / 34, 0, 1))
    centroid = float(librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=HOP).mean())
    kick = kick_on_beats(y, sr, beats)
    sub = sub_bass_share(y, sr)

    traits = {}
    no_pulse = clarity < PULSE_MIN
    if no_pulse:
        traits['no_pulse'] = 1.0
    elif kick >= FOUR_ON_FLOOR_MIN:
        traits['four_on_floor'] = 1.0
    if sub >= SUB_BASS_MIN:
        traits['sub_bass'] = 1.0
    if onset_rate <= PAD_ONSETS_MAX or (no_pulse and onset_rate <= 2 * PAD_ONSETS_MAX):
        traits['sustained_pads'] = 0.6     # признак косвенный - уверенность ниже
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP).mean(axis=1)
    if no_pulse and chroma.max() / chroma.sum() >= DRONE_CHROMA_MIN:
        traits['drone'] = 0.6

    return AudioReport(
        duration=duration, bpm=None if no_pulse else round(tempo, 1),
        bpm_alternatives=[] if no_pulse else [round(tempo * k, 1) for k in (0.5, 2)
                                              if 40 <= tempo * k <= 320],
        key=key, mode=mode,
        key_corr=key_corr, energy=round(float(energy), 2), rms_db=round(rms_db, 1),
        onset_rate=round(onset_rate, 2), perc_share=round(perc_share, 2), pulse_clarity=round(clarity, 2),
        kick_on_beats=round(kick, 2), sub_bass_share=round(sub, 3), centroid_hz=round(centroid),
        traits=traits)
