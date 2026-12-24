"""Modulation as a process: the collection of pitches, the harmony, the bass and the voices move from one centre to another.

`compose.harmony.plan_modulation` gives short pivot formulas; this module writes transitions of any length (4-32 bars and more)
that are chord-by-chord playable, voice-led, measured, and checked for a really established new centre.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass
from typing import Sequence

from ..compose.styles import StyleProfile, get_style
from ..theory.core import Chord, Scale, TimedChord, dissonance, note_name, pc, prefers_flats, roman_numeral
from . import modal, voicing

VARIANTS = ["seamless", "dark_cinematic", "abyssal"]
TECHNIQUES = {
    "seamless": ["common_tones", "gradual_degree_replacement", "pedal_tone", "drone", "melodic_with_characteristic_degrees"],
    "dark_cinematic": ["chromatic_mediants", "neo_riemannian", "modal_borrowing", "direct_dramatic"],
    "abyssal": ["ambiguous_centre", "enharmonic_diminished", "drone_shift", "common_tones"],
    "common_chord": ["common_chord"], "parallel_mode": ["parallel_modes", "modal_borrowing"], "enharmonic": ["enharmonic_diminished"],
    "neo_riemannian": ["neo_riemannian"], "direct": ["direct_dramatic"],
}


@dataclass
class Step:
    chord: Chord
    bass: int
    pcs: tuple[int, ...]  # collection the melody and counterpoint may use here
    tag: str = ""


def _semi(a: int, b: int) -> int:
    d = (a - b) % 12
    return min(d, 12 - d)


def fifths_position(s: Scale) -> int | None:
    """Position on the circle of fifths of the major collection equal to this mode, None for other collections."""
    for r in range(12):
        if {(r + i) % 12 for i in (0, 2, 4, 5, 7, 9, 11)} == set(s.pcs):
            return (r * 7) % 12
    return None


def collection_path(a: Scale, b: Scale) -> list[dict]:
    """a's pitches turned into b's one degree at a time, nearest replacements first."""
    out_, in_ = [p for p in a.pcs if p not in b.pcs], [p for p in b.pcs if p not in a.pcs]
    pairs = []
    while out_ and in_:
        o, i = min(((o, i) for o in out_ for i in in_), key=lambda x: (_semi(*x), x))
        pairs.append((o, i))
        out_.remove(o)
        in_.remove(i)
    # keep what supports the old centre for a while, let the new root's own neighbours come last-but-one
    pairs.sort(key=lambda x: (x[0] == a.root, x[1] == b.root, _semi(*x)))
    cur = list(a.pcs)
    path = [{"pcs": tuple(cur), "removed": None, "added": None}]
    for o, i in pairs:
        cur[cur.index(o)] = i
        path.append({"pcs": tuple(cur), "removed": o, "added": i})
    for i in in_:
        cur.append(i)
        path.append({"pcs": tuple(cur), "removed": None, "added": i})
    for o in out_:
        cur.remove(o)
        path.append({"pcs": tuple(cur), "removed": o, "added": None})
    return path


def harmonic_distance(a: Scale, b: Scale) -> dict:
    ch = [(s["removed"], s["added"]) for s in collection_path(a, b)[1:]]
    fa, fb = fifths_position(a), fifths_position(b)
    f = None if fa is None or fb is None else min((fa - fb) % 12, (fb - fa) % 12)
    moved = sum(_semi(o, i) for o, i in ch if o is not None and i is not None) + sum(1 for o, i in ch if o is None or i is None)
    root = _semi(a.root, b.root)
    return {"changed_degrees": len(ch), "semitones_moved": moved, "fifths_apart": f, "root_interval": root,
            "distance": round(min(1.0, (len(ch) / 7 + moved / 9 + (f if f is not None else len(ch)) / 6) / 3), 3)}


def _common(c: Chord, d: Chord) -> int:
    return len(set(c.pcs) & set(d.pcs))


def _vl(c: Chord, d: Chord) -> int:
    """Smallest total semitone movement between two chords' pitch classes."""
    return sum(min(_semi(x, y) for y in c.pcs) for x in d.pcs) + sum(min(_semi(x, y) for y in d.pcs) for x in c.pcs)


def _chords(pcs, st: StyleProfile, dark: bool = True) -> list[Chord]:
    q = ["m", "", "dim"]
    if st.chord_kinds.get("sus2", 0) + st.chord_kinds.get("sus4", 0) > .8:
        q += ["sus2", "sus4"]
    if st.chord_kinds.get("seventh", 0) > .4:
        q += ["m7", "m7b5", "maj7"]
    return modal.chords_in(pcs, q)


def _seamless(a: Scale, b: Scale, n: int, st: StyleProfile) -> list[Step]:
    path = collection_path(a, b)
    ta, tb = modal.tonic_chord(a), modal.tonic_chord(b)
    common = [p for p in a.pcs if p in b.pcs]
    pedal = b.root if b.root in a.pcs else a.root if a.root in b.pcs else (common[0] if common else a.root)
    cad = modal.cadence(b)[:-1]
    middle = max(1, n - 1 - len(cad) - 1)
    steps = [Step(ta, a.root, a.pcs, "old centre")]
    used = {ta}
    for k in range(middle):
        x = (k + 1) / (middle + 1)
        stage = path[min(len(path) - 1, round(x * (len(path) - 1) + .001))]
        prev = steps[-1].chord
        fresh = stage["added"]
        best = None
        for c in _chords(stage["pcs"], st):
            s = 1.0 * _common(prev, c) - .18 * _vl(prev, c)
            s += 1.1 * (pedal in c.pcs)
            s += .9 * (fresh in c.pcs if fresh is not None and steps[-1].pcs != stage["pcs"] else 0)
            s += x * (.5 * _common(c, tb)) + (1 - x) * .4 * _common(c, ta)
            s -= 2.5 * (c == prev) + .8 * (c in used) + .5 * (c.quality == "dim" and st.dissonance < .35)
            s -= 1.2 * (c.root == b.root)  # do not arrive early
            if best is None or s > best[0]:
                best = (s, c)
        c = best[1]
        used.add(c)
        steps.append(Step(c, pedal if pedal in c.pcs else c.root, stage["pcs"], f"degree {note_name(fresh, True, False)} enters" if fresh is not None and steps[-1].pcs != stage["pcs"] else "common tones"))
    for c in cad:
        steps.append(Step(c, c.root, b.pcs, "modal cadence"))
    steps.append(Step(tb, b.root, b.pcs, "new centre"))
    return steps


_FLIP = {"m": "", "": "m"}


def _transforms(c: Chord) -> list[tuple[str, Chord, float]]:
    r, q = c.root, c.quality
    if q not in ("", "m"):
        q = "m"
    major = q == ""
    out = [("P", Chord(r, _FLIP[q]), .5), ("R", Chord((r + (9 if major else 3)) % 12, _FLIP[q]), .4), ("L", Chord((r + (4 if major else 8)) % 12, _FLIP[q]), .4),
           ("slide", Chord((r + (1 if major else 11)) % 12, _FLIP[q]), .6)]
    for d in (3, 4, 8, 9):
        out.append(("chromatic mediant", Chord((r + d) % 12, q), .55 if d in (3, 8) else .7))
    out.append(("semitone", Chord((r + 1) % 12, ""), .9))
    return out


def _triad_path(src: Chord, dst: Chord, length: int, minor_bias: float = .3) -> list[tuple[str, Chord]]:
    """Exactly `length` transformations from src to dst, no chord twice (beam)."""
    beams = [(0.0, [("", src)])]
    for i in range(length):
        nxt = []
        for cost, path in beams:
            for name, c, w in _transforms(path[-1][1]):
                if any(c == x for _, x in path) or (c == dst and i < length - 1):
                    continue
                rest = length - 1 - i
                far = _vl(c, dst)
                k = cost + w + .15 * _vl(path[-1][1], c) + (minor_bias if c.quality == "" else 0) + (max(0, far - 3 * rest) * 1.0)
                k += .5 * sum(1 for x, _ in path if x == name)
                nxt.append((k, path + [(name, c)]))
        nxt.sort(key=lambda x: x[0])
        beams = nxt[:60]
    if not beams:
        return []
    best = min(beams, key=lambda x: x[0] + 3 * (x[1][-1][1] != dst) * (_vl(x[1][-1][1], dst) + 1))
    return best[1][1:]


def _collection_for(c: Chord, a: Scale, b: Scale, x: float) -> tuple[int, ...]:
    """Collection for lines over a chromatic chord: the nearer mode, bent to contain the chord."""
    base = list((a if x < .5 else b).pcs)
    for p in c.pcs:
        if p not in base:
            j = min(range(len(base)), key=lambda i: (_semi(base[i], p), base[i] in c.pcs))
            if base[j] in c.pcs:
                base.append(p)
            else:
                base[j] = p
    return tuple(dict.fromkeys(base))


def _cinematic(a: Scale, b: Scale, n: int, st: StyleProfile) -> list[Step]:
    ta, tb = modal.tonic_chord(a), modal.tonic_chord(b)
    cad = modal.cadence(b)[0]
    if cad == tb:
        cad = Chord((b.root + 1) % 12, "")
    mid = max(1, n - 2)
    path = _triad_path(ta, cad, mid)
    steps = [Step(ta, a.root, a.pcs, "old centre")]
    for i, (name, c) in enumerate(path):
        x = (i + 1) / (len(path) + 1)
        steps.append(Step(c, c.root, _collection_for(c, a, b, x), name))
    if steps[-1].chord == tb:
        steps.pop()
    steps.append(Step(tb, b.root, b.pcs, "new centre"))
    return steps


def _abyssal(a: Scale, b: Scale, n: int, st: StyleProfile) -> list[Step]:
    ta, tb = modal.tonic_chord(a), modal.tonic_chord(b)
    # a symmetrical chord that touches both centres belongs to neither
    sym = max((Chord(r, "dim7") for r in range(3)), key=lambda c: (a.root in c.pcs) + (b.root in c.pcs) + .3 * _common(c, ta) + .3 * _common(c, tb))
    down, up = (a.root - b.root) % 12, (b.root - a.root) % 12
    walk = [(a.root - i) % 12 for i in range(1, down)] if down <= up else [(a.root + i) % 12 for i in range(1, up)]
    middle = max(1, n - 2)
    steps = [Step(ta, a.root, a.pcs, "old centre")]
    limit = max(.3, st.dissonance)
    for k in range(middle):
        x = (k + 1) / (middle + 1)
        if walk and .25 < x < .85:
            bass = walk[min(len(walk) - 1, int((x - .25) / .6 * len(walk)))]
        else:
            bass = a.root if x <= .5 else b.root
        prev = steps[-1].chord
        cands = [Chord(bass, q) for q in ("dim", "m", "m(b9)", "sus2", "dim7", "5", "")] + [Chord(r, q) for r in range(12) for q in ("m", "dim", "") if bass in Chord(r, q).pcs]
        best = None
        for c in cands:
            rough = dissonance([60 + (p - c.root) % 12 for p in c.pcs])
            s = .7 * _common(prev, c) - .15 * _vl(prev, c) + .5 * _common(c, sym) + .5 * (c.quality in ("dim", "dim7", "m(b9)"))
            s -= max(0.0, rough - limit) * 4 + 3 * (c == prev) + 1.2 * (c.quality == "") + 1.5 * (c in (ta, tb)) + .7 * sum(1 for t in steps if t.chord == c)
            s -= 1.0 * (c.quality == "dim7" and st.dissonance < .3)
            if best is None or s > best[0]:
                best = (s, c)
        c = best[1]
        steps.append(Step(c, bass, _collection_for(c, a, b, x), "centre dissolves" if x < .4 else "ambiguous" if x < .75 else "new drone emerges"))
    b2 = next((c for c in modal.chords_in(b.pcs, ("", "m")) if (b.root - c.root) % 12 in (11, 1, 2)), None)
    if len(steps) >= 4 and b2 is not None and b2 != steps[-2].chord:
        steps[-1] = Step(b2, b.root if b.root in b2.pcs else b2.root, b.pcs, "last pull")
    steps.append(Step(tb, b.root, b.pcs, "new centre"))
    return steps


def _formula(kind: str, a: Scale, b: Scale, n: int, st: StyleProfile) -> list[Step]:
    ta, tb = modal.tonic_chord(a), modal.tonic_chord(b)
    first, last = Step(ta, a.root, a.pcs, "old centre"), Step(tb, b.root, b.pcs, "new centre")
    cad = [Step(c, c.root, b.pcs, "modal cadence") for c in modal.cadence(b)[:-1]]
    if kind == "direct":
        return [first, last]
    if kind == "common_chord":
        ca, cb = modal.chords_in(a.pcs), set(modal.chords_in(b.pcs))
        piv = sorted((c for c in ca if c in cb and c not in (ta, tb)), key=lambda c: (-_common(c, ta) - _common(c, tb), c.quality == "dim", c.root))
        if not piv:
            return []
        return [first, *[Step(c, c.root, a.pcs if i == 0 else b.pcs, "pivot: " + roman_numeral(c, a) + " = " + roman_numeral(c, b)) for i, c in enumerate(piv[:max(1, min(3, n - 3))])], *cad, last]
    if kind == "parallel_mode":
        same = Scale(a.root, b.mode)
        t2 = modal.tonic_chord(same)
        mid = [Step(t2, a.root, same.pcs, f"{same.name()}: same centre, new mode")] if t2 != ta else []
        brid = max((c for c in modal.chords_in(same.pcs) if c not in (ta, tb, t2)), key=lambda c: (_common(c, tb) + .5 * _common(c, t2), -c.root))
        return [first, *mid, Step(brid, brid.root, same.pcs, "borrowed"), *cad, last]
    if kind == "enharmonic":
        lead = Chord((b.root - 1) % 12, "dim7")
        lead = min((Chord(p, "dim7") for p in lead.pcs), key=lambda c: _semi(c.root, a.root))
        return [first, Step(lead, lead.root, _collection_for(lead, a, b, .6), "diminished seventh reinterpreted"), last]
    if kind == "neo_riemannian":
        src, dst = Chord(ta.root, "m" if ta.quality == "dim" else ta.quality), Chord(tb.root, "m" if tb.quality == "dim" else tb.quality)
        heap, seen = [(0, 0, src, [])], set()
        k = 0
        while heap:
            cost, _, c, path = heapq.heappop(heap)
            if c == dst:
                mids = path[:-1]
                return [first, *[Step(x, x.root, _collection_for(x, a, b, (i + 1) / (len(path) + 1)), nm) for i, (nm, x) in enumerate(mids)], last]
            if c in seen:
                continue
            seen.add(c)
            for nm, d, _w in _transforms(c)[:4]:
                k += 1
                heapq.heappush(heap, (cost + 1, k, d, path + [(nm, d)]))
        return []
    raise KeyError(kind)


def _durations(n: int, bars: int) -> list[float]:
    """Whole bars where possible; the arrival gets the largest share."""
    if n >= bars:
        return [bars / n] * n
    arrive = max(1, round(bars * .25))
    rest = bars - arrive
    m = n - 1
    if rest < m:
        arrive, rest = bars - m, m
    base, extra = divmod(rest, m)
    d = [base + (1 if i < extra else 0) for i in range(m)]
    return [float(x) for x in d] + [float(arrive)]


def build(a: Scale, b: Scale, *, bars: int = 8, meter: int = 4, style: str | StyleProfile = "dark_ambient", kind: str = "seamless", voices: int = 4,
          vl_mode: str | None = None, bars_per_chord: float | None = None, start_voicing: Sequence[int] | None = None, start_beat: float = 0.0) -> dict:
    """One transition, voiced and measured."""
    st = get_style(style) if isinstance(style, str) else style
    bpc = bars_per_chord or {"dark_cinematic": 1.0, "abyssal": 2.0}.get(kind, 2.0)
    n = max(3, min(24, round(bars / bpc)))
    n = max(3, min(n, bars - max(1, round(bars * .25)) + 1))  # the arrival keeps at least a quarter of the transition
    fn = {"seamless": _seamless, "dark_cinematic": _cinematic, "abyssal": _abyssal}.get(kind)
    steps = fn(a, b, n, st) if fn else _formula(kind, a, b, n, st)
    if not steps:
        return {"variant": kind, "possible": False, "reason": f"no {kind.replace('_', ' ')} between {a.name()} and {b.name()}"}
    # merge accidental repeats
    merged = [steps[0]]
    for s in steps[1:]:
        if s.chord == merged[-1].chord and s.bass == merged[-1].bass:
            merged[-1].pcs = s.pcs
        else:
            merged.append(s)
    steps = merged
    dur = _durations(len(steps), bars)
    t, timed = start_beat, []
    for s, d in zip(steps, dur):
        timed.append(TimedChord(Chord(s.chord.root, s.chord.quality, s.bass if s.bass != s.chord.root else None), t, d * meter))
        t += d * meter
    m = voicing.get_mode(vl_mode, st.name.split(":")[0].split("+")[0])
    vs = voicing.lead_voices(timed, voices, m, basses=[s.bass for s in steps], start=start_voicing)
    flats = prefers_flats(b.root, b.mode)
    names = lambda ps: [note_name(p, flats, False) for p in ps]
    path = collection_path(a, b)
    vl = voicing.analyze(vs, m)
    notes = [n for line in voicing.split_voices(timed) for n in line]
    end = start_beat + bars * meter
    formed = modal.centre_formed(notes, a, b, end - max(dur[-1] + (dur[-2] if len(dur) > 1 else 0), bars * .25) * meter, end)
    tension = []
    for s, v in zip(steps, vs):
        away = 1 - _common(s.chord, modal.tonic_chord(a if s is steps[0] else b)) / 3
        tension.append(round(min(1.0, .6 * dissonance(list(v)) + .4 * max(0.0, away)), 3))
    dist = harmonic_distance(a, b)
    big = sum(1 for i in range(len(vs) - 1) for x, y in zip(vs[i], vs[i + 1]) if abs(x - y) > 4)
    changes = max(1, len(vs) - 1)
    smooth = max(0.0, 1 - vl["mean_motion"] / 5 - .4 * big / (changes * voices) - .15 * vl["crossings"] / changes)
    moves = [(y.chord.root - x.chord.root) % 12 for x, y in zip(steps, steps[1:])]
    fit = sum(st.progression_moves.get(mv, .25) for mv in moves) / max(1, len(moves))
    rough = max(dissonance(list(v)) for v in vs)
    fit = max(0.0, min(1.0, .35 + .75 * fit - .6 * max(0.0, rough - st.dissonance - .15)))
    return {
        "variant": kind, "possible": True, "techniques": TECHNIQUES[kind], "from": a.name(), "to": b.name(), "bars": bars,
        "common_degrees": names(p for p in a.pcs if p in b.pcs), "changed_degrees": [[*names([s["removed"]] if s["removed"] is not None else []), "->", *names([s["added"]] if s["added"] is not None else [])] for s in path[1:]],
        "common_chords": [c.symbol(flats) for c in modal.chords_in(a.pcs) if c in modal.chords_in(b.pcs)], "harmonic_distance": dist,
        "chords": [{"symbol": tc.chord.symbol(flats), "start": tc.start, "duration": tc.duration, "voicing": list(v), "bass": s.bass, "collection": list(s.pcs), "role": s.tag,
                    "root": tc.chord.root, "quality": tc.chord.quality} for tc, v, s in zip(timed, vs, steps)],
        "voice_motion": [{"voice": k, "path": [note_name(v[k], flats) for v in vs], "semitones": [vs[i + 1][k] - vs[i][k] for i in range(len(vs) - 1)]} for k in range(len(vs[0]))],
        "voice_leading": vl, "register_continuity": round(1 - min(1.0, big / (changes * voices)), 3), "smoothness": round(smooth, 3), "tension_curve": tension,
        "new_centre": formed, "genre_fit": round(fit, 3),
    }


def variants(a: Scale, b: Scale, **kw) -> list[dict]:
    """The three required readings of the same modulation."""
    return [build(a, b, kind=k, **kw) for k in VARIANTS]


def to_timed(mod: dict) -> list[TimedChord]:
    return [TimedChord(Chord(c["root"], c["quality"], c["bass"] if c["bass"] != c["root"] else None), c["start"], c["duration"], list(c["voicing"])) for c in mod["chords"]]


def scale_of(root, mode: str) -> Scale:
    return Scale(pc(root), mode)


__all__ = ["VARIANTS", "TECHNIQUES", "build", "variants", "collection_path", "harmonic_distance", "to_timed", "scale_of"]
