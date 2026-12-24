"""Counterpoint for SIE: species 1-4, imitation / canon with transformed answers, and long free lines that follow a map of
tonal centres and hear every voice that is already there (the Nocturne beam search does the searching)."""
from __future__ import annotations

from typing import Callable, Sequence

from ..compose import melody as mel_ops
from ..compose.counterpoint import check_counterpoint, generate_counterpoint
from ..compose.styles import StyleProfile, get_style
from ..theory.analysis import metric_weight
from ..theory.core import ROUGHNESS, Note, Scale, TimedChord, notes_from, sounding_at

IMPERFECT, PERFECT = {3, 4, 8, 9}, {0, 7}
KINDS = ["species1", "species2", "species3", "species4", "free", "imitation", "canon", "inversion", "augmentation", "diminution", "pedal", "rhythmic_independent",
         "slow_choir", "complementary", "countermelody", "hidden", "bass"]


def species(cantus: Sequence, scale: Scale, kind: int = 1, *, position: str = "above", register: tuple[int, int] | None = None) -> dict:
    """Strict species against a cantus firmus of long notes. Dynamic programming over all allowed pitches, so a solution is
    found whenever the rules leave one; otherwise the rule that cannot be kept is reported in `violations`."""
    cf = notes_from(cantus)
    if not cf:
        raise ValueError("the cantus firmus is empty")
    if kind not in (1, 2, 3, 4):
        raise ValueError("species 1..4")
    lo, hi = register or ((max(n.pitch for n in cf) - 4, max(n.pitch for n in cf) + 14) if position == "above" else (min(n.pitch for n in cf) - 14, min(n.pitch for n in cf) + 4))
    pool = scale.pitches(lo, hi)
    sign = 1 if position == "above" else -1
    ok = lambda p, c: (sign * (p - c) >= 0) and abs(p - c) % 12 in (IMPERFECT | PERFECT)
    # main (on-beat) notes: consonant skeleton
    layers = []
    for i, c in enumerate(cf):
        opts = [p for p in pool if ok(p, c.pitch)]
        if i in (0, len(cf) - 1):
            opts = [p for p in opts if abs(p - c.pitch) % 12 in ({0, 7} if i == 0 and position == "above" and 7 in scale.intervals else {0})] or opts
        layers.append(opts or [min(pool, key=lambda p: abs(p - (c.pitch + sign * 4)))])

    def cost(p, q, i):  # p -> q arriving at cf[i]
        c0, c1 = cf[i - 1].pitch, cf[i].pitch
        d, dc = q - p, c1 - c0
        i0, i1 = abs(p - c0) % 12, abs(q - c1) % 12
        k = .15 * abs(d) + (3 if abs(d) > 9 else 1.0 if abs(d) > 5 else 0) + (.9 if d == 0 else 0)
        k += 6 if abs(d) in (6, 10, 11) else 0
        if i1 in PERFECT:
            k += .5
            if d * dc > 0:
                k += 8 if i0 == i1 else 3  # parallel / direct perfect
        k += -.5 if d * dc < 0 else .3 if d * dc > 0 else 0
        return k
    dp = [{p: (.05 * abs(p - (lo + hi) / 2), None) for p in layers[0]}]
    for i in range(1, len(cf)):
        dp.append({q: min(((dp[-1][p][0] + cost(p, q, i), p) for p in dp[-1]), key=lambda x: x[0]) for q in layers[i]})
    end = min(dp[-1], key=lambda p: dp[-1][p][0])
    line = [end]
    for i in range(len(cf) - 1, 0, -1):
        line.append(dp[i][line[-1]][1])
    line.reverse()
    notes: list[Note] = []
    for i, (p, c) in enumerate(zip(line, cf)):
        q = line[i + 1] if i + 1 < len(cf) else None
        if kind == 1 or q is None:
            if kind == 4 and notes and notes[-1].end > c.start + 1e-6:
                notes.append(Note(p, notes[-1].end, c.end - notes[-1].end))
            else:
                notes.append(Note(p, c.start, c.duration))
        elif kind == 2:
            h = c.duration / 2
            mid = [m for m in pool if m != p and (abs(m - p) <= 2 and abs(q - m) <= 2 and (m - p) * (q - m) > 0 or ok(m, c.pitch) and abs(m - p) <= 5 and abs(q - m) <= 5)]
            m = min(mid, key=lambda m: abs(m - p) + abs(q - m) + (0 if (m - p) * (q - m) > 0 else 1.5)) if mid else scale.step(p, 1)
            notes += [Note(p, c.start, h), Note(m, c.start + h, h)]
        elif kind == 3:
            h = c.duration / 4
            best = None
            for s1 in (-1, 1, 2, -2):
                for s2 in (-1, 1):
                    for s3 in (-1, 1):
                        a = scale.step(p, s1)
                        b = scale.step(a, s2)
                        e = scale.step(b, s3)
                        if len({p, a}) < 2 or not all(lo <= x <= hi for x in (a, b, e)):
                            continue
                        k = abs(q - e) * .5 + (0 if 0 < abs(q - e) <= 2 else 1.5) + (0 if ok(b, c.pitch) else 1.2)
                        k += sum(1.5 for x, y in ((a, s1),) if not ok(x, c.pitch) and abs(y) > 1) + (1 if b == p else 0) + (0 if ok(e, c.pitch) else .4)
                        if best is None or k < best[0]:
                            best = (k, (a, b, e))
            notes += [Note(p, c.start, h)] + [Note(x, c.start + h * (j + 1), h) for j, x in enumerate(best[1])]
        else:  # 4: syncopated ties; the new skeleton tone arrives half a bar late
            h = c.duration / 2
            if i == 0:
                notes.append(Note(p, c.start + h, h))
            else:
                prev = notes[-1]
                held_ok = ok(prev.pitch, c.pitch) or 0 < prev.pitch - p <= 2
                if held_ok:
                    prev.duration += h
                    notes.append(Note(p, c.start + h, h))
                else:
                    notes.append(Note(p, c.start, c.duration))
    notes = [n for n in notes if n.duration > 1e-6]
    return {"species": kind, "position": position, "register": [lo, hi], "notes": [n.as_dict() for n in notes], "violations": check_species(cf, notes, kind, position)}


def check_species(cantus: Sequence, line: Sequence, kind: int, position: str = "above") -> list[dict]:
    cf, ns, out = notes_from(cantus), notes_from(line), []
    sk = []
    for c in cf:
        here = [n for n in ns if n.start <= c.start + 1e-6 < n.end]
        for n in here[:1]:
            iv = abs(n.pitch - c.pitch) % 12
            tied = n.start < c.start - 1e-6
            if iv not in IMPERFECT | PERFECT:
                nxt = next((m for m in ns if m.start >= n.end - 1e-6), None)
                if not (kind == 4 and tied and nxt and 0 < n.pitch - nxt.pitch <= 2):
                    out.append({"at": c.start, "type": "dissonance_on_the_beat", "interval": iv})
            if (n.pitch - c.pitch) * (1 if position == "above" else -1) < 0:
                out.append({"at": c.start, "type": "voice_crossing"})
            sk.append((c, n))
    for (c0, n0), (c1, n1) in zip(sk, sk[1:]):
        i0, i1 = abs(n0.pitch - c0.pitch) % 12, abs(n1.pitch - c1.pitch) % 12
        if i0 == i1 and i1 in PERFECT and (n1.pitch - n0.pitch) * (c1.pitch - c0.pitch) > 0:
            out.append({"at": c1.start, "type": "parallel_perfect"})
    return out


def fit_to_harmony(notes: Sequence, chords: Sequence[TimedChord], scale_at: Callable[[float], Scale], others: Sequence[Note] = (), *, tolerance: float = .4,
                   register: tuple[int, int] = (36, 96), meter: int = 4, below: bool = False) -> list[Note]:
    """Keep contour and rhythm, move only what clashes: strong notes to the nearest consonant tone of the local mode."""
    out: list[Note] = []
    for n in notes_from(notes):
        sc = scale_at(n.start)
        p = n.pitch
        while p > register[1]:
            p -= 12
        while p < register[0]:
            p += 12
        tc = next((c for c in chords if c.start <= n.start + 1e-6 < c.end), None)
        strong = metric_weight(n.start, meter) >= .8 or n.duration >= 2
        around = [m.pitch for m in others if m.start < n.start + min(n.duration, 2) and m.end > n.start + 1e-6]
        chord_pcs = set(tc.chord.pcs) if tc else set()
        if below and around and p > min(around) and p - 12 >= register[0]:
            p -= 12  # stay under the voice this line answers

        def bad(q):
            r = max((ROUGHNESS[(q - o) % 12] for o in around), default=0.0)
            c = 0.0 if not tc or q % 12 in chord_pcs else min(.6, max(ROUGHNESS[(q - o) % 12] for o in chord_pcs) * .6)
            return max(r, c) * (1.0 if strong else .5) + (0 if sc.contains(q) else 1.0)
        if bad(p) > tolerance:
            cands = [q for q in range(p - 4, p + 5) if register[0] <= q <= register[1] and sc.contains(q)]
            if cands:
                last = out[-1].pitch if out else p
                p = min(cands, key=lambda q: (max(0.0, bad(q) - tolerance) * 6 + .3 * abs(q - n.pitch) + (.5 if q == last else 0) + .05 * abs(q - last), q))
        out.append(Note(p, n.start, n.duration, n.velocity, n.channel))
    return out


def free_line(against: Sequence[Note], chords: Sequence[TimedChord], spans: Sequence[tuple[float, float, Scale]], *, style: str | StyleProfile = "dark_ambient",
              role: str = "atmospheric_slow", position: str = "below", register: tuple[int, int] = (50, 70), seed: int = 0, meter: int = 4, timbre=None,
              melody_timbre=None, tempo_bpm: float = 60.0, beam: int = 16) -> list[Note]:
    """A long independent line. Written span by span so that the local mode is always the right one; the register, and so
    the identity of the voice, stays the same through modulations."""
    out: list[Note] = []
    against = notes_from(against)
    for k, (a, b, sc) in enumerate(spans):
        here = [Note(n.pitch, max(n.start, a) - a, min(n.end, b) - max(n.start, a), n.velocity) for n in against if n.start < b - 1e-6 and n.end > a + 1e-6]
        ch = [TimedChord(c.chord, max(c.start, a) - a, min(c.end, b) - max(c.start, a), c.voicing) for c in chords if c.start < b - 1e-6 and c.end > a + 1e-6]
        if not ch or not here:
            continue
        end = max(n.end for n in here)
        if end < b - a - 1e-6:  # the search ends with the melody: let it know the span is longer
            here.append(Note(here[-1].pitch, end, b - a - end, 40))
        res = generate_counterpoint(here, sc, chords=ch, meter=meter, style=style, role=role, position=position, register=register, variants=1, seed=seed + k, beam=beam,
                                    counter_timbre=timbre, melody_timbre=melody_timbre, tempo_bpm=tempo_bpm)
        line = [Note(n["pitch"], n["start"] + a, n["duration"], n["velocity"]) for n in res["variants"][0]["notes"]]
        if out and line and abs(line[0].pitch - out[-1].pitch) > 9:  # octave jump at a seam: stay in the voice
            for o in (-12, 12):
                if abs(line[0].pitch + o - out[-1].pitch) <= 6 and register[0] <= line[0].pitch + o <= register[1]:
                    line[0].pitch += o
        out += line
    return _join(out)


def _join(notes: list[Note]) -> list[Note]:
    """Tie repeated neighbours of slow lines."""
    out: list[Note] = []
    for n in notes:
        if out and out[-1].pitch == n.pitch and abs(out[-1].end - n.start) < 1e-6 and n.duration >= 2 and out[-1].duration < 16:
            out[-1].duration += n.duration
        else:
            out.append(Note(n.pitch, n.start, n.duration, n.velocity, n.channel))
    return out


def answer(subject: Sequence, scale: Scale, transform: str = "imitation", *, delay: float = 4.0, steps: int = -4) -> list[Note]:
    """Imitative answer of a motif: transposed, inverted, augmented or diminished, entering `delay` beats later."""
    ns = notes_from(subject)
    if transform in ("imitation", "canon"):
        out = mel_ops.transpose_diatonic(ns, scale, steps)
    elif transform == "inversion":
        out = mel_ops.transpose_diatonic(mel_ops.invert(ns, scale), scale, steps)
    elif transform == "augmentation":
        out = mel_ops.augment(mel_ops.transpose_diatonic(ns, scale, steps), 2.0)
    elif transform == "diminution":
        out = mel_ops.augment(mel_ops.transpose_diatonic(ns, scale, steps), .5)
    else:
        raise KeyError(f"unknown transformation '{transform}'")
    return [Note(n.pitch, n.start + delay, n.duration, max(30, n.velocity - 8)) for n in out]


def complementary(first: Sequence[Note], scale_at: Callable[[float], Scale], *, rate: float = .5, register=(60, 79), gate: float = .8, seed: int = 0) -> list[Note]:
    """A second sequence that speaks where the first one is silent: a longer cell, so both drift against each other."""
    import random
    rng = random.Random(seed)
    ns = notes_from(first)
    if not ns:
        return []
    accents = {round(n.start / rate) for n in ns if n.velocity >= 88}
    busy = {round(n.start / rate) for n in ns}
    total = max(n.end for n in ns)
    fill = [rng.choice((0, 4, 2, 6)) if rng.random() < .75 else None for _ in range(7)]  # speaks in the gaps of the first voice
    cell = [rng.choice((0, 2, 4, 4, 6, 1)) if rng.random() < .62 else None for _ in range(11)]
    if sum(x is not None for x in cell) < 4:
        cell = [0, None, 4, None, 2, None, None, 6, None, 4, None]
    out, i = [], 0
    while i * rate < total - 1e-6:
        d = cell[i % len(cell)]
        if i not in busy:
            d = d if d is not None else fill[i % len(fill)]
        elif i % 11:
            d = None  # above a sounding note only the head of the cell is heard
        if d is not None and i not in accents:
            sc = scale_at(i * rate)
            p = sc.degree_pitch(d % sc.size, sum(register) // 2)
            out.append(Note(p, i * rate, rate * gate, 84 if i % 11 == 0 else 62))
        i += 1
    return out


def independence(line: Sequence, others: Sequence, meter: int = 4) -> dict:
    """How much a line is its own voice: rhythm, direction, contour variety, collisions."""
    a, b = notes_from(line), notes_from(others)
    if not a or not b:
        return {"score": 0.0, "rhythmic_independence": 0.0, "contrary_or_oblique": 0.0, "distinct_pitches": 0, "clashes": 0}
    on = {round(n.start, 3) for n in b}
    rhythm = sum(round(n.start, 3) not in on for n in a) / len(a)
    contr = tot = clash = strong = 0
    for x, y in zip(a, a[1:]):
        o0, o1 = sounding_at(b, x.start), sounding_at(b, y.start)
        if o0 and o1:
            d, e = y.pitch - x.pitch, o1[-1].pitch - o0[-1].pitch
            tot += 1
            contr += d * e <= 0
    for x in a:
        if metric_weight(x.start, meter) >= .8:
            strong += 1
            clash += any(abs(o.pitch - x.pitch) % 12 in (1, 11) for o in sounding_at(b, x.start))
    distinct = len({n.pitch for n in a})
    s = .35 * min(1, rhythm / .5) + .3 * (contr / tot if tot else .5) + .2 * min(1, distinct / 6) + .15 * (1 - clash / max(1, strong))
    return {"score": round(s, 3), "rhythmic_independence": round(rhythm, 3), "contrary_or_oblique": round(contr / tot, 3) if tot else None, "distinct_pitches": distinct,
            "clashes": clash, "strong_notes": strong}


__all__ = ["KINDS", "species", "check_species", "fit_to_harmony", "free_line", "answer", "complementary", "independence", "check_counterpoint", "get_style"]
