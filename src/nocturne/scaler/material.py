"""Music that already exists (read back from Scaler, or given as notes): what it is, and new parts for it."""
from __future__ import annotations

import math
from typing import Sequence

from ..compose.parts import arpeggiate, generate_bass
from ..theory.core import Chord, Note, Scale, TimedChord, dissonance, harmonic_function, note_name, pc, prefers_flats, roman_numeral
from . import counterpoint as cpt
from . import midi_io, modal, timbre, voicing
from . import planning as pl
from .task import ModulationSpec, ScalerTask

CANDIDATES = ("natural_minor", "phrygian", "locrian", "dorian", "harmonic_minor", "phrygian_dominant", "major", "lydian", "melodic_minor", "hungarian_minor")


def centre_map(notes: Sequence[Note], bars: int, meter: int = 4, window: int = 8, hint: Scale | None = None) -> list[dict]:
    """Tonal centres along the piece: every window is measured against every candidate, a change of centre has to pay for itself."""
    if not notes:
        return []
    cands = [Scale(r, m) for m in CANDIDATES for r in range(12)]
    if hint and hint not in cands:
        cands.append(hint)
    wins = []
    b = 0
    while b < bars:
        e = min(bars, b + window)
        if bars - e < window / 2:
            e = bars
        wins.append((b, e))
        b = e
    rows = []
    for a, e in wins:
        here = [n for n in notes if n.start < e * meter and n.end > a * meter]
        row = {}
        for s in cands:
            if not here:
                row[s] = 0.0
                continue
            c = modal.centre_strength(here, s, a * meter, e * meter)
            row[s] = .55 * c["strength"] + .45 * c["in_mode"] + (.05 if hint and s == hint else 0) - .012 * CANDIDATES.index(s.mode) / len(CANDIDATES) if s.mode in CANDIDATES else c["strength"]
        rows.append(row)
    # modes of one collection differ only by what is treated as home: where the music begins and ends says most about it
    first, last = _edge(notes, True), _edge(notes, False)
    for s in cands:
        rows[0][s] += .22 * (s.root == first)
        rows[-1][s] += .22 * (s.root == last)
    best = {s: (rows[0][s], [s]) for s in cands}
    for row in rows[1:]:
        ranked = sorted(best.values(), key=lambda x: -x[0])[:12]
        best = {s: max([(best[s][0] + row[s], best[s][1] + [s])] + [(v + row[s] - (.5 if set(pth[-1].pcs) == set(s.pcs) else .15), pth + [s]) for v, pth in ranked if pth[-1] != s], key=lambda x: x[0]) for s in cands}
    path = max(best.values(), key=lambda x: x[0])[1]
    out: list[dict] = []
    for (a, e), s, row in zip(wins, path, rows):
        if out and out[-1]["_s"] == s:
            out[-1]["to_bar"] = e
        else:
            alt = sorted((x for x in row if x != s), key=lambda x: -row[x])[:2]
            out.append({"_s": s, "from_bar": a + 1, "to_bar": e, "centre": s.name(), "root": note_name(s.root, prefers_flats(s.root, s.mode), False), "mode": s.mode, "also_possible": [x.name() for x in alt if row[s] - row[x] < .06]})
    for o in out:
        c = modal.centre_strength(notes, o["_s"], (o["from_bar"] - 1) * meter, o["to_bar"] * meter)
        o["strength"], o["in_mode"] = c["strength"], c["in_mode"]
    return out


def _edge(notes: Sequence[Note], first: bool) -> int:
    t = min(n.start for n in notes) if first else max(n.end for n in notes)
    near = [n for n in notes if (n.start <= t + .05 if first else n.end >= t - .3)]
    return min(near, key=lambda n: n.pitch).pitch % 12


def analyze(chords: Sequence[TimedChord], tracks: dict[str, Sequence[Note]], meter: int = 4, hint: Scale | None = None, centres: list[dict] | None = None) -> dict:
    allv = [n for t in tracks.values() for n in t] or [Note(p, c.start, c.duration) for c in chords for p in c.voicing]
    if not allv:
        return {"empty": True}
    end = max(n.end for n in allv)
    bars = max(1, math.ceil(end / meter - .02))
    cm = [{**c, "_s": Scale(pc(c["root"]), c["mode"])} for c in centres] if centres else centre_map(allv, bars, meter, hint=hint)

    def scale_at(t):
        b = t / meter
        return next((c["_s"] for c in cm if c["from_bar"] - 1 <= b + 1e-6 < c["to_bar"]), cm[-1]["_s"])
    out: dict = {"bars": bars, "centres": [{k: v for k, v in c.items() if k != "_s"} for c in cm]}
    if chords:
        rows = []
        for c in chords:
            s = scale_at(c.start)
            rows.append({"bar": round(c.start / meter + 1, 2), "symbol": c.chord.symbol(prefers_flats(s.root, s.mode)), "roman": roman_numeral(c.chord, s), "function": harmonic_function(c.chord, s),
                         "beats": c.duration, "notes": [note_name(p, prefers_flats(s.root, s.mode)) for p in c.voicing], "roughness": round(dissonance(list(c.voicing)), 3)})
        out["chords"] = rows
        out["voice_leading"] = voicing.analyze([c.voicing for c in chords], "classical")
        out["tension"] = [r["roughness"] for r in rows]
        same = sum(a.voicing == b.voicing for a, b in zip(chords, chords[1:]))
        out["repeated_chords"] = same
    lines = {k: v for k, v in tracks.items() if v and k != "Main Track"}
    out["tracks"] = {k: {"notes": len(v), "range": [note_name(min(n.pitch for n in v)), note_name(max(n.pitch for n in v))], "polyphony": _poly(v)} for k, v in tracks.items() if v}
    names = list(lines)
    out["independence"] = [{"voices": [names[i], names[j]], **{k: v for k, v in cpt.independence(lines[names[j]], lines[names[i]], meter).items() if k in ("score", "rhythmic_independence", "contrary_or_oblique", "clashes")}}
                           for i in range(len(names)) for j in range(i + 1, len(names))][:10]
    return out


def _poly(ns: Sequence[Note]) -> int:
    ev = sorted([(n.start, 1) for n in ns] + [(n.end - .05, -1) for n in ns])
    k = m = 0
    for _, d in ev:
        k += d
        m = max(m, k)
    return m


def as_plan(task: ScalerTask, chords: Sequence[TimedChord], tracks: dict[str, Sequence[Note]], centres: list[dict] | None = None) -> pl.Plan:
    """Existing material in the planner's own form, so that every generator can write against it."""
    if not chords:
        raise ValueError("this needs chords; the Main Track of Scaler is empty")
    m = task.meter
    end = max(c.end for c in chords)
    bars = math.ceil(end / m - .02)
    if centres is None:
        allv = [n for t in tracks.values() for n in t] + [Note(p, c.start, c.duration) for c in chords for p in c.voicing]
        centres = centre_map(allv, bars, m, hint=Scale(pc(task.root), task.mode))
    t2 = task.model_copy(update={"bars": bars, "root": centres[0]["root"], "mode": centres[0]["mode"], "modulations": [], "melody": None, "chords": None})
    p = pl.Plan(t2, vl_mode=voicing.get_mode(task.voice_leading, task.main_style).name)
    p.chords = [TimedChord(c.chord, c.start, c.duration, c.voicing) for c in chords]
    if any(not c.voicing for c in p.chords):
        voicing.lead_voices(p.chords, task.voices, p.vl_mode)
    p.spans = [pl.Span((c["from_bar"] - 1) * m, c["to_bar"] * m, c.get("_s") or Scale(pc(c["root"]), c["mode"]), "stable", c["centre"]) for c in centres]
    p.spans[-1].end = max(p.spans[-1].end, end)
    p.centres = [{"kind": "stable", "centre": c["centre"], "root": pc(c["root"]), "mode": c["mode"], "bar": c["from_bar"], "bars": c["to_bar"] - c["from_bar"] + 1} for c in centres]
    p.tracks = {k: list(v) for k, v in tracks.items() if v}
    p.tracks["harmony"] = [Note(x, c.start, c.duration, 70) for c in p.chords for x in c.voicing]
    p.tracks.pop("Main Track", None)
    return p


def add_part(p: pl.Plan, role: str, against: Sequence[Note] = (), *, kind: str | None = None, register: tuple[int, int] | None = None, seed: int | None = None, position: str = "below") -> list[Note]:
    """One new voice over existing harmony; nothing else changes."""
    task, st, m = p.task, p.task.profile(), p.task.meter
    seed = task.seed if seed is None else seed
    p.timbres[role] = timbre.resolve(role, task.timbres.get(role), task.main_style)
    tp = p.timbres[role]
    if role == "melody":
        notes = pl._melody(p, st, tp)
    elif role.startswith("counterpoint"):
        if not against:
            raise ValueError("a counterpoint needs a voice to answer")
        spans = []
        for s in p.spans:
            a = s.start
            while s.end - a > 16 * m + 1e-6:
                spans.append((a, a + 16 * m, s.scale))
                a += 16 * m
            spans.append((a, s.end, s.scale))
        reg = register or ((50, 69) if role == "counterpoint1" else (43, 60))
        slow = task.dial("rhythmic_intensity") < .45
        if position == "above":
            line = cpt.free_line(list(against), p.chords, spans, style=st, role="rhythmic_independent", position="above", register=register or (64, 84), seed=seed, meter=m, timbre=timbre.hint(tp), tempo_bpm=task.bpm)
            notes = cpt.fit_to_harmony(line, p.chords, p.scale_at, list(against), tolerance=.35 + .4 * st.dissonance, register=register or (64, 84), meter=m)
        else:
            if kind and kind != "free" and not p.motif:
                p.motif = pl_motif(against, m)
                span = max(n.end for n in p.motif)
                p.motif_uses = [{"at": k * max(span, 2 * m), "operation": "statement"} for k in range(int(p.beats // max(span, 2 * m)))]
            notes = pl._best_line(p, list(against), spans, st, ["atmospheric_slow", "rhythmic_independent"] if slow else ["rhythmic_independent", "active"], reg, seed + 11, tp, kind or "free", task.dial("voice_independence"))
    elif role == "drone":
        notes = pl._drone(p, tp)
    elif role == "bass":
        if kind in (None, "modal"):
            notes = pl._bass(p, tp, st)
        else:
            notes = [n for s in p.spans for n in generate_bass([c for c in p.chords if s.start <= c.start < s.end], s.scale, kind=kind, meter=m, register=tuple(tp["register"]), seed=seed)]
    elif role == "sequence1":
        notes = pl._sequence(p, register or (46, 65), seed + 41)
    elif role == "sequence2":
        notes = cpt.complementary(list(against) or pl._sequence(p, (46, 65), seed + 41), p.scale_at, rate=.25, register=register or (62, 80), seed=seed + 43)
    elif role == "arpeggio":
        notes = arpeggiate(p.chords, rate=.5, direction=kind or "updown", velocity=66)
    elif role == "ostinato":
        cell = [(0, 0, 1), (1, 2, .5), (1.5, 1, .5), (2, 0, 1), (3, 4, 1)]
        notes = [Note(p.scale_at(b * m + o).degree_pitch(d, 60), b * m + o, ln * .9, 74 if o == 0 else 62) for b in range(task.bars) for o, d, ln in cell if o < m]
    elif role in ("choir_upper", "choir_lower", "pad_voices"):
        lines = voicing.animate(voicing.split_voices(p.chords), p.chords, p.scale_at, independence=task.dial("voice_independence"), dissonance=st.dissonance, meter=m, seed=seed)
        half = max(1, len(lines) // 2)
        pick = lines[:half] if role == "choir_lower" else lines[half:] if role == "choir_upper" else lines[1:]
        notes = [n for ln in pick for n in ln]
    else:
        raise ValueError(f"cannot generate the role '{role}'")
    out = pl._grid(notes, p.beats)
    p.tracks[role] = out
    return out


def pl_motif(notes: Sequence[Note], meter: int) -> list[Note]:
    first = sorted(notes, key=lambda n: n.start)
    t0 = first[0].start
    return [Note(n.pitch, n.start - t0, n.duration, n.velocity) for n in first if n.start - t0 < 2 * meter][:8]


def guess_scale(notes: Sequence[Note], meter: int = 4) -> Scale:
    end = max(n.end for n in notes)
    return centre_map(notes, max(1, math.ceil(end / meter)), meter, window=10 ** 6)[0]["_s"]


def replace_range(notes: Sequence[Note], new: Sequence[Note], a: float, b: float) -> list[Note]:
    """Bars outside [a, b) stay byte for byte; a note held into the range is cut at its edge only if new notes begin there."""
    out = []
    for n in notes:
        if n.start < a - 1e-6 or n.start >= b - 1e-6:
            out.append(n)
    out += [Note(n.pitch, n.start, min(n.duration, b - n.start), n.velocity) for n in new if a - 1e-6 <= n.start < b - 1e-6]
    return sorted(out, key=lambda n: (n.start, n.pitch))


def tidy(notes: Sequence[Note]) -> list[Note]:
    """Readback of a take: undo the tiny release gap so that a rewrite does not shorten notes again and again."""
    out = []
    for n in notes:
        s = round(n.start * 4) / 4
        e = round(n.end * 4) / 4
        ok = abs(s - n.start) <= .03 and abs(e - n.end) <= midi_io.TOL_DUR and e > s
        out.append(Note(n.pitch, s if ok else n.start, e - s if ok else n.duration, n.velocity))
    return out


def extend(task: ScalerTask, chords: Sequence[TimedChord], mod: dict) -> list[TimedChord]:
    """Existing chords followed by a transition that begins where they end."""
    from . import modulation
    t0 = max(c.end for c in chords)
    new = modulation.to_timed(mod)
    shift = t0 - new[0].start
    return [*chords, *[TimedChord(c.chord, c.start + shift, c.duration, c.voicing) for c in new]]


__all__ = ["analyze", "as_plan", "add_part", "centre_map", "guess_scale", "replace_range", "tidy", "extend", "ModulationSpec", "Chord", "midi_io"]
