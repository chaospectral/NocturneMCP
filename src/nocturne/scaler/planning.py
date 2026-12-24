"""From a ScalerTask to notes: map of tonal centres, harmony, modulations, independent voices. Pure and deterministic per seed."""
from __future__ import annotations

import math
import random
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Sequence

from ..compose import melody as mel_ops
from ..compose.harmony import harmonize
from ..compose.parts import arpeggiate
from ..compose.styles import StyleProfile
from ..theory.core import ROUGHNESS, Chord, Note, Scale, TimedChord, notes_from, parse_chord, pc, prefers_flats
from . import counterpoint as cpt
from . import modal, modulation, timbre, voicing
from .task import ROLE_NAMES, ScalerTask

GRID = .25
CHARACTERS = [
    ("atmospheric_smooth", "slow, suspended, minimal motion of the voices"),
    ("dark_expressive", "minor triads, bII and third relations, moving inner voices"),
    ("experimental", "quartal, extended and borrowed sonorities, unusual root motion"),
]


@dataclass(frozen=True)
class LocalScale(Scale):
    """A collection on its way from one mode to another; `mode` is only the name of the nearest known one."""
    iv: tuple[int, ...] = ()

    @property
    def intervals(self) -> tuple[int, ...]:
        return self.iv


def local_scale(root: int, pcs: Sequence[int], base: Scale) -> Scale:
    iv = tuple(sorted({(p - root) % 12 for p in pcs} | {0}))
    return base if iv == base.intervals and root == base.root else LocalScale(root, base.mode, iv)


@dataclass
class Span:
    start: float
    end: float
    scale: Scale
    kind: str = "stable"  # stable | transition
    label: str = ""


@dataclass
class Plan:
    task: ScalerTask
    centres: list[dict] = field(default_factory=list)
    chords: list[TimedChord] = field(default_factory=list)
    spans: list[Span] = field(default_factory=list)
    tracks: dict[str, list[Note]] = field(default_factory=dict)
    timbres: dict[str, dict] = field(default_factory=dict)
    motif: list[Note] = field(default_factory=list)
    motif_uses: list[dict] = field(default_factory=list)
    modulations: list[dict] = field(default_factory=list)
    variants: list[dict] = field(default_factory=list)
    vl_mode: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def beats(self) -> float:
        return self.task.bars * self.task.meter

    def scale_at(self, t: float) -> Scale:
        for s in self.spans:
            if s.start <= t + 1e-6 < s.end:
                return s.scale
        return self.spans[-1].scale

    def chord_at(self, t: float) -> TimedChord:
        return next((c for c in self.chords if c.start <= t + 1e-6 < c.end), self.chords[-1])


def _grid(ns: Sequence[Note], end: float) -> list[Note]:
    """1/16 grid, inside the piece, no two equal pitches overlapping: exactly what a Scaler User Track stores."""
    out: list[Note] = []
    last: dict[int, Note] = {}
    for n in sorted(ns, key=lambda n: (n.start, n.pitch)):
        s = round(n.start / GRID) * GRID
        e = min(end, max(s + GRID, round(n.end / GRID) * GRID))
        if s >= end - 1e-6 or not 0 <= n.pitch <= 127:
            continue
        prev = last.get(n.pitch)
        if prev and prev.end > s + 1e-6:
            if prev.start >= s - 1e-6:
                continue
            prev.duration = s - prev.start
        m = Note(int(n.pitch), s, e - s, int(max(1, min(127, n.velocity))), 0)
        last[n.pitch] = m
        out.append(m)
    return out


# ------------------------------------------------------------------------------------------------ tonal map
def tonal_map(task: ScalerTask) -> list[dict]:
    """Stable areas and transitions in bars (0-based)."""
    mods = task.modulations
    out, cur, bar = [], Scale(pc(task.root), task.mode), 0
    free = task.bars - sum(m.bars for m in mods)
    k = len(mods) + 1
    unit = 4 if free >= 4 * k else 1
    base = max(1, free // k // unit * unit)
    for i, m in enumerate(mods):
        start = (m.at_bar - 1) if m.at_bar else bar + base
        start = max(bar + 1, min(start, task.bars - m.bars - sum(x.bars + 1 for x in mods[i + 1:])))
        dst = Scale(pc(m.root), m.mode)
        if start > bar:
            out.append({"kind": "stable", "bar": bar, "bars": start - bar, "scale": cur})
        out.append({"kind": "transition", "bar": start, "bars": m.bars, "scale": cur, "to": dst, "variant": m.variant})
        bar, cur = start + m.bars, dst
    if bar < task.bars:
        out.append({"kind": "stable", "bar": bar, "bars": task.bars - bar, "scale": cur})
    return out


def _bars_per_chord(task: ScalerTask, st: StyleProfile, bars: int) -> int:
    if task.bars_per_chord:
        return max(1, round(task.bars_per_chord))
    lo, hi = st.harmonic_rhythm_bars
    avg = math.sqrt(lo * hi) * 2 ** (.5 - task.dial("harmonic_motion"))
    b = min((1, 2, 4), key=lambda x: abs(math.log2(x) - math.log2(max(.5, avg))))
    while b > 1 and bars / b < 3:
        b //= 2
    return b


def character_profile(st: StyleProfile, character: str, cap: float | None) -> tuple[StyleProfile, float]:
    """The same style, three readings. `cap` = dissonance the user fixed: no reading may exceed it."""
    p = deepcopy(st)
    cx = .5
    if character == "atmospheric_smooth":
        for q in ("sus2", "add9", "tertian"):
            p.chord_kinds[q] = p.chord_kinds.get(q, 0) + .35
        p.dissonance *= .8
        cx = .4
    elif character == "dark_expressive":
        p.chord_kinds["tertian"] = p.chord_kinds.get("tertian", 0) + .9
        p.chord_kinds["cluster"] = 0
        for mv in (1, 3, 8, 11):
            p.progression_moves[mv] = p.progression_moves.get(mv, 0) + .35
        cx = .6
    else:
        p.chord_kinds["quartal"] = p.chord_kinds.get("quartal", 0) + .7
        p.chord_kinds["seventh"] = p.chord_kinds.get("seventh", 0) + .5
        p.chord_kinds["tertian"] = p.chord_kinds.get("tertian", 0) * .7
        for mv in (6, 4, 1):
            p.progression_moves[mv] = p.progression_moves.get(mv, 0) + .4
        p.dissonance = min(1.0, p.dissonance + .15)
        cx = .9
    if cap is not None:
        p.dissonance = min(p.dissonance, cap)
        if cap > .5:  # asked for: richer and rougher sonorities, not only permission for them
            p.dissonance = cap * (.85 if character == "atmospheric_smooth" else 1)
            for q in ("cluster", "seventh"):
                p.chord_kinds[q] = p.chord_kinds.get(q, 0) + 4 * (cap - .5)
            for q in ("tertian", "sus2", "quartal", "power"):
                p.chord_kinds[q] = p.chord_kinds.get(q, 0) * (1.3 - cap)
    return p, cx


def _phrase(scale: Scale, bars: int, bpc: int, task: ScalerTask, st: StyleProfile, mel, seed: int, complexity: float, contrast: list[TimedChord] | None) -> list[TimedChord]:
    """One phrase from the Nocturne harmoniser. Static genres reward it for never leaving the tonic, so several proposals are
    made and the one with a real, but not restless, movement is taken."""
    m = task.meter
    n = max(1, math.ceil(bars / bpc))
    want = max(2, min(n, 7, round(2 + (1 - task.dial("monotony")) * 5 + .8 * task.dial("complexity"))))
    limit = st.dissonance + .1
    best = None
    langs = [st.harmonic_language] + (["modal"] if st.harmonic_language != "modal" else [])
    for li, lang in enumerate(langs):
        prof = deepcopy(st)
        prof.harmonic_language = lang
        if lang == "modal":  # power / sus chords do not exist on every degree (Locrian): triads must be available
            prof.chord_kinds["tertian"] = max(.8, prof.chord_kinds.get("tertian", 0))
            prof.progression_moves[0] = 0.0
        res = harmonize(mel, scale.root, scale.mode, meter=m, beats_per_chord=bpc * m, style=prof, variants=4 if not mel else 2, seed=seed, complexity=complexity,
                        borrow=complexity > .45 and st.dissonance > .2, length_beats=bars * m, beam=20)
        for v in res["variants"]:
            ch = [TimedChord(Chord(c["root"], c["quality"]), c["start"], c["duration"]) for c in v["chords"]]
            kinds = {(c.chord.root, c.chord.quality) for c in ch}
            same = sum(x.chord == y.chord for x, y in zip(ch, ch[1:])) / max(1, len(ch) - 1)
            s = -1.0 * abs(len(kinds) - want) - 3.0 * max(0.0, same - .15 * task.dial("monotony")) + 1.0 * (ch[0].chord.root == scale.root) - .15 * v["variant"]
            s += .5 * (v["melody_fit"] or 0) - .2 * li
            s -= 2.0 * sum(modal.dissonance([60 + (p - c.chord.root) % 12 for p in c.chord.pcs]) > limit for c in ch) / len(ch)
            if st.dissonance > .5:
                s += 40 * (st.dissonance - .5) * sum(modal.dissonance([60 + (p - c.chord.root) % 12 for p in c.chord.pcs]) for c in ch) / len(ch)
            s += .3 * len({(y.chord.root - x.chord.root) % 12 for x, y in zip(ch, ch[1:])})
            if contrast:
                s += 1.5 * sum(x.chord != y.chord for x, y in zip(ch, contrast)) / len(ch)
            if best is None or s > best[0]:
                best = (s, ch)
    return best[1]


def stable_harmony(scale: Scale, bars: int, task: ScalerTask, st: StyleProfile, *, seed: int, complexity: float, melody: Sequence[Note] = (), avoid_tonic_start: bool = False) -> list[TimedChord]:
    """Phrases of up to 16 bars: A, varied A, B ... How much returns literally is the `monotony` dial."""
    m = task.meter
    bpc = _bars_per_chord(task, st, bars)
    unit = min(16, max(bpc * 4, 8))
    out: list[TimedChord] = []
    phrase_a = None
    pos, k = 0, 0
    rng = random.Random(seed)
    while pos < bars:
        n = min(unit, bars - pos)
        if 0 < bars - pos - n < bpc * 2:
            n = bars - pos
        mel = [Note(x.pitch, x.start - pos * m, x.duration, x.velocity) for x in melody if pos * m <= x.start < (pos + n) * m]
        reuse = phrase_a is not None and not mel and n == phrase_a[0] and rng.random() < .25 + .6 * task.dial("monotony") and k % 3 != 2
        if reuse:
            ch = [TimedChord(c.chord, c.start, c.duration) for c in phrase_a[1]]
            if len(ch) >= 4 and task.dial("monotony") < .95:  # one chord changes: development inside repetition
                j = rng.randrange(1, len(ch) - 1)
                near = [c for c in modal.chords_in(scale.pcs, ("m", "", "dim")) if c not in (ch[j].chord, ch[j - 1].chord, ch[j + 1].chord)]
                if near:
                    ch[j].chord = max(near, key=lambda c: (len(set(c.pcs) & set(ch[j - 1].chord.pcs)) + len(set(c.pcs) & set(ch[j + 1].chord.pcs)), -c.root))
        else:
            ch = _phrase(scale, n, bpc, task, st, mel, seed + 7 * k, complexity, phrase_a[1] if phrase_a else None)
            tonic = modal.tonic_chord(scale)
            if ch[0].chord.root == scale.root and ch[0].chord.quality in ("dim7", "m7b5", "cluster", "quartal"):
                ch[0].chord = tonic
            if pos == 0 and not mel and (ch[0].chord.root != scale.root or ch[0].chord.quality in ("m(b9)", "sus4", "sus2")):
                ch[0].chord = tonic
            if pos + n >= bars and not mel and (ch[-1].chord.root != scale.root or ch[-1].chord.quality in ("quartal", "cluster", "m(b9)", "dim7")):
                ch[-1].chord = tonic
            if phrase_a is None:
                phrase_a = (n, ch)
        out += [TimedChord(c.chord, c.start + pos * m, c.duration) for c in ch]
        pos += n
        k += 1
    return out


def anchor_centre(chords: list[TimedChord], scale: Scale) -> int:
    """If a centre is not heard, give it more weight in the way of its own mode. Returns how many chords were changed."""
    changed = 0
    tonic = modal.tonic_chord(scale)
    for _ in range(3):
        notes = [Note((c.chord.bass if c.chord.bass is not None else c.chord.root) + 36, c.start, c.duration) for c in chords] + \
                [Note(p + 60, c.start, c.duration) for c in chords for p in c.chord.pcs]
        if modal.centre_strength(notes, scale, chords[0].start, chords[-1].end)["strength"] >= .72:
            break
        idx = [i for i in range(0, len(chords)) if chords[i].chord.root != scale.root and i % 4 == 0 or i == len(chords) - 1 and chords[i].chord.root != scale.root]
        idx = idx or [i for i in range(1, len(chords) - 1) if chords[i].chord.root != scale.root and chords[i - 1].chord.root != scale.root and chords[i + 1].chord.root != scale.root]
        if not idx:
            break
        chords[idx[0]].chord = tonic
        changed += 1
    return changed


# ------------------------------------------------------------------------------------------------ whole piece
def harmony_timeline(task: ScalerTask, character: str = "atmospheric_smooth", *, seed: int | None = None, mod_variant: str | None = None) -> tuple[list[TimedChord], list[Span], list[dict], list[dict]]:
    st = task.profile()
    cap = task.dials["dissonance"] / 10 if "dissonance" in task.dials else None
    prof, cx = character_profile(st, character, cap)
    if "complexity" in task.dials:
        cx = (cx + task.dials["complexity"] / 10) / 2
    seed = task.seed if seed is None else seed
    m = task.meter
    src = notes_from(task.melody) if task.melody else []
    chords: list[TimedChord] = []
    spans: list[Span] = []
    mods, centres = [], []
    for i, seg in enumerate(tonal_map(task)):
        a, b = seg["bar"] * m, (seg["bar"] + seg["bars"]) * m
        if seg["kind"] == "stable":
            sc: Scale = seg["scale"]
            if task.chords and i == 0:
                step = (b - a) / len(task.chords)
                ch = [TimedChord(parse_chord(s), k * step, step) for k, s in enumerate(task.chords)]
            else:
                mel = [Note(n.pitch, n.start - a, n.duration, n.velocity) for n in src if a <= n.start < b]
                ch = stable_harmony(sc, seg["bars"], task, prof, seed=seed + 31 * i, complexity=cx, melody=mel)
                if not mel:
                    anchor_centre(ch, sc)
            chords += [TimedChord(c.chord, c.start + a, c.duration) for c in ch]
            spans.append(Span(a, b, sc, "stable", sc.name()))
            centres.append({"kind": "stable", "centre": sc.name(), "root": sc.root, "mode": sc.mode, "bar": seg["bar"] + 1, "bars": seg["bars"]})
        else:
            sa, sb = seg["scale"], seg["to"]
            kind = mod_variant or seg.get("variant") or {"atmospheric_smooth": "seamless", "dark_expressive": "dark_cinematic", "experimental": "abyssal"}[character]
            bpc = task.bars_per_chord or max(1, min(4, seg["bars"] / 8 * (1.0 if task.dial("harmonic_motion") > .5 else 1.5)))
            mod = modulation.build(sa, sb, bars=seg["bars"], meter=m, style=prof, kind=kind, voices=task.voices, vl_mode=task.voice_leading or voicing.STYLE_MODE.get(task.main_style), bars_per_chord=bpc, start_beat=a)
            if not mod["possible"]:
                raise ValueError(mod["reason"])
            mods.append(mod)
            for c in mod["chords"]:
                x = (c["start"] - a) / (b - a)
                root = sa.root if x < .5 else sb.root
                base = sa if x < .5 else sb
                chords.append(TimedChord(Chord(c["root"], c["quality"], c["bass"] if c["bass"] != c["root"] else None), c["start"], c["duration"]))
                sc = local_scale(root, c["collection"], base)
                if spans and spans[-1].kind == "transition" and set(spans[-1].scale.pcs) == set(sc.pcs) and spans[-1].scale.root == sc.root:
                    spans[-1].end = c["start"] + c["duration"]
                else:
                    spans.append(Span(c["start"], c["start"] + c["duration"], sc, "transition", f"{sa.name()} -> {sb.name()}"))
            centres.append({"kind": "transition", "centre": f"{sa.name()} -> {sb.name()}", "bar": seg["bar"] + 1, "bars": seg["bars"], "variant": kind})
    # two equal chords in a row become one longer chord only when that keeps whole powers of two; Scaler repeats them otherwise
    return chords, spans, mods, centres


def _voice(plan: Plan):
    basses = [c.chord.bass if c.chord.bass is not None else c.chord.root for c in plan.chords]
    voicing.lead_voices(plan.chords, plan.task.voices, plan.vl_mode, basses=basses)


def _entry(task: ScalerTask, frac: float) -> float:
    if task.bars < 24:
        return 0.0
    return round(task.bars * frac / 4) * 4 * task.meter


ENTRY = {"drone": 0, "harmony": 0, "bass": .06, "sequence1": .03, "sequence2": .16, "pad_voices": .1, "melody": .1, "counterpoint1": .2, "counterpoint2": .3, "choir_lower": 0,
         "choir_upper": .06, "arpeggio": .12, "ostinato": .06, "transition": 0}


def _melody(plan: Plan, st: StyleProfile, p: dict) -> list[Note]:
    """One motif, developed. The same scale degrees are re-read in each centre, so the theme survives modulation."""
    task, m = plan.task, plan.task.meter
    base = plan.spans[0].scale
    lo, hi = max(p["register"][0], 62), min(p["register"][1], 84)
    prof = deepcopy(st)
    need = timbre.min_note_beats(p, task.bpm)
    prof.note_values = {k: v for k, v in st.note_values.items() if k >= max(.5, need) and k <= 4} or {2.0: 1.0, 1.0: .5}
    cell = 2 * m if prof.rhythmic_density < 1.2 else m
    rng = random.Random(task.seed + 101)
    best = None
    for k in range(24):  # a motif worth repeating: 4+ notes, 3+ pitches, touches the mode's characteristic degree if possible
        cand = mel_ops.generate_motif(base, prof, random.Random(task.seed * 97 + k), cell, m, base.degree_pitch(rng.choice((0, 2, 4)), (lo + hi) // 2))
        ch = modal.characteristic(base)
        q = min(len(cand), 6) * .3 + len({n.pitch for n in cand}) * .5 + (.8 if ch is not None and any(n.pitch % 12 == ch for n in cand) else 0)
        q -= .25 * max(0, max(n.pitch for n in cand) - min(n.pitch for n in cand) - 12) + 1.5 * (len(cand) < 3) + .3 * sum(abs(x.pitch - y.pitch) == 0 for x, y in zip(cand, cand[1:]))
        if best is None or q > best[0]:
            best = (q, cand)
    motif = best[1]
    plan.motif = motif
    total = plan.beats
    t = _entry(task, ENTRY["melody"])
    sparse = prof.rhythmic_density < .5
    ops = ["statement", "sequence", "statement", "inversion", "varied", "augmentation", "statement", "answer"]
    out: list[Note] = []
    k = 0
    climax = total * .7
    while t < total - m:
        op = "climax" if out and t <= climax < t + cell * 2 else ops[k % len(ops)]
        src = {"statement": lambda: motif, "sequence": lambda: mel_ops.transpose_diatonic(motif, base, rng.choice((-2, 1, 2))), "inversion": lambda: mel_ops.invert(motif, base),
               "varied": lambda: mel_ops.interval_scale(motif, base, 1.4), "augmentation": lambda: mel_ops.augment(motif, 2.0), "answer": lambda: mel_ops.transpose_diatonic(motif, base, -3),
               "climax": lambda: mel_ops.transpose_diatonic(motif, base, 4)}[op]()
        line = []
        for n in src:
            at = t + n.start
            if at >= total - 1e-6:
                break
            sc = plan.scale_at(at)
            line.append(Note(modal.map_degree(n.pitch, base, sc), at, min(n.duration, total - at), int(66 + 14 * (op == "climax") + (6 if n.start == 0 else 0))))
        line = cpt.fit_to_harmony(line, plan.chords, plan.scale_at, tolerance=.3 + .4 * st.dissonance, register=(lo, hi), meter=m)
        if line:
            plan.motif_uses.append({"at": round(t, 3), "operation": op, "centre": plan.scale_at(t).name(), "contour_kept": contour_match(src, line)})
        out += line
        span = max(n.end for n in src)
        t += math.ceil(span / m) * m + (cell if sparse and k % 2 == 1 else m if sparse else 0)
        k += 1
    if out and out[-1].end < total and total - out[-1].start <= 4 * m:  # last word: the centre itself
        last = plan.scale_at(total - .1)
        out = [n for n in out if n.start < total - 2 * m]
        near = out[-1].pitch if out else (lo + hi) // 2
        end_p = last.degree_pitch(0, near)
        out.append(Note(end_p, total - 2 * m, 2 * m, 58))
        if len(out) > 1 and out[-2].end > total - 2 * m:
            out[-2].duration = total - 2 * m - out[-2].start
    return out


def contour_match(a: Sequence[Note], b: Sequence[Note]) -> float:
    """Share of melodic directions that survived."""
    n = min(len(a), len(b))
    if n < 2:
        return 1.0
    sg = lambda x: (x > 0) - (x < 0)
    return round(sum(sg(a[i + 1].pitch - a[i].pitch) == sg(b[i + 1].pitch - b[i].pitch) for i in range(n - 1)) / (n - 1), 3)


def _drone(plan: Plan, p: dict) -> list[Note]:
    out: list[Note] = []
    lo, hi = p["register"]
    m = plan.task.meter
    trans = {}
    for md, seg in zip(plan.modulations, [c for c in plan.centres if c["kind"] == "transition"]):
        a = (seg["bar"] - 1) * m
        trans[(a, a + seg["bars"] * m)] = md
    prev = None
    for c in plan.chords:
        win = next((w for w in trans if w[0] <= c.start < w[1]), None)
        sc = plan.scale_at(c.start)
        if win is None:
            r = sc.root
        else:
            segs = [s for s in plan.spans if s.kind == "stable"]
            before = next((s.scale.root for s in reversed(segs) if s.end <= win[0] + 1e-6), sc.root)
            after = next((s.scale.root for s in segs if s.start >= win[1] - 1e-6), None)
            if after is None:
                after = plan.spans[-1].scale.root
            x = (c.start - win[0]) / (win[1] - win[0])
            pcs = c.chord.pcs
            rough = lambda q: max(ROUGHNESS[(q - y) % 12] for y in pcs) if q not in pcs else 0.0
            opts = [before, after] + ([prev % 12] if prev is not None else []) + ([c.chord.bass] if c.chord.bass is not None else [])
            r = min(opts, key=lambda q: rough(q) + (.5 * x if q == before else .5 * (1 - x) if q == after else .2) - (.15 if prev is not None and q == prev % 12 else 0))
            if c.end >= win[1] - 1e-6:
                r = after
        cands = [q for q in range(lo, hi + 1) if q % 12 == r]
        q = min(cands, key=lambda q: abs(q - (prev if prev is not None else lo + 10)))
        if out and out[-1].pitch == q and out[-1].duration + c.duration <= 8 * m:
            out[-1].duration += c.duration
        else:
            out.append(Note(q, c.start, c.duration, 62))
        prev = q
    return out


def _bass(plan: Plan, p: dict, st: StyleProfile) -> list[Note]:
    lo, hi = p["register"]
    m = plan.task.meter
    dens = plan.task.dial("rhythmic_intensity")
    out, prev = [], lo + 9
    for i, c in enumerate(plan.chords):
        root = c.chord.bass if c.chord.bass is not None else c.chord.root
        q = min((x for x in range(lo, hi + 1) if x % 12 == root), key=lambda x: abs(x - prev))
        nxt = plan.chords[i + 1] if i + 1 < len(plan.chords) else None
        if dens < .45:  # sung bass: root, then a step towards the next root
            lead = None
            if nxt and c.duration >= 2 * m:
                target = nxt.chord.bass if nxt.chord.bass is not None else nxt.chord.root
                tq = min((x for x in range(lo, hi + 1) if x % 12 == target), key=lambda x: abs(x - q))
                sc = plan.scale_at(c.end - m / 2)
                if tq != q:
                    lead = sc.step(tq, 1 if tq < q else -1)
            d = c.duration - (m / 2 if lead is not None and lead != q else 0)
            out.append(Note(q, c.start, d, 78))
            if lead is not None and lead != q and lo <= lead <= hi:
                out.append(Note(lead, c.start + d, m / 2, 66))
        else:
            cell = [(0, 0, 1.5), (1.5, 0, .5), (2, 7, 1), (3, 0, 1)] if dens < .8 else [(x * .5, 0 if x % 4 != 3 else 12, .5) for x in range(8)]
            t = c.start
            while t < c.end - 1e-6:
                for off, iv, d in cell:
                    if off < m and t + off < c.end - 1e-6:
                        x = q + iv
                        if iv == 7 and (x % 12 not in plan.scale_at(t + off).pcs or x % 12 not in c.chord.pcs):
                            x = q + 6 if (q + 6) % 12 in c.chord.pcs else q
                        out.append(Note(x if x <= hi + 7 else q, t + off, d * .9, 84 if off == 0 else 70))
                t += m
        prev = q
    return out


def _sequence(plan: Plan, register: tuple[int, int], seed: int, steps: int = 16) -> list[Note]:
    """One pattern of degrees and accents for the whole piece: modulations change the pitches it lands on, never its rhythm."""
    rng = random.Random(seed)
    pat = [0] + [rng.choice((0, 0, 4, 2, 6, 3, None, 1, 7)) for _ in range(steps - 1)]
    acc = {0, *rng.sample(range(2, steps), 3)}
    out = []
    centre = sum(register) // 2 - 3
    changes = max(4, round(16 * (.4 + plan.task.dial("monotony"))))
    cur = list(pat)
    i = 0
    while i * GRID < plan.beats - 1e-6:
        if i and i % (steps * changes) == 0:  # pitch mutation only on sounding steps: the rhythm stays
            k = rng.choice([x for x in range(1, steps) if cur[x] is not None])
            cur[k] = rng.choice((0, 2, 4, 6, 3))
        d = cur[i % steps]
        if d is not None:
            t = i * GRID
            sc = plan.scale_at(t)
            q = sc.degree_pitch(d % sc.size, centre) + (12 if d >= 7 else 0)
            tc = plan.chord_at(t)
            if i % steps in acc and q % 12 not in tc.chord.pcs:  # accents speak the harmony
                opts = [x for x in range(q - 4, q + 5) if x % 12 in tc.chord.pcs]
                q = min(opts, key=lambda x: abs(x - q)) if opts else q
            out.append(Note(q, t, GRID * .9, 92 if i % steps in acc else 66))
        i += 1
    return out


def _transition_layer(plan: Plan) -> list[Note]:
    out = []
    for md in plan.modulations:
        prev = None
        for c in md["chords"]:
            col = set(c["collection"])
            new = (col - prev) if prev is not None else set()
            for q in sorted(new)[:1]:
                if q in {(c["root"] + i) % 12 for i in range(12)} and max(ROUGHNESS[(q - v) % 12] for v in c["voicing"]) < .9:
                    out.append(Note(72 + q, c["start"], c["duration"], 48))
            prev = col
    return out


def compose(task: ScalerTask, *, character: str | None = None, mod_variant: str | None = None, measured_timbres: dict[str, dict] | None = None) -> Plan:
    """The whole piece. `character` picks one of the harmony readings; all of them are returned for comparison."""
    chars = [c for c, _ in CHARACTERS]
    character = character or chars[0]
    if character not in chars:
        raise KeyError(f"unknown harmony variant '{character}'. Known: {chars}")
    st = task.profile()
    plan = Plan(task, vl_mode=voicing.get_mode(task.voice_leading, task.main_style).name)
    plan.chords, plan.spans, plan.modulations, plan.centres = harmony_timeline(task, character, mod_variant=mod_variant)
    _voice(plan)
    m, end = task.meter, plan.beats
    for r in task.tracks:
        plan.timbres[r] = timbre.resolve(r, task.timbres.get(r), task.main_style, (measured_timbres or {}).get(r))
    dens = task.dial("spectral_density")
    tr = plan.tracks
    tr["harmony"] = [Note(p, c.start, c.duration, 70) for c in plan.chords for p in c.voicing]
    lines = voicing.split_voices(plan.chords)
    ind = task.dial("voice_independence")
    if {"choir_upper", "choir_lower", "pad_voices"} & set(task.tracks):
        moving = voicing.animate(lines, plan.chords, plan.scale_at, independence=ind, dissonance=st.dissonance, meter=m, seed=task.seed)
        half = max(1, len(moving) // 2)
        if "choir_lower" in task.tracks:
            tr["choir_lower"] = [n for ln in moving[:half] for n in ln]
        if "choir_upper" in task.tracks:
            tr["choir_upper"] = [n for ln in moving[half:] for n in ln]
        if "pad_voices" in task.tracks:
            keep = moving[1:] if dens >= .5 or len(moving) < 4 else moving[1:-1]
            tr["pad_voices"] = [n for ln in keep for n in ln]
    if "drone" in task.tracks:
        tr["drone"] = _drone(plan, plan.timbres["drone"])
    if "bass" in task.tracks:
        tr["bass"] = _bass(plan, plan.timbres["bass"], st)
    if task.melody:
        tr["melody"] = notes_from(task.melody)
        plan.motif = tr["melody"][:6]
    elif "melody" in task.tracks:
        tr["melody"] = _melody(plan, st, plan.timbres["melody"])
    fine = [(s.start, s.end, s.scale) for s in plan.spans]
    spans = []
    for a, b, sc in fine:  # the beam search is linear in length; 16-bar pieces keep it fast and the memory of the line short
        while b - a > 16 * m + 1e-6:
            spans.append((a, a + 16 * m, sc))
            a += 16 * m
        spans.append((a, b, sc))
    kind = task.counterpoint or ("imitation" if task.main_style in ("dungeon_synth", "medieval_dark_ambient", "symphonic_black_metal") else "free")
    if "counterpoint1" in task.tracks and tr.get("melody"):
        tp = plan.timbres["counterpoint1"]
        reg = (max(50, tp["register"][0]), 69)
        slow = task.dial("rhythmic_intensity") < .45
        tr["counterpoint1"] = _best_line(plan, tr["melody"], spans, st, ["atmospheric_slow", "rhythmic_independent"] if slow else ["rhythmic_independent", "active"], reg, 11, tp,
                                         kind if not task.melody else "free", ind)
    if "counterpoint2" in task.tracks and tr.get("counterpoint1"):
        tp = plan.timbres["counterpoint2"]
        reg = (43, 60)
        both = tr["melody"] + tr["counterpoint1"]
        tr["counterpoint2"] = _best_line(plan, both, spans, st, ["rhythmic_independent", "atmospheric_slow"], reg, 23, tp, "free", ind)
    if "sequence1" in task.tracks:
        tr["sequence1"] = _sequence(plan, (46, 65), task.seed + 41)
    if "sequence2" in task.tracks:
        first = tr.get("sequence1") or _sequence(plan, (46, 65), task.seed + 41)
        tr["sequence2"] = cpt.complementary(first, plan.scale_at, rate=.25, register=(62, 80), seed=task.seed + 43)
    if "arpeggio" in task.tracks:
        tr["arpeggio"] = arpeggiate(plan.chords, rate=.5, direction="updown", velocity=66)
    if "ostinato" in task.tracks:
        cell = [(0, 0, 1), (1, 2, .5), (1.5, 1, .5), (2, 0, 1), (3, 4, 1)]
        tr["ostinato"] = [Note(plan.scale_at(b * m + o).degree_pitch(d, 60), b * m + o, ln * .9, 74 if o == 0 else 62) for b in range(task.bars) for o, d, ln in cell if o < m]
    if "transition" in task.tracks:
        tr["transition"] = _transition_layer(plan)
    for r in list(tr):
        at = _entry(task, ENTRY.get(r, 0)) if not (r == "melody" and task.melody) else 0
        tr[r] = _grid([n for n in tr[r] if n.start >= at - 1e-6], end)
        if not tr[r]:
            del tr[r]
    plan.variants = harmony_variants(task, character)
    src = {p["source"] for p in plan.timbres.values()}
    if "assumed_genre_profile" in src:
        plan.notes.append("Timbres are ASSUMED genre profiles, not measurements; give a measured Nocturne TimbreProfile to replace them.")
    return plan


def _best_line(plan: Plan, against: list[Note], spans, st: StyleProfile, roles: list[str], reg: tuple[int, int], salt: int, tp: dict, kind: str, independence: float) -> list[Note]:
    """Several complete lines are written; the most independent one without clashes wins. Slow roles stay preferred when the task is slow."""
    task, best = plan.task, None
    slow_first = roles[0] == "atmospheric_slow"
    for i, role in enumerate(roles):
        for s in range(2):
            line = cpt.free_line(against, plan.chords, spans, style=st, role=role, position="below", register=reg, seed=task.seed + salt + 100 * s, meter=task.meter, timbre=timbre.hint(tp),
                                 melody_timbre=timbre.hint(plan.timbres["melody"]) if "melody" in plan.timbres else None, tempo_bpm=task.bpm, beam=12)
            if kind != "free":
                line = _imitate(plan, line, kind, reg)
            line = cpt.fit_to_harmony(line, plan.chords, plan.scale_at, against, tolerance=.35 + .4 * st.dissonance, register=reg, meter=task.meter, below=True)
            f = cpt.independence(line, against, task.meter)
            if independence >= .6 and f["rhythmic_independence"] < .4:
                other = _stagger(line, against, plan)
                g = cpt.independence(other, against, task.meter)
                if g["score"] > f["score"] and g["clashes"] <= f["clashes"]:
                    line, f = other, g
            q = f["score"] - .25 * f["clashes"] / max(1, f["strong_notes"]) - .04 * max(0, 6 - f["distinct_pitches"]) - (.12 * (1 - independence) * i if slow_first else 0)
            if task.dial("rhythmic_intensity") < .3:  # slow music: a line that chatters is the wrong line however independent it is
                q -= .15 * max(0.0, len(line) / max(1.0, (line[-1].end - line[0].start) / task.meter if line else 1) - 1.25)
            if best is None or q > best[0]:
                best = (q, line)
    return best[1]


def _stagger(line: list[Note], against: Sequence[Note], plan: Plan) -> list[Note]:
    """A line that moves only together with the other voice gets its own rhythm: on weak beats the old note is held half a beat longer
    (a suspension) and the new one follows. Pitches, order and strong beats stay; a held note may not rub against the voice above."""
    m = plan.task.meter
    on = {round(n.start, 3) for n in against}
    out = [Note(n.pitch, n.start, n.duration, n.velocity) for n in sorted(line, key=lambda n: n.start)]
    for a, b in zip(out, out[1:]):
        t = b.start
        if round(t, 3) not in on or t % m in (0, m / 2) or b.duration < 1 or abs(a.end - t) > .3 or plan.chord_at(t).start == t:
            continue
        above = [n.pitch for n in against if n.start < t + .5 and n.end > t]
        if any(abs(p - a.pitch) % 12 in (1, 11) for p in above):
            continue
        a.duration, b.start, b.duration = t + .5 - a.start, t + .5, b.duration - .5
    return out


def _imitate(plan: Plan, free: list[Note], kind: str, reg: tuple[int, int]) -> list[Note]:
    """Answers to the motif where the melody states it; the free line fills the space between them."""
    m = plan.task.meter
    base = plan.spans[0].scale
    span = max(n.end for n in plan.motif)
    out: list[Note] = []
    cycle = {"imitation": ["imitation", "inversion", "imitation", "augmentation"], "canon": ["canon"], "inversion": ["inversion"], "augmentation": ["augmentation"], "diminution": ["diminution"]}.get(kind, ["imitation"])
    busy: list[tuple[float, float]] = []
    for k, use in enumerate(plan.motif_uses):
        tf = cycle[k % len(cycle)]
        ans = cpt.answer(plan.motif, base, tf, delay=use["at"] + (m if span > m else m / 2), steps=-3 if k % 2 else -4)
        if busy and ans[0].start < busy[-1][1] - 1e-6:
            continue
        ans = [Note(modal.map_degree(n.pitch, base, plan.scale_at(n.start)), n.start, n.duration, n.velocity) for n in ans if n.start < plan.beats - 1e-6]
        if not ans:
            continue
        out += ans
        busy.append((ans[0].start, max(n.end for n in ans)))
    for n in free:
        if not any(a < n.end - 1e-6 and n.start < b - 1e-6 for a, b in busy):
            out.append(n)
    return sorted(out, key=lambda n: n.start)


def harmony_variants(task: ScalerTask, first: str | None = None) -> list[dict]:
    """Harmony alternatives for Sketch Lanes: the opening of each reading (a lane holds at most 8 chords)."""
    out = []
    names = [c for c, _ in CHARACTERS]
    if first:
        names = [first] + [n for n in names if n != first]
    k = 0
    while len(out) < task.variants and k < 9:
        ch = names[k % 3]
        chords, spans, mods, _ = harmony_timeline(task, ch, seed=task.seed + 1000 * (k // 3) + (0 if k < 3 else k))
        voicing.lead_voices(chords, task.voices, voicing.get_mode(task.voice_leading, task.main_style), basses=[c.chord.bass if c.chord.bass is not None else c.chord.root for c in chords])
        flats = prefers_flats(pc(task.root), task.mode)
        sym = [c.chord.symbol(flats) for c in chords]
        k += 1
        if any(sym == o["symbols"] for o in out):
            continue
        out.append({"id": ch if k <= 3 else f"{ch}_{(k - 1) // 3 + 1}", "character": dict(CHARACTERS)[ch], "symbols": sym, "modulations": [x["variant"] for x in mods],
                    "chords": [{"symbol": s, "start": c.start, "duration": c.duration, "voicing": list(c.voicing)} for s, c in zip(sym, chords)],
                    "voice_leading": {x: v for x, v in voicing.analyze([c.voicing for c in chords], voicing.get_mode(task.voice_leading, task.main_style)).items() if x != "issues"}})
    return out


def reharmonize(task: ScalerTask, chords: Sequence[TimedChord], from_bar: int, to_bar: int, technique: str = "chromatic_mediants", melody: Sequence[Note] = ()) -> list[TimedChord]:
    """New harmony for bars from..to (1-based, inclusive); everything else is returned untouched, voices enter and leave smoothly."""
    m = task.meter
    a, b = (from_bar - 1) * m, to_bar * m
    if b <= a:
        raise ValueError("to_bar must not be before from_bar")
    before = [c for c in chords if c.end <= a + 1e-6]
    after = [c for c in chords if c.start >= b - 1e-6]
    inside = [c for c in chords if c.end > a + 1e-6 and c.start < b - 1e-6]
    if not inside:
        raise ValueError(f"no chords in bars {from_bar}-{to_bar}")
    if any(c.start < a - 1e-6 or c.end > b + 1e-6 for c in inside):
        raise ValueError("a chord sounds across the edge of this range; choose bars where chords begin and end")
    sc = Scale(pc(task.root), task.mode)
    st = task.profile()
    new: list[TimedChord] = []
    if technique == "chromatic_mediants" and len(inside) < 4 and all(c.duration >= 2 * m for c in inside):  # room for a real path
        inside = [TimedChord(c.chord, c.start + k * c.duration / 2, c.duration / 2, c.voicing) for c in inside for k in (0, 1)]
    if technique == "chromatic_mediants":
        prev = before[-1].chord if before else modal.tonic_chord(sc)
        goal = after[0].chord if after else inside[-1].chord
        used = set()
        for i, c in enumerate(inside):
            left = len(inside) - i
            here = [n for n in melody if n.start < c.end and n.end > c.start]
            opts = [(nm, x) for nm, x, _ in modulation._transforms(prev) if nm in ("chromatic mediant", "L", "R", "P", "slide")]
            if left == 1 and not after:
                ch = goal
            else:
                ch = min((x for _, x in opts if x not in used), default=c.chord, key=lambda x: (.12 * modulation._vl(prev, x) + .1 * modulation._vl(x, goal) / left + .35 * (x.quality == "") +
                         sum(n.duration for n in here if n.pitch % 12 not in x.pcs) * .5 - .5 * (abs((x.root - prev.root) % 12 - 6) in (2, 3) and x.quality == prev.quality) + .7 * (x == c.chord), x.root))
            used.add(ch)
            new.append(TimedChord(ch, c.start, c.duration))
            prev = ch
    else:
        prof, cx = character_profile(st, technique if technique in dict(CHARACTERS) else "dark_expressive", task.dials["dissonance"] / 10 if "dissonance" in task.dials else None)
        mel = [Note(n.pitch, n.start - a, n.duration, n.velocity) for n in melody if a <= n.start < b]
        res = harmonize(mel, sc.root, sc.mode, meter=m, beats_per_chord=inside[0].duration, style=prof, variants=2, seed=task.seed + 5, complexity=cx, length_beats=b - a, beam=24)
        old = [c.chord for c in inside]
        pick = max(res["variants"], key=lambda v: sum(x["root"] != o.root or x["quality"] != o.quality for x, o in zip(v["chords"], old)))
        new = [TimedChord(Chord(c["root"], c["quality"]), c["start"] + a, c["duration"]) for c in pick["chords"]]
    n = len(before[-1].voicing) if before and before[-1].voicing else task.voices
    voicing.lead_voices(new, max(2, min(8, n)), voicing.get_mode(task.voice_leading, task.main_style), start=before[-1].voicing if before and before[-1].voicing else None)
    return before + new + after
