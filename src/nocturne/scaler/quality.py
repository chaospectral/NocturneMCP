"""Heuristic 0..100 scores with reasons. They describe measurable craft (does the mode hold, do the voices sing), not beauty;
a low score always says what lowered it and where."""
from __future__ import annotations

from typing import Sequence

from ..theory.core import Note, Scale, dissonance
from . import counterpoint as cpt
from . import modal, timbre, voicing
from .planning import Plan, contour_match

DISCLAIMER = "heuristic measurements of craft, not a judgement of taste"


def _s(x: float) -> int:
    return int(round(100 * max(0.0, min(1.0, x))))


def modal_integrity(plan: Plan) -> dict:
    allv = [n for t in plan.tracks.values() for n in t]
    parts, why = [], []
    for sp in plan.spans:
        if sp.kind != "stable":
            continue
        c = modal.centre_strength(allv, sp.scale, sp.start, sp.end)
        parts.append((sp.end - sp.start, c["strength"]))
        if c["strength"] < .65:
            why.append(f"{sp.scale.name()} (from beat {sp.start:g}) is weak: strength {c['strength']}, {c['in_mode']:.0%} in the mode, root in the bass {c['bass_root']:.0%}")
    foreign = 0
    for n in allv:
        sc = plan.scale_at(n.start)
        foreign += not sc.contains(n.pitch) and n.pitch % 12 not in plan.chord_at(n.start).chord.pcs
    share = foreign / max(1, len(allv))
    if share > .02:
        why.append(f"{share:.1%} of the notes belong neither to the local mode nor to the chord")
    tot = sum(w for w, _ in parts) or 1
    return {"score": _s(sum(w * s for w, s in parts) / tot - share if parts else .7 - share), "reasons": why, "foreign_notes": foreign}


def harmony_quality(plan: Plan) -> dict:
    ch, why = plan.chords, []
    st = plan.task.profile()
    n = len(ch)
    distinct = len({(c.chord.root, c.chord.quality) for c in ch})
    want = min(n, 3 + round(5 * (1 - plan.task.dial("monotony"))))
    variety = min(1.0, distinct / max(1, want))
    if variety < .8:
        why.append(f"only {distinct} different chords in {n} (about {want} would suit the wanted monotony)")
    rough = [dissonance(c.voicing) for c in ch if c.voicing]
    limit = st.dissonance + .15
    over = [i for i, r in enumerate(rough) if r > limit]
    if over:
        why.append(f"{len(over)} chords are rougher than the limit {limit:.2f}: {[ch[i].chord.symbol(True) for i in over[:4]]}")
    stuck = sum(a.chord == b.chord for a, b in zip(ch, ch[1:])) / max(1, n - 1)
    loops = len({tuple((c.chord.root, c.chord.quality) for c in ch[i:i + 4]) for i in range(max(1, n - 3))}) / max(1, n - 3)
    allowed = .1 + .35 * plan.task.dial("monotony")
    if stuck > allowed:
        why.append(f"{stuck:.0%} of the changes repeat the same chord")
    home = ch[0].chord.root == plan.spans[0].scale.root and ch[-1].chord.root == plan.spans[-1].scale.root
    if not home:
        why.append("the harmony does not begin and end on its centres")
    if loops < .35 and plan.task.dial("monotony") < .6:
        why.append("long stretches repeat the same four chords")
    return {"score": _s((.3 * variety + .3 * (1 - len(over) / max(1, n)) + .15 * min(1.0, loops / max(.2, .7 - .5 * plan.task.dial("monotony"))) + .1 * home + .15) - .8 * max(0.0, stuck - allowed)), "reasons": why, "distinct_chords": distinct, "max_roughness": round(max(rough, default=0), 3)}


def voice_leading(plan: Plan) -> dict:
    a = voicing.analyze([c.voicing for c in plan.chords], plan.vl_mode)
    t = max(1, a["transitions"])
    why = []
    s = 1.0 - max(0.0, a["mean_motion"] - 1.5) * .12 - .25 * min(1, a["large_leaps"] / t) - .5 * min(1, a["crossings"] / t)
    pen = voicing.get_mode(plan.vl_mode).parallel_perfect
    if pen >= 1 and a["parallel_perfects"]:
        s -= .3 * min(1.0, a["parallel_perfects"] / t)
        why.append(f"{a['parallel_perfects']} parallel perfect intervals in {t} changes")
    if a["mean_motion"] > 2.5:
        why.append(f"voices move {a['mean_motion']} semitones on average")
    if a["large_leaps"]:
        why.append(f"{a['large_leaps']} leaps beyond the limit of the mode {a['mode']}")
    frozen = [i for i, d in enumerate(a["distinct_pitches_per_voice"]) if d < 2 and t > 6]
    if frozen:
        s -= .08 * len(frozen)
        why.append(f"voices {frozen} never move")
    return {"score": _s(s), "reasons": why, "facts": {k: v for k, v in a.items() if k != "issues"}, "issues": a["issues"][:10]}


def counterpoint_quality(plan: Plan) -> dict | None:
    lines = [r for r in ("melody", "counterpoint1", "counterpoint2") if plan.tracks.get(r)]
    if len(lines) < 2:
        return None
    why, sc, facts = [], [], {}
    for i, r in enumerate(lines[1:], 1):
        others = [n for o in lines[:i] for n in plan.tracks[o]]
        f = cpt.independence(plan.tracks[r], others, plan.task.meter)
        ch = cpt.check_counterpoint(plan.tracks[lines[i - 1]], plan.tracks[r], plan.task.meter, True, "below")
        x = f["score"] - .3 * min(1.0, ch["voice_crossings"] / max(1, ch["pairs"]))
        facts[r] = {**f, "crossings": ch["voice_crossings"], "strong_beat_dissonance": ch["strong_beat_dissonance_ratio"]}
        if f["rhythmic_independence"] < .25:
            why.append(f"{r}: only {f['rhythmic_independence']:.0%} of its notes start on their own")
        if f["distinct_pitches"] < 5:
            why.append(f"{r}: only {f['distinct_pitches']} different pitches")
        if f["clashes"]:
            why.append(f"{r}: {f['clashes']} semitone clashes on strong beats")
        sc.append(x)
    return {"score": _s(sum(sc) / len(sc)), "reasons": why, "facts": facts}


def modulation_smoothness(plan: Plan) -> dict | None:
    if not plan.modulations:
        return None
    why, sc, facts = [], [], []
    allv = [n for t in plan.tracks.values() for n in t]
    m = plan.task.meter
    segs = [c for c in plan.centres if c["kind"] == "transition"]
    stables = [s for s in plan.spans if s.kind == "stable"]
    for md, seg in zip(plan.modulations, segs):
        a, b = (seg["bar"] - 1) * m, (seg["bar"] - 1 + seg["bars"]) * m
        src = next((s.scale for s in reversed(stables) if s.end <= a + 1e-6), plan.spans[0].scale)
        after = next((s for s in stables if s.start >= b - 1e-6), None)
        dst = after.scale if after else Scale(plan.spans[-1].scale.root, md_mode(plan, seg))
        w0, w1 = b - max(m, (b - a) * .25), min(plan.beats, b + (min(8 * m, after.end - after.start) if after else 0))
        formed = modal.centre_formed(allv, src, dst, w0, w1)
        dramatic = {"dark_cinematic": .08, "abyssal": .04}.get(md["variant"], 0)  # a dramatic reading is not meant to be smooth
        x = .5 * min(1.0, md["smoothness"] + dramatic) + .2 * md["register_continuity"] + .3 * formed["target"]["strength"]
        if not formed["formed"]:
            x -= .2
            why.append(f"{md['to']} is not established: " + "; ".join(formed["reasons"]))
        if md["smoothness"] < .6:
            why.append(f"{md['from']} -> {md['to']}: voices move {md['voice_leading']['mean_motion']} semitones on average")
        facts.append({"from": md["from"], "to": md["to"], "variant": md["variant"], "smoothness": md["smoothness"], "new_centre_formed": formed["formed"], "strength": formed["target"]["strength"], "old_centre": formed["source"]["strength"]})
        sc.append(x)
    return {"score": _s(sum(sc) / len(sc)), "reasons": why, "facts": facts}


def md_mode(plan: Plan, seg: dict) -> str:
    i = [c for c in plan.centres if c["kind"] == "transition"].index(seg)
    return plan.task.modulations[i].mode


def style_match(plan: Plan) -> dict:
    st, why = plan.task.profile(), []
    lo, hi = st.tempo
    t = plan.task.bpm
    tempo = 1.0 if lo <= t <= hi else max(0.0, 1 - min(abs(t - lo), abs(t - hi)) / lo * 2)
    if tempo < 1:
        why.append(f"{t:g} BPM is outside the usual {lo}-{hi} of the style")
    mode = max(st.modes.get({"aeolian": "natural_minor", "minor": "natural_minor"}.get(s.scale.mode, s.scale.mode), 0) for s in plan.spans) / max(st.modes.values())
    if mode < .4:
        why.append("the mode is unusual for the style (your choice is kept)")
    bars = [c.duration / plan.task.meter for c in plan.chords]
    mean = sum(bars) / len(bars)
    a, b = st.harmonic_rhythm_bars
    rh = 1.0 if a * .5 <= mean <= b * 1.5 else .6
    if rh < 1:
        why.append(f"a chord lasts {mean:.1f} bars on average, the style prefers {a:.1f}-{b:.1f}")
    rough = sum(dissonance(c.voicing) for c in plan.chords) / len(plan.chords)
    d = 1 - min(1.0, max(0.0, rough - st.dissonance - .1) * 3)
    return {"score": _s(.3 * tempo + .25 * (.4 + .6 * min(1, mode)) + .25 * rh + .2 * d), "reasons": why}


def development(plan: Plan) -> dict:
    why = []
    n = plan.task.bars
    m = plan.task.meter
    if n < 8:
        return {"score": 70, "reasons": ["too short to develop"], "tension": []}
    allv = [x for t in plan.tracks.values() for x in t]
    k = 8
    tens = []
    for i in range(k):
        a, b = plan.beats * i / k, plan.beats * (i + 1) / k
        here = [x for x in allv if a <= x.start < b]
        layers = sum(any(a <= x.start < b for x in t) for t in plan.tracks.values())
        ch = [dissonance(c.voicing) for c in plan.chords if a <= c.start < b]
        tens.append(round(.45 * layers / max(1, len(plan.tracks)) + .25 * min(1.0, len(here) / (b - a) / 4) + .3 * (sum(ch) / len(ch) if ch else 0) / .5, 3))
    rng = max(tens) - min(tens)
    peak = tens.index(max(tens))
    uses = plan.motif_uses
    kept = sum(u["contour_kept"] for u in uses) / len(uses) if uses else None
    ops = len({u["operation"] for u in uses})
    mono = plan.task.dial("monotony")
    s = .3 * min(1.0, rng / max(.08, .3 * (1 - mono) + .05)) + .25 * (1.0 if peak >= 3 else .5) + .25 * (kept if kept is not None else .6) + .2 * min(1.0, ops / 3 if uses else .6)
    if rng < .06:
        why.append("tension hardly changes from beginning to end")
    if peak < 3:
        why.append("the densest moment comes in the first third")
    if kept is not None and kept < .7:
        why.append(f"the motif keeps only {kept:.0%} of its contour")
    return {"score": _s(s), "reasons": why, "tension": tens, "motif_contour_kept": None if kept is None else round(kept, 3), "motif_operations": ops}


def timbre_compat(plan: Plan) -> dict:
    sc, why = [], []
    for r, ns in plan.tracks.items():
        p = plan.timbres.get(r) or timbre.resolve(r, None, plan.task.main_style)
        c = timbre.compatibility(r, ns, p, plan.task.bpm)
        sc.append(c["score"])
        why += [f"{r}: {x}" for x in c["reasons"]]
    src = sorted({p["source"] for p in plan.timbres.values()}) or ["assumed_genre_profile"]
    return {"score": _s(sum(sc) / len(sc)), "reasons": why, "based_on": src}


def evaluate(plan: Plan) -> dict:
    parts = {"Harmony Quality": harmony_quality(plan), "Voice Leading": voice_leading(plan), "Counterpoint Quality": counterpoint_quality(plan), "Modulation Smoothness": modulation_smoothness(plan),
             "Modal Integrity": modal_integrity(plan), "Style Match": style_match(plan), "Musical Development": development(plan), "Timbre Compatibility": timbre_compat(plan)}
    out = {k: v if v is not None else {"score": None, "reasons": ["not applicable to this task"]} for k, v in parts.items()}
    have = [v["score"] for v in out.values() if v["score"] is not None]
    return {"note": DISCLAIMER, "overall": round(sum(have) / len(have)), "scores": out}


def compare_range(before: Sequence[Note], after: Sequence[Note], a: float, b: float, tol: float = .03) -> dict:
    """Did anything outside [a, b) change? Used for partial edits."""
    def rounded(ns):
        return [(round(n.start, 2), n.pitch, round(n.duration, 1)) for n in sorted(ns, key=lambda n: (n.start, n.pitch)) if not a - 1e-6 <= n.start < b - 1e-6]
    x, y = rounded(before), rounded(after)
    same = len(x) == len(y) and all(p[1] == q[1] and abs(p[0] - q[0]) <= tol and abs(p[2] - q[2]) <= .11 for p, q in zip(x, y))
    inside = sum(a - 1e-6 <= n.start < b - 1e-6 for n in after)
    return {"outside_unchanged": same, "notes_outside": len(x), "notes_inside_now": inside}


__all__ = ["evaluate", "compare_range", "contour_match"]
