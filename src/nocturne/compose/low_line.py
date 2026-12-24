"""A bass under voices that are already there: its tones do not rub against them, its rhythm leaves room for a pulsing sequence.

One low tone per chord, held as an anchor: the root, unless it makes a second, seventh or tritone with what sounds above it (a D drone under an Eb chord: then the fifth).
Thirds with other low notes are avoided too: below about C1 they only growl. At the end of a chord the line walks through a chord tone to the next one."""
from __future__ import annotations

import re
from typing import Sequence

from ..theory.core import Note

RUB = {1, 2, 6}  # interval classes: seconds and sevenths, tritone
SHORT = .12  # beats: a shorter overlap does not count
DEEP = 43  # below this note two voices a third apart are mud
# one bar of 4/4 in eighths: (start, length, what). low = the anchor, oct = an octave above, walk = a chord tone towards the next anchor
GROOVES: dict[str, dict] = {
    "hold": {"bar": [(0, 8, "low")], "end": [(0, 6, "low"), (6, 2, "walk")], "velocity": 74},
    "half": {"bar": [(0, 6, "low"), (6, 2, "low")], "end": [(0, 6, "low"), (6, 2, "walk")], "velocity": 80},
    "pulse": {"bar": [(0, 3, "low"), (3, 1, "low"), (4, 3, "low"), (7, 1, "low")], "end": [(0, 3, "low"), (3, 1, "low"), (4, 2, "low"), (6, 1, "low"), (7, 1, "walk")], "velocity": 90},
    "drive": {"bar": [(0, 3, "low"), (3, 1, "low"), (4, 2, "low"), (6, 1, "oct"), (7, 1, "low")], "end": [(0, 3, "low"), (3, 1, "low"), (4, 1, "low"), (5, 1, "low"), (6, 1, "oct"), (7, 1, "walk")], "velocity": 98},
}
RANGE = re.compile(r"\d+-\d+")
BREATH = {"pulse": .08, "drive": .08}  # beats let go before the next note, so that repeated notes are struck and not smeared


def _ic(a: int, b: int) -> int:
    x = abs(a - b) % 12
    return min(x, 12 - x)


def rubs(p: int, start: float, end: float, voices: dict[str, Sequence[Note]]) -> dict[str, float]:
    """Voice -> beats for which it makes a second, seventh or tritone with this note."""
    out: dict[str, float] = {}
    for k, v in voices.items():
        t = sum(o for n in v if _ic(p, n.pitch) in RUB and (o := min(end, n.end) - max(start, n.start)) > SHORT)
        if t:
            out[k] = round(t, 3)
    return out


def crowd(notes: Sequence[Note], voices: dict[str, Sequence[Note]], below: int = 48) -> dict[str, int]:
    """Voice -> number of low notes that lie on its pitch or a second beside it for half of their length: consonant or not, down there they are one sound (seen live: a sequence on the drone's D1)."""
    out = {k: sum(1 for n in notes if n.pitch < below and sum(max(0.0, min(n.end, m.end) - max(n.start, m.start)) for m in v if abs(m.pitch - n.pitch) <= 2) > n.duration / 2) for k, v in voices.items()}
    return {k: c for k, c in out.items() if c}


def _mud(p: int, start: float, end: float, voices: dict[str, Sequence[Note]]) -> float:
    t = sum(max(0.0, min(end, n.end) - max(start, n.start)) for v in voices.values() for n in v if n.pitch < DEEP and abs(n.pitch - p) in (3, 4))
    return min(1.0, t / (end - start))


def anchor(tones: Sequence[int], root: int, start: float, end: float, voices: dict[str, Sequence[Note]], low: int, high: int, last: int | None = None) -> int:
    """The low tone of a chord."""
    pcs = {t % 12 for t in tones}
    order = {root % 12: 0.0, (root + 7) % 12: .8}
    cand = [p for p in range(low, high + 1) if p % 12 in pcs]
    if not cand:
        raise ValueError(f"no chord tone between {low} and {high}")

    def cost(p: int) -> float:
        rub = sum(rubs(p, start, end, voices).values()) / (end - start)
        stay = .4 if p == last and p % 12 != root % 12 else 0  # a new chord should be heard in the bass
        return 10 * rub + order.get(p % 12, 1.6) + 1.2 * _mud(p, start, end, voices) + .05 * abs(p - (low + (high - low) / 3)) + (.03 * abs(p - last) if last is not None else 0) + stay
    return min(cand, key=lambda p: (round(cost(p), 6), p))


def _walk(tones: Sequence[int], here: int, to: int | None, start: float, end: float, voices: dict[str, Sequence[Note]], low: int, high: int) -> int:
    """A chord tone beside the next anchor, coming from this side of it. Under the same anchor the fifth or another tone turns round."""
    pcs = {t % 12 for t in tones}
    goal = here + 7 if to is None or to == here else to
    cand = [p for p in range(low, high + 1) if p % 12 in pcs and p != here and (p != to or to == here) and not rubs(p, start, end, voices)]
    if not cand:
        return here
    return min(cand, key=lambda p: (abs(p - goal), not min(here, goal) <= p <= max(here, goal), p))


def bass(chords: Sequence[dict], voices: dict[str, Sequence[Note]], grooves: dict[str, str], low: int = 24, high: int = 38) -> tuple[list[Note], list[dict]]:
    """chords: {start, end, tones, root, chord, part} in beats of 4/4. grooves: part or bars like '13-16' -> hold | half | pulse | drive; bars win over parts, what is not named stays silent.
    Gives the notes and one line per chord on what was chosen and why."""
    ranges = {k: tuple(int(x) for x in k.split("-")) for k in grooves if RANGE.fullmatch(k)}
    where = lambda c: next((k for k, (a, z) in ranges.items() if a <= c["start"] / 4 + 1 <= z), c["part"])  # noqa: E731
    unknown = sorted(set(grooves.values()) - set(GROOVES))
    if unknown:
        raise ValueError(f"no such groove: {unknown}; there are {sorted(GROOVES)}")
    mine = [c for c in sorted(chords, key=lambda c: c["start"]) if where(c) in grooves]
    if missing := sorted(set(grooves) - {where(c) for c in mine} - {c["part"] for c in chords}):
        raise ValueError(f"no such part or bars without a chord that begins there: {missing}; there are {sorted({c['part'] for c in chords})}")
    last, lows = None, []
    for c in mine:
        last = anchor(c["tones"], c["root"], c["start"], c["end"], voices, low, high, last)
        lows.append(last)
    out: list[Note] = []
    report = []
    for i, c in enumerate(mine):
        g = GROOVES[grooves[where(c)]]
        dying = 4 if i == len(mine) - 1 else 0  # the last chord fades from bar to bar
        bars = (c["end"] - c["start"]) / 4
        if abs(bars - round(bars)) > 1e-6:
            raise ValueError(f"{c['chord']} at beat {c['start']:g} does not last whole bars of 4/4")
        to = lows[i + 1] if i + 1 < len(mine) and abs(mine[i + 1]["start"] - c["end"]) < 1e-6 else None
        rests = 0
        for b in range(round(bars)):
            t0 = c["start"] + 4 * b
            end = b == round(bars) - 1 and to is not None
            for k, size, what in g["end" if end else "bar"]:
                a, z = t0 + k / 2, t0 + (k + size) / 2
                p = lows[i]
                if what == "oct" and not rubs(p + 12, a, z, voices):
                    p += 12
                elif what == "walk":
                    p = _walk(c["tones"], p, to, a, z, voices, low, high)
                if rubs(p, a, z, voices):
                    free = [q for q in range(low, high + 1) if q % 12 in {t % 12 for t in c["tones"]} and not rubs(q, a, z, voices)]
                    if not free:
                        rests += 1
                        continue
                    p = min(free, key=lambda q: (abs(q - p), q))
                v = g["velocity"] + (8 if k == 0 else 3 if k == 4 else 0) + (4 if what == "walk" else 0) + (2 if b % 2 == 0 and k == 0 else 0) - dying * b
                out.append(Note(p, a, z - a - BREATH.get(grooves[where(c)], 0), max(1, min(120, v))))
        report.append({"bar": c["start"] / 4 + 1, "chord": c["chord"], "part": c["part"], "anchor": lows[i], "groove": grooves[where(c)],
                       "why": "root" if lows[i] % 12 == c["root"] % 12 else f"the root would rub or growl against {', '.join(rubs(low + (c['root'] - low) % 12, c['start'], c['end'], voices)) or 'other low notes'}",
                       **({"rests_forced": rests} if rests else {})})
    return out, report
