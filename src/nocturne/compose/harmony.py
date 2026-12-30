"""Harmony Engine: progression generation, melody harmonisation (beam search), voicing, voice-leading
analysis and modulation planning.

Harmonisation is a search over chord candidates per harmonic-rhythm slot, scored by melody fit
(metrically weighted chord-tone coverage, treatment of non-chord tones), style grammar (root motion,
function flow or modal/static logic), voice-leading smoothness and variety. Several distinct
variants are returned with their scores so the client can audition and choose.
"""
from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass
from typing import Sequence

from ..theory.analysis import detect_modes, metric_weight
from ..theory.core import (CHORD_TEMPLATES, ROUGHNESS, Chord, Note, Scale, TimedChord, dissonance,
                           harmonic_function, mode_intervals, notes_from, prefers_flats, roman_numeral)
from .styles import StyleProfile, get_style

KIND_TO_QUALITY_FILTER = {"tertian": {"", "m", "dim", "aug"}, "seventh": {"maj7", "7", "m7", "m7b5", "dim7", "mMaj7"},
                          "sus2": {"sus2"}, "sus4": {"sus4"}, "add9": {"add9", "madd9"}, "power": {"5"},
                          "quartal": {"quartal"}, "cluster": {"cluster"}}


def _quality_of(pcs: tuple[int, ...], root: int) -> str | None:
    rel = tuple(sorted({(p - root) % 12 for p in pcs}))
    for q, tpl in CHORD_TEMPLATES.items():
        if tuple(sorted(tpl)) == rel:
            return q
    return None


@dataclass(frozen=True)
class Candidate:
    chord: Chord
    kind: str
    borrowed: bool
    weight: float


def chord_candidates(scale: Scale, style: StyleProfile, borrow: bool = True, complexity: float = .5) -> list[Candidate]:
    out: dict[tuple, Candidate] = {}
    kinds = style.chord_kinds
    builders = {"tertian": "tertian", "seventh": "seventh", "quartal": "quartal", "sus2": "sus2", "sus4": "sus4", "add9": "add9"}
    n = scale.size
    for deg in range(n):
        for kind, w in kinds.items():
            if w <= 0:
                continue
            if kind in builders and n >= 5:
                pcs = scale.triad(deg, builders[kind])
                root = scale.pcs[deg]
            elif kind == "power":
                root = scale.pcs[deg]
                if (root + 7) % 12 not in scale.pcs:
                    continue
                pcs = (root, (root + 7) % 12)
            elif kind == "cluster":
                root = scale.pcs[deg]
                pcs = (root, scale.pcs[(deg + 1) % n], scale.pcs[(deg + 2) % n]) if n > 2 else (root,)
            else:
                continue
            q = _quality_of(pcs, root)
            if q is None:
                if kind == "cluster":
                    q = "cluster" if _quality_of(pcs, root) is None else q
                    # keep any 3-note cluster as "cluster" quality only if it matches template; else skip
                    if tuple(sorted({(p - root) % 12 for p in pcs})) != (0, 1, 2):
                        continue
                else:
                    continue
            if kind == "seventh" and complexity < .3:
                continue
            key = (root, q)
            cand = Candidate(Chord(root, q), kind, False, w * (1.15 if deg == 0 else 1.0))
            if key not in out or out[key].weight < cand.weight:
                out[key] = cand
    if borrow and n == 7:
        parallels = ["natural_minor", "dorian", "phrygian", "harmonic_minor", "major", "mixolydian"]
        for pm in parallels:
            if pm == scale.mode:
                continue
            ps = Scale(scale.root, pm)
            for deg in range(7):
                pcs = ps.triad(deg, "tertian")
                root = ps.pcs[deg]
                q = _quality_of(pcs, root)
                if q is None or (root, q) in out:
                    continue
                foreign = sum(1 for p in pcs if p not in scale.pcs)
                if foreign == 0 or foreign > 1:
                    continue
                out[(root, q)] = Candidate(Chord(root, q), "borrowed", True, .35 * (0.6 + complexity))
        # Neapolitan / bII major is idiomatic in dark minor modes
        b2 = (scale.root + 1) % 12
        if (b2, "") not in out and scale.mode in ("natural_minor", "harmonic_minor", "phrygian", "dorian"):
            out[(b2, "")] = Candidate(Chord(b2, ""), "borrowed", True, .45)
        # major V in minor modes (harmonic dominant)
        v = (scale.root + 7) % 12
        if style.harmonic_language == "functional" and (v, "") not in out and scale.mode in ("natural_minor", "dorian"):
            out[(v, "")] = Candidate(Chord(v, ""), "borrowed", True, .6)
    return list(out.values())


def _slots(total_beats: float, beats_per_chord: float, meter: int) -> list[tuple[float, float]]:
    slots = []
    t = 0.0
    while t < total_beats - 1e-6:
        d = min(beats_per_chord, total_beats - t)
        slots.append((t, d))
        t += d
    return slots


def _melody_fit(chord: Chord, mel: Sequence[Note], s0: float, dur: float, scale: Scale, style: StyleProfile, meter: int,
                all_mel: Sequence[Note]) -> float:
    pcs = set(chord.pcs)
    score = 0.0
    tol = style.dissonance
    for n in mel:
        a, b = max(n.start, s0), min(n.end, s0 + dur)
        if b <= a:
            continue
        w = (b - a) * (metric_weight(a, meter) + .25)
        pcn = n.pitch % 12
        if pcn in pcs:
            score += 1.0 * w
            continue
        # non-chord tone: judge approach/departure
        idx = next((i for i, m in enumerate(all_mel) if m is n), None)
        prev = all_mel[idx - 1] if idx else None
        nxt = all_mel[idx + 1] if idx is not None and idx + 1 < len(all_mel) else None
        stepwise_in = prev is not None and 0 < abs(n.pitch - prev.pitch) <= 2
        stepwise_out = nxt is not None and 0 < abs(nxt.pitch - n.pitch) <= 2
        rough = max(ROUGHNESS[(pcn - p) % 12] for p in pcs)
        strong = metric_weight(a, meter) >= .8
        if stepwise_in and stepwise_out and not strong:
            pen = .12  # passing / neighbour tone
        elif stepwise_out and strong:
            pen = .35 * (1 - .6 * tol)  # appoggiatura / suspension: acceptable, more so in dark styles
        else:
            pen = .7 * (1 - .5 * tol)
        if pcn not in scale.pcs:
            pen += .2
        score -= pen * w * (0.6 + .6 * rough)
    return score


def _transition(prev: Candidate | None, cur: Candidate, style: StyleProfile, scale: Scale) -> float:
    if prev is None:
        return 0.0
    mv = (cur.chord.root - prev.chord.root) % 12
    s = style.progression_moves.get(mv, 0.1) * .6
    if prev.chord == cur.chord:
        s += .35 if style.harmonic_language in ("drone", "static", "ostinato") else -.5
    common = len(set(prev.chord.pcs) & set(cur.chord.pcs))
    s += .08 * common
    if style.harmonic_language == "functional":
        f1, f2 = harmonic_function(prev.chord, scale), harmonic_function(cur.chord, scale)
        good = {("tonic", "predominant"), ("predominant", "dominant"), ("dominant", "tonic"), ("tonic", "tonic_substitute"),
                ("tonic_substitute", "predominant"), ("dominant", "tonic_substitute"), ("tonic", "dominant"),
                ("modal_colour", "dominant"), ("predominant", "tonic")}
        if (f1, f2) in good:
            s += .3
        if f1 == "dominant" and f2 == "predominant":
            s -= .25
    if cur.borrowed and prev.borrowed:
        s -= .15
    return s


def _boundary(cur: Candidate, scale: Scale, style: StyleProfile, first: bool, last: bool, penult: bool) -> float:
    s = 0.0
    rel = (cur.chord.root - scale.root) % 12
    if first and rel == 0:
        s += 1.3
    if last:
        s += 1.2 if rel == 0 else (.25 if style.harmonic_language in ("drone", "cluster") else -.4)
    if penult and style.harmonic_language == "functional":
        if rel in (7, 11):
            s += .5
        if rel == 5:
            s += .25  # plagal
    if penult and style.harmonic_language in ("modal", "drone", "static") and rel in (1, 10, 5):
        s += .35  # modal cadences: bII-i (phrygian), bVII-i, iv-i
    return s


def _tail(path: list[Candidate]) -> list[tuple[int, str]]:
    """The last two different chords, for the comparison with older pieces."""
    from .variety import merged
    return merged([(c.chord.root, c.chord.quality) for c in path[-12:]])[-2:]


def harmonize(melody: Sequence, root: int | str | None = None, mode: str | None = None, *, meter: int = 4,
              beats_per_chord: float | None = None, style: str | StyleProfile = "dark_ambient", variants: int = 3,
              beam: int = 48, seed: int = 0, borrow: bool = True, complexity: float = .5,
              fixed: dict[int, str] | None = None, min_difference: float = .3, length_beats: float | None = None, surprise: float = 0.0, history=None,
              slots: Sequence[tuple[float, float]] | None = None) -> dict:
    """Harmonise a melody. Returns detected mode hypotheses and `variants` ranked progressions.
    surprise 0..1: how far the seed may lead away from the best-scored path; history: turns of older pieces that are to be avoided; slots: (start, length) of every chord."""
    from ..theory.core import parse_chord, pc as to_pc
    st = get_style(style) if isinstance(style, str) else style
    mel = [n for n in notes_from(melody)]
    hyps = detect_modes(mel, meter) if mel else []
    if root is None or mode is None:
        if not hyps:
            raise ValueError("cannot detect mode of an empty melody; give root and mode")
        top = hyps[0]
        root = top.root if root is None else to_pc(root)
        mode = top.mode if mode is None else mode
    scale = Scale(to_pc(root), mode)
    total = length_beats or (max(n.end for n in mel) if mel else meter * 4)
    total = math.ceil(total / meter - 1e-6) * meter
    if beats_per_chord is None:
        lo, hi = st.harmonic_rhythm_bars
        avg = (lo + hi) / 2
        bars = min((.5, 1, 2, 4, 8, 16), key=lambda b: abs(math.log2(b) - math.log2(max(.5, avg))))
        if st.harmonic_language in ("functional", "modal"):
            bars = min(bars, 2)
        beats_per_chord = bars * meter
        while beats_per_chord > total / 2 and beats_per_chord > meter / 2:
            beats_per_chord /= 2
    slots = list(slots) if slots else _slots(total, beats_per_chord, meter)
    cands = chord_candidates(scale, st, borrow, complexity)
    fixed_c = {int(k): parse_chord(v) for k, v in (fixed or {}).items()}
    # precompute local scores
    local = []
    for i, (s0, d) in enumerate(slots):
        in_slot = [n for n in mel if n.start < s0 + d and n.end > s0]
        row = []
        for c in cands:
            if i in fixed_c and (c.chord.root, c.chord.quality) != (fixed_c[i].root, fixed_c[i].quality):
                continue
            ls = _melody_fit(c.chord, in_slot, s0, d, scale, st, meter, mel)
            ls += .8 * c.weight
            ls += _boundary(c, scale, st, i == 0, i == len(slots) - 1, i == len(slots) - 2)
            # roughness of chord itself vs style tolerance
            ls -= max(0.0, dissonance(list(c.chord.pcs)) - st.dissonance) * .8
            row.append((c, ls))
        if i in fixed_c and not row:
            fc = fixed_c[i]
            row.append((Candidate(fc, "fixed", False, 1.0), 2.0))
        local.append(row)
    results = []
    rng = random.Random(seed)
    previous: list[list[Chord]] = []
    for v in range(variants):
        noise = {(i, id(c)): rng.gauss(0, .12 * (v > 0) + .6 * surprise) for i, row in enumerate(local) for c, _ in row}
        beams: list[tuple[float, list[Candidate]]] = [(0.0, [])]
        for i, row in enumerate(local):
            nxt = []
            for sc, path in beams:
                prev = path[-1] if path else None
                tail = _tail(path) if history else None
                for c, ls in row:
                    s = sc + ls + _transition(prev, c, st, scale) + noise[(i, id(c))]
                    if surprise and prev is not None and prev.chord == c.chord and i not in fixed_c:
                        s -= 1.1 * surprise  # standing still is the cheapest way to repeat nothing
                    if history and i not in fixed_c:
                        s -= history.penalty(tail, (c.chord.root, c.chord.quality))
                    # avoid long verbatim chord repetition (static styles may hold a chord, but not forever)
                    rep = 0
                    for q in reversed(path):
                        if q.chord != c.chord:
                            break
                        rep += 1
                    if rep >= 2:
                        s -= .45 * (rep - 1) * (.6 if st.harmonic_language in ("drone", "static", "ostinato") else 1.0)
                    # diversity vs. previously returned variants (fixed slots exempt)
                    if i not in fixed_c:
                        for pv in previous:
                            if i < len(pv) and pv[i] == c.chord:
                                s -= 1.2 * min_difference + .3
                    nxt.append((s, path + [c]))
            nxt.sort(key=lambda x: x[0], reverse=True)
            beams = nxt[:beam]
        best_score, best = beams[0]
        chords = [c.chord for c in best]
        diff = min((sum(a != b for a, b in zip(chords, pv)) / len(chords) for pv in previous), default=1.0)
        previous.append(chords)
        timed = [TimedChord(c.chord, s0, d) for c, (s0, d) in zip(best, slots)]
        voice_progression(timed, scale)
        results.append({
            "variant": v, "score": round(best_score, 3), "difference_from_others": round(diff, 3),
            "chords": [tc.as_dict(scale) for tc in timed], "borrowed": [i for i, c in enumerate(best) if c.borrowed],
            "melody_fit": round(sum(_melody_fit(tc.chord, mel, tc.start, tc.duration, scale, st, meter, mel) for tc in timed) /
                                max(1e-6, sum(n.duration for n in mel)), 3) if mel else None,
        })
    return {"scale": scale.name(), "root_pc": scale.root, "mode": scale.mode, "beats_per_chord": beats_per_chord,
            "style": st.name, "mode_hypotheses": [h.as_dict() for h in hyps[:5]], "variants": results}


# ------------------------------------------------------------------------------------ voicing
def _voicing_options(chord: Chord, lo: int, hi: int, voices: int) -> list[tuple[int, ...]]:
    pcs = list(dict.fromkeys(chord.pcs))
    pool = [p for p in range(lo, hi + 1) if p % 12 in pcs]
    opts = []
    for combo in itertools.combinations(pool, voices):
        if not set(chord.pcs) <= {p % 12 for p in combo} and len(pcs) <= voices:
            continue
        if combo[-1] - combo[0] > 24:
            continue
        gaps = [b - a for a, b in zip(combo, combo[1:])]
        if any(g > 12 for g in gaps[1:]):
            continue
        if combo[0] < 48 and gaps and gaps[0] < 5:
            continue  # muddy low intervals
        opts.append(combo)
    return opts


def voice_progression(timed: list[TimedChord], scale: Scale | None = None, lo: int = 48, hi: int = 74, voices: int = 4,
                      allow_parallels: bool = True) -> list[TimedChord]:
    """Assign voicings minimising total voice movement (DP), filling TimedChord.voicing in place."""
    if not timed:
        return timed
    layers = []
    for tc in timed:
        v = min(voices, max(3, len(set(tc.chord.pcs)) + (1 if len(set(tc.chord.pcs)) < voices else 0)))
        opts = _voicing_options(tc.chord, lo, hi, v) or _voicing_options(tc.chord, lo - 6, hi + 6, len(set(tc.chord.pcs)))
        if not opts:
            opts = [tuple(sorted(lo + ((p - lo) % 12) for p in tc.chord.pcs))]
        if len(opts) > 160:
            centre = (lo + hi) / 2
            opts = sorted(opts, key=lambda o: abs(sum(o) / len(o) - centre))[:160]
        layers.append(opts)

    def move(a, b):
        # match voices by order; size mismatch handled by nearest mapping
        cost = 0
        for x in b:
            cost += min(abs(x - y) for y in a)
        if not allow_parallels and len(a) == len(b):
            for (a1, a2), (b1, b2) in zip(itertools.combinations(a, 2), itertools.combinations(b, 2)):
                if (a2 - a1) % 12 in (0, 7) and (b2 - b1) % 12 == (a2 - a1) % 12 and a1 != b1:
                    cost += 6
        return cost

    centre = (lo + hi) / 2
    dp = [{o: (abs(sum(o) / len(o) - centre) * .3, None) for o in layers[0]}]
    for k in range(1, len(layers)):
        row = {}
        for o in layers[k]:
            best = min(((dp[-1][p][0] + move(p, o), p) for p in dp[-1]), key=lambda x: x[0])
            row[o] = best
        dp.append(row)
    end = min(dp[-1], key=lambda o: dp[-1][o][0])
    path = [end]
    for k in range(len(dp) - 1, 0, -1):
        path.append(dp[k][path[-1]][1])
    path.reverse()
    for tc, v in zip(timed, path):
        tc.voicing = list(v)
        bass_pc = v[0] % 12
        tc.chord = Chord(tc.chord.root, tc.chord.quality, bass_pc if bass_pc != tc.chord.root else None)
    return timed


def chords_to_notes(timed: Sequence[TimedChord], velocity: int = 64, overlap: float = 0.0, channel: int = 0) -> list[Note]:
    out = []
    for tc in timed:
        for p in tc.voicing:
            out.append(Note(p, tc.start, tc.duration + overlap, velocity, channel))
    return out


def analyze_voice_leading(timed_or_voicings: Sequence, allow_parallels: bool = False) -> dict:
    vs = [tc.voicing if isinstance(tc, TimedChord) else list(tc) for tc in timed_or_voicings]
    issues = []
    total_move = 0
    common_kept = 0
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        if len(a) == len(b):
            for va, vb in zip(a, b):
                total_move += abs(va - vb)
                if va == vb:
                    common_kept += 1
                if abs(va - vb) > 7:
                    issues.append({"at": i + 1, "type": "large_leap", "from": va, "to": vb})
            for (x1, x2), (y1, y2) in zip(itertools.combinations(range(len(a)), 2), itertools.combinations(range(len(b)), 2)):
                ia, ib = (a[x2] - a[x1]) % 12, (b[y2] - b[y1]) % 12
                if ia == ib and ia in (0, 7) and a[x1] != b[y1] and not allow_parallels:
                    issues.append({"at": i + 1, "type": "parallel_" + ("octave" if ia == 0 else "fifth"), "voices": [x1, x2]})
            if any(b[k] > b[k + 1] for k in range(len(b) - 1)):
                issues.append({"at": i + 1, "type": "voice_crossing"})
    return {"transitions": max(0, len(vs) - 1), "total_semitone_motion": total_move,
            "mean_motion_per_change": round(total_move / max(1, len(vs) - 1), 2), "common_tones_held": common_kept, "issues": issues}


# ----------------------------------------------------------------------------- progressions
def generate_progression(root, mode: str, bars: int = 8, *, meter: int = 4, style: str = "dark_ambient", seed: int = 0,
                         beats_per_chord: float | None = None, complexity: float = .5, pedal: bool = False, count: int = 3,
                         surprise: float = 0.0, history=None) -> dict:
    """Progression(s) without a melody: harmonise an empty line using the same grammar; adds pedal option."""
    from ..theory.core import pc as to_pc
    res = harmonize([], to_pc(root), mode, meter=meter, beats_per_chord=beats_per_chord, style=style, variants=count, seed=seed,
                    complexity=complexity, length_beats=bars * meter, surprise=surprise, history=history)
    if pedal:
        for v in res["variants"]:
            for c in v["chords"]:
                c["pedal"] = to_pc(root)
    return res


def suggest_next(chords: Sequence[str], root, mode: str, style: str = "dark_ambient", top: int = 5) -> list[dict]:
    from ..theory.core import parse_chord, pc as to_pc
    st = get_style(style)
    scale = Scale(to_pc(root), mode)
    cands = chord_candidates(scale, st)
    prev = None
    if chords:
        pc_ = parse_chord(chords[-1])
        prev = Candidate(pc_, "given", False, 1.0)
    scored = sorted(((_transition(prev, c, st, scale) + .3 * c.weight, c) for c in cands), key=lambda x: x[0], reverse=True)
    flats = prefers_flats(scale.root, mode)
    return [{"symbol": c.chord.symbol(flats), "roman": roman_numeral(c.chord, scale), "function": harmonic_function(c.chord, scale),
             "score": round(s, 3), "borrowed": c.borrowed} for s, c in scored[:top]]


# ------------------------------------------------------------------------------ modulation
def plan_modulation(src_root, src_mode: str, dst_root, dst_mode: str, *, meter: int = 4, bars: int = 4,
                    style: str = "dark_ambient") -> dict:
    """Musically grounded paths between two tonal/modal centres (not a transposition)."""
    from ..theory.core import pc as to_pc
    a, b = Scale(to_pc(src_root), src_mode), Scale(to_pc(dst_root), dst_mode)
    st = get_style(style)
    common_pcs = sorted(set(a.pcs) & set(b.pcs))
    ca = {(c.chord.root, c.chord.quality): c for c in chord_candidates(a, st, borrow=False)}
    cb = {(c.chord.root, c.chord.quality): c for c in chord_candidates(b, st, borrow=False)}
    pivots = [ca[k].chord for k in ca if k in cb and ca[k].chord.quality in ("", "m", "sus2", "sus4", "5")]
    flats = prefers_flats(b.root, b.mode)
    beats = bars * meter
    strategies = []
    tonic_a = Chord(a.root, "m" if 3 in mode_intervals(a.mode) else "")
    tonic_b = Chord(b.root, "m" if 3 in mode_intervals(b.mode) else "")

    def mk(name, chords, logic, contrast):
        chords = [c for i, c in enumerate(chords) if i == 0 or set(c.pcs) != set(chords[i - 1].pcs)]
        step = beats / len(chords)
        timed = [TimedChord(c, i * step, step) for i, c in enumerate(chords)]
        voice_progression(timed, b)
        return {"strategy": name, "logic": logic, "contrast": contrast, "duration_beats": beats,
                "chords": [dict(tc.as_dict(b), symbol=tc.chord.symbol(flats)) for tc in timed],
                "voice_leading": analyze_voice_leading(timed, True)}

    if pivots and a.root != b.root:
        pv = max(pivots, key=lambda c: (len(set(c.pcs) & set(tonic_b.pcs)), -abs(((c.root - b.root) % 12) - 5)))
        dom = Chord((b.root + 7) % 12, "" if b.mode not in ("phrygian", "locrian") else "m")
        seq = [tonic_a, pv, dom, tonic_b] if st.harmonic_language == "functional" else [tonic_a, pv, pv, tonic_b]
        strategies.append(mk("pivot_chord", seq, f"{pv.symbol(flats)} belongs to both centres and reinterprets toward the new one", .4))
    if common_pcs:
        pedal = max(common_pcs, key=lambda p: (p in (a.root, b.root), p == (b.root + 7) % 12))
        seq = [tonic_a, Chord(pedal, "5") if (pedal + 7) % 12 in b.pcs else Chord(pedal, "sus2" if (pedal + 2) % 12 in b.pcs else "5"), tonic_b]
        strategies.append(mk("common_tone_pedal", seq, f"pitch class {pedal} is held as a pedal while the harmony changes around it", .3))
    # gradual mode-degree substitution (same or different centre): change one differing pc per step
    diff_out = [p for p in a.pcs if p not in b.pcs]
    diff_in = [p for p in b.pcs if p not in a.pcs]
    if a.root == b.root and diff_out:
        cur = set(a.pcs)
        seq = [tonic_a]
        for o, i_ in zip(diff_out, diff_in):
            cur = (cur - {o}) | {i_}
            # chord that features the new degree, rooted on the centre if possible
            ch = Chord.from_pcs({a.root, i_, (a.root + 7) % 12} if (a.root + 7) % 12 in cur else {a.root, i_}, a.root)
            seq.append(ch or tonic_b)
        seq.append(tonic_b)
        strategies.append(mk("modal_degree_substitution", seq, f"degrees {diff_out}->{diff_in} are replaced one at a time over a stable centre", .2))
    # chromatic voice leading: move chord tones by semitone toward target
    chrom = []
    curc = tonic_a
    for _ in range(3):
        if set(curc.pcs) == set(tonic_b.pcs):
            break
        best = None
        for r in range(12):
            for q in ("", "m", "sus2", "sus4", "aug", "dim"):
                c = Chord(r, q)
                dist = sum(min(min((x - y) % 12, (y - x) % 12) for y in curc.pcs) for x in c.pcs)
                closer = sum(min(min((x - y) % 12, (y - x) % 12) for y in tonic_b.pcs) for x in c.pcs)
                if 1 <= dist <= 3:
                    sc = closer + .3 * dist
                    if best is None or sc < best[0]:
                        best = (sc, c)
        if best is None:
            break
        curc = best[1]
        chrom.append(curc)
    if chrom and set(tonic_a.pcs) != set(tonic_b.pcs):
        strategies.append(mk("chromatic_voice_leading", [tonic_a] + chrom + [tonic_b], "each step moves voices by semitones/tones toward the goal sonority", .6))
    # direct / chromatic mediant (cinematic)
    if (b.root - a.root) % 12 in (3, 4, 8, 9):
        strategies.append(mk("chromatic_mediant", [tonic_a, tonic_b], "direct mediant shift with common tone, typical of cinematic dark styles", .8))
    return {"from": a.name(), "to": b.name(), "common_pitch_classes": common_pcs,
            "pivot_chords": [c.symbol(flats) for c in pivots], "strategies": strategies}
