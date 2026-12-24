"""Melody Engine: motif-based generation and development.

Generation is not random note picking: a motif (interval + rhythm cell) is created from the style's
interval and rhythm vocabulary, then developed across a phrase plan (statement, sequence, variation,
answer, cadence) with a contour that places one climax per phrase group, gravitates to chord tones
on strong beats, resolves leaps by step in the opposite direction and ends phrases on stable degrees.
Every generator is deterministic for a given seed.
"""
from __future__ import annotations

import random
from typing import Sequence

from ..theory.analysis import metric_weight
from ..theory.core import Note, Scale, TimedChord, notes_from
from .styles import StyleProfile, get_style


def _weighted(rng: random.Random, d: dict):
    items = [(k, v) for k, v in d.items() if v > 0]
    tot = sum(v for _, v in items)
    x = rng.random() * tot
    for k, v in items:
        x -= v
        if x <= 0:
            return k
    return items[-1][0]


def _rhythm_cell(rng: random.Random, st: StyleProfile, beats: float, meter: int) -> list[float]:
    """Durations filling `beats`; long values favoured at the end (phrase breath)."""
    vals = {k: v for k, v in st.note_values.items() if k <= beats}
    out, t = [], 0.0
    while t < beats - 1e-6:
        remaining = beats - t
        choices = {k: v for k, v in vals.items() if k <= remaining + 1e-6} or {remaining: 1}
        d = _weighted(rng, choices)
        out.append(float(d))
        t += d
    # breath: make the final value longest when possible
    if len(out) > 1 and out[-1] < max(out):
        i = out.index(max(out))
        out[i], out[-1] = out[-1], out[i]
    return out


def _chord_at(chords: Sequence[TimedChord] | None, t: float):
    if not chords:
        return None
    for c in chords:
        if c.start <= t < c.end:
            return c
    return chords[-1]


def generate_motif(scale: Scale, st: StyleProfile, rng: random.Random, beats: float, meter: int, start_pitch: int) -> list[Note]:
    rhythm = _rhythm_cell(rng, st, beats, meter)
    pitches = [start_pitch]
    for _ in rhythm[1:]:
        iv = _weighted(rng, st.melodic_intervals)
        steps = 1 if iv <= 2 else 2 if iv <= 4 else 3 if iv <= 5 else 4 if iv <= 7 else 7
        if rng.random() < st.step_ratio:
            steps = 1
        direction = rng.choice((-1, 1))
        pitches.append(scale.step(pitches[-1], direction * steps))
    t = 0.0
    out = []
    for p, d in zip(pitches, rhythm):
        out.append(Note(p, t, d, 80))
        t += d
    return out


# ------------------------------------------------------------------------------ transforms
def transpose_diatonic(notes: Sequence[Note], scale: Scale, steps: int) -> list[Note]:
    return [Note(scale.step(n.pitch, steps), n.start, n.duration, n.velocity, n.channel) for n in notes_from(notes)]


def invert(notes: Sequence[Note], scale: Scale, axis: int | None = None) -> list[Note]:
    ns = notes_from(notes)
    if not ns:
        return []
    axis = ns[0].pitch if axis is None else axis
    out = []
    lst = scale.pitches(0, 127)
    ax = scale.snap(axis)
    for n in ns:
        p = scale.snap(n.pitch)
        k = lst.index(p) - lst.index(ax)
        out.append(Note(lst[max(0, min(len(lst) - 1, lst.index(ax) - k))], n.start, n.duration, n.velocity, n.channel))
    return out


def retrograde(notes: Sequence[Note]) -> list[Note]:
    ns = notes_from(notes)
    if not ns:
        return []
    end = max(n.end for n in ns)
    s0 = ns[0].start
    return sorted((Note(n.pitch, s0 + end - n.end, n.duration, n.velocity, n.channel) for n in ns), key=lambda n: n.start)


def augment(notes: Sequence[Note], factor: float = 2.0) -> list[Note]:
    ns = notes_from(notes)
    s0 = ns[0].start if ns else 0
    return [Note(n.pitch, s0 + (n.start - s0) * factor, n.duration * factor, n.velocity, n.channel) for n in ns]


def interval_scale(notes: Sequence[Note], scale: Scale, factor: float) -> list[Note]:
    """Expand/contract intervals (in scale steps) around the first note."""
    ns = notes_from(notes)
    if not ns:
        return []
    lst = scale.pitches(0, 127)
    base = lst.index(scale.snap(ns[0].pitch))
    out = []
    for n in ns:
        k = lst.index(scale.snap(n.pitch)) - base
        out.append(Note(lst[max(0, min(len(lst) - 1, base + round(k * factor)))], n.start, n.duration, n.velocity, n.channel))
    return out


def rhythmic_transform(notes: Sequence[Note], pattern: str = "dotted", seed: int = 0) -> list[Note]:
    ns = notes_from(notes)
    rng = random.Random(seed)
    out = []
    if pattern == "dotted":
        for i, n in enumerate(ns):
            if i + 1 < len(ns) and abs(n.duration - ns[i + 1].duration) < 1e-6 and i % 2 == 0:
                d = n.duration
                out.append(Note(n.pitch, n.start, d * 1.5, n.velocity, n.channel))
                nx = ns[i + 1]
                ns[i + 1] = Note(nx.pitch, n.start + d * 1.5, d * .5, nx.velocity, nx.channel)
            else:
                out.append(n)
    elif pattern == "syncopate":
        for n in ns:
            shift = n.duration / 2 if rng.random() < .3 and n.duration >= .5 else 0
            out.append(Note(n.pitch, n.start + shift, n.duration - shift, n.velocity, n.channel))
    elif pattern == "even":
        if ns:
            span = ns[-1].end - ns[0].start
            d = span / len(ns)
            out = [Note(n.pitch, ns[0].start + i * d, d, n.velocity, n.channel) for i, n in enumerate(ns)]
    else:
        raise ValueError(pattern)
    return out


def sequence_motif(notes: Sequence[Note], scale: Scale, steps: int, repeats: int = 2, gap: float = 0.0) -> list[Note]:
    ns = notes_from(notes)
    if not ns:
        return []
    span = ns[-1].end - ns[0].start + gap
    out = list(ns)
    for r in range(1, repeats + 1):
        moved = transpose_diatonic(ns, scale, steps * r)
        out += [Note(n.pitch, n.start + span * r, n.duration, n.velocity, n.channel) for n in moved]
    return out


def extend_phrase(notes: Sequence[Note], scale: Scale, beats: float, seed: int = 0) -> list[Note]:
    """Extend by repeating and varying the last cell, then cadencing."""
    ns = notes_from(notes)
    if not ns:
        return []
    rng = random.Random(seed)
    tail = ns[-min(3, len(ns)):]
    t0 = ns[-1].end
    out = list(ns)
    k = 0
    while out[-1].end < t0 + beats - 1e-6:
        steps = rng.choice((-1, 1, -2))
        shift = out[-1].end - tail[0].start
        out += [Note(scale.step(n.pitch, steps * (k + 1)), n.start + shift, n.duration, n.velocity) for n in tail]
        k += 1
    return [n for n in out if n.start < t0 + beats - 1e-6]


def truncate_phrase(notes: Sequence[Note], beats: float) -> list[Note]:
    ns = notes_from(notes)
    if not ns:
        return []
    end = ns[0].start + beats
    out = [Note(n.pitch, n.start, min(n.duration, end - n.start), n.velocity, n.channel) for n in ns if n.start < end]
    return out


def alternative_endings(notes: Sequence[Note], scale: Scale, count: int = 3) -> list[dict]:
    ns = notes_from(notes)
    if not ns:
        return []
    last = ns[-1]
    targets = []
    tonic = scale.degree_pitch(0, last.pitch)
    fifth = scale.degree_pitch(4 if scale.size >= 7 else scale.size // 2, last.pitch)
    third = scale.degree_pitch(2, last.pitch)
    for name, p in (("tonic (closed)", tonic), ("fifth (open, half-cadence)", fifth), ("third (suspended colour)", third),
                    ("characteristic upper neighbour", scale.step(tonic, 1)), ("lower leading approach", scale.step(tonic, -1))):
        targets.append((name, p))
    out = []
    for name, p in targets[:count]:
        body = ns[:-1]
        pen = body[-1].pitch if body else p
        # approach by step when the leap is large
        approach = []
        if abs(p - pen) > 4 and body:
            mid = scale.step(p, 1 if pen > p else -1)
            approach = [Note(mid, last.start, last.duration / 2, last.velocity)]
            end_note = Note(p, last.start + last.duration / 2, last.duration / 2, last.velocity)
        else:
            end_note = Note(p, last.start, last.duration, last.velocity)
        out.append({"ending": name, "notes": [n.as_dict() for n in body + approach + [end_note]]})
    return out


def question_answer(motif: Sequence[Note], scale: Scale, bars: int = 2, meter: int = 4) -> list[Note]:
    """Antecedent ends open (on degree 5/2), consequent repeats the head and closes on the centre."""
    m = notes_from(motif)
    span = bars * meter
    head = truncate_phrase(m, span * .6)
    q = list(head)
    open_p = scale.degree_pitch(4 if scale.size >= 7 else 1, q[-1].pitch)
    q.append(Note(open_p, q[-1].end, span - (q[-1].end - q[0].start), 76))
    a = [Note(n.pitch, n.start + span, n.duration, n.velocity) for n in head]
    close = scale.degree_pitch(0, a[-1].pitch)
    a.append(Note(close, a[-1].end, 2 * span - (a[-1].end - q[0].start), 72))
    return q + a


def develop(notes: Sequence, scale: Scale, operation: str, **kw) -> list[Note]:
    ns = notes_from(notes)
    ops = {
        "inversion": lambda: invert(ns, scale, kw.get("axis")),
        "retrograde": lambda: retrograde(ns),
        "retrograde_inversion": lambda: retrograde(invert(ns, scale, kw.get("axis"))),
        "augmentation": lambda: augment(ns, kw.get("factor", 2.0)),
        "diminution": lambda: augment(ns, kw.get("factor", .5)),
        "transpose": lambda: transpose_diatonic(ns, scale, kw.get("steps", 1)),
        "sequence": lambda: sequence_motif(ns, scale, kw.get("steps", -1), kw.get("repeats", 2)),
        "interval_expand": lambda: interval_scale(ns, scale, kw.get("factor", 1.5)),
        "interval_contract": lambda: interval_scale(ns, scale, kw.get("factor", .5)),
        "rhythm_dotted": lambda: rhythmic_transform(ns, "dotted"),
        "rhythm_syncopate": lambda: rhythmic_transform(ns, "syncopate", kw.get("seed", 0)),
        "rhythm_even": lambda: rhythmic_transform(ns, "even"),
        "extend": lambda: extend_phrase(ns, scale, kw.get("beats", 4.0), kw.get("seed", 0)),
        "truncate": lambda: truncate_phrase(ns, kw.get("beats", 4.0)),
        "question_answer": lambda: question_answer(ns, scale, kw.get("bars", 2), kw.get("meter", 4)),
    }
    if operation not in ops:
        raise KeyError(f"unknown development '{operation}'. Known: {sorted(ops)}")
    return ops[operation]()


DEVELOPMENTS = ["inversion", "retrograde", "retrograde_inversion", "augmentation", "diminution", "transpose", "sequence",
                "interval_expand", "interval_contract", "rhythm_dotted", "rhythm_syncopate", "rhythm_even", "extend", "truncate",
                "question_answer"]


# ------------------------------------------------------------------------------ generation
def generate_melody(scale: Scale, *, bars: int = 8, meter: int = 4, style: str | StyleProfile = "dark_ambient", seed: int = 0,
                    register: tuple[int, int] | None = None, chords: Sequence[TimedChord] | None = None,
                    motif: Sequence | None = None, timbre: dict | None = None, density: float | None = None) -> dict:
    """Phrase-planned melody. `timbre` (TimbreProfile dict) constrains minimum note length / density."""
    st = get_style(style) if isinstance(style, str) else style
    rng = random.Random(seed)
    lo, hi = register or st.register["lead"]
    if timbre:
        att = float(timbre.get("attack_s", 0) or 0)
        tempo = float(timbre.get("tempo_bpm", 80) or 80)
        min_beats = att * tempo / 60 * 1.5
        if min_beats > .25:
            st = _copy_with(st, note_values={k: v for k, v in st.note_values.items() if k >= min_beats} or {max(st.note_values): 1})
        if timbre.get("spectral_density", 0) > .6:
            density = (density or st.rhythmic_density) * .7
    centre = scale.degree_pitch(0, (lo + hi) // 2 - 3)
    cell_beats = meter if st.rhythmic_density >= .6 else meter * 2
    if motif:
        m = notes_from(motif)
        s0 = m[0].start
        m = [Note(n.pitch, n.start - s0, n.duration, n.velocity) for n in m]
    else:
        m = generate_motif(scale, st, rng, cell_beats, meter, centre)
    # phrase plan in cells: statement, sequence, variation, cadence; climax ~ 60-70% through
    total = bars * meter
    plan_ops = ["statement", "sequence_up", "variation", "answer", "statement", "climax", "variation", "cadence"]
    out: list[Note] = []
    t = 0.0
    k = 0
    span = max(n.end for n in m)
    n_cells = max(1, round(total / span))
    climax_cell = max(1, round(n_cells * .65)) - 1
    while t < total - 1e-6:
        op = plan_ops[k % len(plan_ops)]
        if k == climax_cell:
            op = "climax"
        if k == n_cells - 1:
            op = "cadence"
        if op == "statement":
            cell = m
        elif op == "sequence_up":
            cell = transpose_diatonic(m, scale, 1 + (k // 4))
        elif op == "variation":
            cell = rng.choice([invert(m, scale), rhythmic_transform(m, "dotted"), interval_scale(m, scale, 1.4), transpose_diatonic(m, scale, -1)])
        elif op == "answer":
            cell = transpose_diatonic(retrograde(m), scale, -1)
        elif op == "climax":
            peak = scale.snap(hi - 3, -1)
            shift = 0
            mx = max(n.pitch for n in m)
            while scale.step(mx, shift + 1) <= peak:
                shift += 1
            cell = transpose_diatonic(m, scale, shift)
        else:  # cadence: head of motif then long tonic
            head = truncate_phrase(m, span / 2)
            end_p = scale.degree_pitch(0, head[-1].pitch if head else centre)
            cell = head + [Note(end_p, span / 2, span / 2, 70)]
        for n in cell:
            if t + n.start >= total - 1e-6:
                continue
            out.append(Note(n.pitch, t + n.start, min(n.duration, total - t - n.start), n.velocity))
        t += span
        k += 1
    out = _polish(out, scale, st, meter, chords, lo, hi)
    if density is not None and density < st.rhythmic_density:
        keep_ratio = density / st.rhythmic_density
        thinned = []
        for n in out:
            if metric_weight(n.start, meter) >= .6 or rng.random() < keep_ratio:
                if thinned and thinned[-1].end < n.start - 1e-6:
                    pass
                thinned.append(n)
        # extend durations to fill gaps (legato)
        for a, b in zip(thinned, thinned[1:]):
            a.duration = max(a.duration, b.start - a.start)
        out = thinned
    return {"notes": [n.as_dict() for n in out], "motif": [n.as_dict() for n in m], "seed": seed, "scale": scale.name(),
            "style": st.name, "register": [lo, hi], "bars": bars}


def _copy_with(st: StyleProfile, **kw) -> StyleProfile:
    from copy import deepcopy
    s = deepcopy(st)
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def _polish(notes: list[Note], scale: Scale, st: StyleProfile, meter: int, chords, lo: int, hi: int) -> list[Note]:
    out = []
    for i, n in enumerate(notes):
        p = n.pitch
        # register containment by octave
        while p > hi:
            p -= 12
        while p < lo:
            p += 12
        # strong beats gravitate to chord tones
        tc = _chord_at(chords, n.start)
        if tc and metric_weight(n.start, meter) >= .8 and p % 12 not in tc.chord.pcs:
            cands = [q for q in range(p - 3, p + 4) if q % 12 in tc.chord.pcs and scale.contains(q)]
            if cands:
                p = min(cands, key=lambda q: abs(q - p))
        # leap recovery: after a leap > 5, move by step in the opposite direction
        if len(out) >= 2:
            lp = out[-1].pitch - out[-2].pitch
            if abs(lp) > 5 and (p - out[-1].pitch) * lp > 0:
                p = scale.step(out[-1].pitch, -1 if lp > 0 else 1)
        # dynamics follow contour
        vel = int(max(40, min(118, 62 + (p - lo) / max(1, hi - lo) * 30 + metric_weight(n.start, meter) * 10)))
        out.append(Note(p, n.start, n.duration, vel))
    return out
