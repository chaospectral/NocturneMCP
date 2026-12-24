"""What an instrument makes of a written part, measured on the audio of its track: the octave it really sounds in, whether it is only rumble, whether long notes hold.

Why: on 2026-12-24 two bass presets of a synthesizer had their main octave at 32'. Every note was proved in MIDI and every level was right, and still both parts sounded two octaves
below the page: a bass on D0 at 9 Hz. The listener called it mumbling. Notes and meters do not show this, a spectrum does."""
from __future__ import annotations

import math
from collections import Counter
from typing import Sequence

import numpy as np

from ..theory.core import Note

SHARE = .1  # of the energy that the odd partials of an octave need, to count as sounding
RUMBLE = -12.0  # dB: with less than this above 250 Hz a part is felt, not heard as notes (heuristic: heard as mumbling at -16, better at -10)
FADE = -9.0  # dB a long note may lose


def _hz(p: int) -> float:
    return 440 * 2 ** ((p - 69) / 12)


def _runs(notes: Sequence[Note], gap: float = .3) -> list[tuple[int, float, float, int]]:
    """Repeated notes of one pitch as one stretch (pitch, start, end, strokes): a sixteenth is too short to tell low octaves apart."""
    out: list[list] = []
    for n in sorted(notes, key=lambda n: n.start):
        if out and out[-1][0] == n.pitch and n.start - out[-1][2] <= gap:
            out[-1][2] = n.end
            out[-1][3] += 1
        else:
            out.append([n.pitch, n.start, n.end, 1])
    return [tuple(r) for r in out]


def octave_of(y: np.ndarray, sr: int, pitch: int, strokes: int = 1) -> int | None:
    """Octaves between the written pitch and the lowest one that sounds. A tone has all multiples of its frequency; the octave below it would add the odd multiples of half of it.
    So the lowest octave whose odd partials carry energy is the one that is heard.
    Repeated strokes split a partial into lines as far apart as the strokes are fast; the nearest lies up to half of that beside it."""
    t = y.size / sr
    size = 2 ** math.ceil(math.log2(4 * y.size))
    p = np.abs(np.fft.rfft(y * np.hanning(y.size), size)) ** 2
    q = np.fft.rfftfreq(size, 1 / sr)
    total = p[(q >= 5) & (q < 5000)].sum()
    if total <= 0:
        return None
    for k in range(-3, 4):
        f = _hz(pitch) * 2.0 ** k
        half = 1.5 / t + .012 * f + (strokes / t / 2 if strokes > 1 else 0)
        if f < 5 or half > f / 3:  # not to be told apart in so short a stretch
            continue
        if sum(p[abs(q - m * f) <= half].sum() for m in (1, 3, 5, 7)) / total >= SHARE:
            return k
    return None


def measure(x: np.ndarray, sr: int, notes: Sequence[Note], bpm: float, from_beat: float = 0.0) -> dict:
    """x: audio of this part alone, beginning at from_beat, constant tempo."""
    y = x.mean(1) if x.ndim > 1 else x
    sec = 60 / bpm
    cut = lambda a, z: y[max(0, round((a - from_beat) * sec * sr)):max(0, round((z - from_beat) * sec * sr))]  # noqa: E731
    last = from_beat + y.size / sr / sec
    whole = [n for n in notes if n.start >= from_beat - 1e-6 and n.end <= last + 1e-6]
    here = [Note(n.pitch, a, z - a, n.velocity) for n in notes if (z := min(n.end, last)) - (a := max(n.start, from_beat)) > 1e-3]  # a drone may begin before the audio
    if not here:
        raise ValueError("no planned note lies within this audio: is from_bar the bar where the export begins?")
    if float(np.abs(y).max()) < 1e-4:
        raise ValueError("the audio is silent")
    votes: Counter[int] = Counter()
    for p, a, z, k in sorted(_runs(here), key=lambda r: r[1] - r[2])[:24]:
        if (z - a) * sec >= .3 and (o := octave_of(cut(a, z), sr, p, k)) is not None:
            votes[o] += 1
    octave, sure = (votes.most_common(1)[0][0], votes.most_common(1)[0][1] / sum(votes.values())) if votes else (None, 0.0)
    n = 8192
    w = np.hanning(n)
    power = np.sum([np.abs(np.fft.rfft(y[i:i + n] * w)) ** 2 for i in range(0, max(1, y.size - n), n // 2)], 0) if y.size > n else np.abs(np.fft.rfft(y, n)) ** 2
    q = np.fft.rfftfreq(n, 1 / sr)
    total = power.sum()
    share = lambda a, z: round(10 * math.log10(power[(q >= a) & (q < z)].sum() / total + 1e-12), 1)  # noqa: E731
    rms = lambda s: math.sqrt(float(np.mean(s ** 2)) + 1e-18)  # noqa: E731
    falls = []
    for m in whole:
        s = cut(m.start, m.end)
        if s.size / sr >= 1.5:
            falls.append(20 * math.log10(rms(s[-int(.3 * sr):]) / rms(s[int(.05 * sr):int(.35 * sr)])))
    fade = round(float(np.median(falls)), 1) if falls else None
    out = {"notes_heard": len(here), "octave_offset": octave, "octave_agreement": round(sure, 2), "stretches_measured": sum(votes.values()), "centroid_hz": round(float((power * q).sum() / total)),
           "energy_db": {"below_60": share(0, 60), "60_120": share(60, 120), "120_250": share(120, 250), "above_250": share(250, sr)}, "long_notes_fade_db": fade}
    bad = []
    if octave:
        bad.append(f"the instrument sounds {abs(octave)} octave{'s' if abs(octave) > 1 else ''} {'below' if octave < 0 else 'above'} the written notes: look at its main octave, oscillator octaves and sub oscillator (8' is the written pitch)")
    if out["energy_db"]["above_250"] < RUMBLE:
        bad.append("almost no energy above 250 Hz, it will sound boomy: open the filter, take a waveform with all partials (sawtooth), or write the part higher")
    if fade is not None and fade < FADE:
        bad.append(f"long notes lose {-fade:g} dB: raise the sustain of amplifier and filter")
    return {**out, "problems": bad}
