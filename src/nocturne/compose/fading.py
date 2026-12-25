"""An ending in which a sequence speeds up while it dies away. The tempo stays: only the steps get shorter, from quarters to thirty-seconds, with triplets between them, so pads and drones keep their bars.

Every added note also adds level, so softer velocities alone do not make a fade: a volume curve belongs to it (points)."""
from __future__ import annotations

from typing import Sequence

from ..theory.core import Note, parse_chord

SPEEDS = (4, 6, 8, 12, 16, 24, 32)  # steps in a bar of 4/4: 1/4, 1/4T, 1/8, 1/8T, 1/16, 1/16T, 1/32
LABEL = {4: "1/4", 6: "1/4T", 8: "1/8", 12: "1/8T", 16: "1/16", 24: "1/16T", 32: "1/32"}
SHAPE = ((0, 0.0), (.55, -.05), (.8, -.2), (.93, -.5), (1, -1.0))  # part of the ending, share of the whole fade in dB
ACCENT = 8


def speeds(bars: int, slowest: int = 4, fastest: int = 32) -> list[int]:
    """Steps per bar for every bar, never slower than the bar before."""
    use = [s for s in SPEEDS if slowest <= s <= fastest]
    if slowest not in SPEEDS or fastest not in SPEEDS or len(use) < 2:
        raise ValueError(f"slowest and fastest are steps per bar out of {SPEEDS}, slowest below fastest")
    if bars < 2:
        raise ValueError("an ending that speeds up needs two bars or more")
    if bars >= len(use):
        return [use[i * len(use) // bars] for i in range(bars)]
    return [use[round(i * (len(use) - 1) / (bars - 1))] for i in range(bars)]


def _tones(chord: str, low: int) -> list[int]:
    """Five tones of the chord upwards; the first is its root (or its bass) at or above `low`."""
    c = parse_chord(chord)
    root = c.root if getattr(c, "bass", None) is None else c.bass
    first = low + (root - low) % 12
    pcs = {p % 12 for p in c.pcs}
    return [first, *[p for p in range(first + 1, first + 30) if p % 12 in pcs]][:5]


def _figure(t: list[int], steps: int, last: bool) -> list[int]:
    if last:  # the last bar loses its upper tones: only the lower ones are left
        half = [t[0], t[1], t[2], t[1]] if steps % 4 == 0 else [t[0], t[1], t[2]]
        return [half[i % len(half)] if i < steps // 2 else t[i % 2] for i in range(steps)]
    cell = {4: [0, 1, 0, 2], 8: [0, 1, 2, 3, 4, 3, 2, 1], 16: [0, 1, 2, 3], 32: [0, 1, 2, 1]}.get(steps, [0, 1, 2, 3, 2, 1])
    return [t[cell[i % len(cell)]] for i in range(steps)]


def ending(chords: Sequence[dict], low: int = 48, slowest: int = 4, fastest: int = 32, loud: int = 72, soft: int = 44, fade_db: float = 42) -> dict:
    """chords = [{bar, bars, chord}] without holes, 4/4. Returns notes (beats, 0 = bar 1), one segment per chord and speed, and the points of the volume curve in dB below the present fader."""
    cs = sorted(chords, key=lambda c: c["bar"])
    if not cs:
        raise ValueError("no chords: the sequence is made of their tones")
    if not 1 <= soft <= loud <= 119 or not 0 < fade_db <= 90 or not 12 <= low <= 90:
        raise ValueError("1 <= soft <= loud <= 119, fade_db 0..90, low 12..90")
    for a, b in zip(cs, cs[1:]):
        if a["bar"] + a["bars"] != b["bar"]:
            raise ValueError(f"the chords leave a hole or overlap at bar {b['bar']}")
    if any(c["bars"] != int(c["bars"]) or c["bars"] < 1 or c["bar"] < 1 or c["bar"] != int(c["bar"]) for c in cs):
        raise ValueError("whole bars only")
    first = int(cs[0]["bar"])
    where = [c["chord"] for c in cs for _ in range(int(c["bars"]))]
    n = len(where)
    notes: list[Note] = []
    segments: list[dict] = []
    for i, (chord, steps) in enumerate(zip(where, speeds(n, slowest, fastest))):
        vel = loud + (soft - loud) * i / (n - 1)
        cell = 3 if steps in (6, 12, 24) else 4
        gate = .7 if steps < 12 else .6
        for k, p in enumerate(_figure(_tones(chord, low), steps, i == n - 1)):
            notes.append(Note(p, (first - 1 + i) * 4 + k * 4 / steps, 4 / steps * gate, round(vel) + (ACCENT if k % cell == 0 else 0)))
        if segments and segments[-1]["chord"] == chord and segments[-1]["steps_per_bar"] == steps:
            segments[-1]["bars"] += 1
        else:
            segments.append({"bar": first + i, "bars": 1, "chord": chord, "resolution": LABEL[steps], "steps_per_bar": steps})
    return {"notes": notes, "segments": segments, "volume_points": [{"bar": round(first + x * n, 2), "db_below_now": round(-y * fade_db, 1)} for x, y in SHAPE]}
