"""Voice leading for 2..8 real voices.

`compose.harmony.voice_progression` moves whole chords and maps voices by nearest pitch, which is right for keyboard
harmony of 3-4 notes. Here every voice is a singer or an instrument of its own: it has a range, a memory of its last
move, and is judged against every other voice. The result can be read either as chords (Scaler Main Track) or as
separate lines (Scaler User Tracks).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from ..theory.core import ROUGHNESS, Note, Scale, TimedChord


@dataclass(frozen=True)
class VLMode:
    name: str
    lo: int
    hi: int
    max_leap: int = 7
    parallel_perfect: float = 0.0  # cost of a parallel fifth / octave between two voices
    crossing: float = 8.0
    common_tone: float = 1.2  # reward for holding a shared tone
    motion: float = .35  # cost per semitone
    upper_gap: int = 12  # widest gap between neighbours above the bass
    close: float = 0.0  # >0 prefers close spacing, <0 open spacing
    third: float = 1.0  # <1: the third may be missing (open fifths)
    contrary: float = .4  # reward for outer voices in contrary motion
    note: str = ""


MODES: dict[str, VLMode] = {m.name: m for m in [
    VLMode("classical", 41, 79, 7, 4.0, 10, 1.0, .3, 12, .1, 1.0, .8, "no parallel fifths or octaves, no crossing, contrary outer voices"),
    VLMode("minimal_movement", 45, 76, 5, .4, 8, 2.0, .7, 12, .1, 1.0, .1, "smallest total motion, common tones held"),
    VLMode("dark_choir", 40, 74, 5, 1.5, 10, 1.4, .45, 12, .1, .9, .5, "low, close male-choir spacing, stepwise"),
    VLMode("open_cinematic", 36, 84, 9, .6, 6, .8, .2, 16, -.25, .9, .6, "wide spread, strong outer voices"),
    VLMode("medieval", 43, 76, 5, 0.0, 6, 1.0, .4, 12, 0.0, .35, .6, "fifths and octaves are the ideal, thirds optional"),
    VLMode("dungeon_synth", 41, 79, 7, .1, 6, 1.0, .35, 12, 0.0, .8, .4, "simple triads, parallels allowed"),
    VLMode("berlin_school", 43, 77, 5, .2, 8, 1.8, .6, 14, -.05, .8, .2, "slow pads that barely move under the sequences"),
    VLMode("ambient_drone", 36, 79, 4, .1, 8, 2.4, .8, 16, -.15, .5, .1, "nearly static, one voice moves at a time"),
    VLMode("gothic", 38, 79, 7, 1.0, 8, 1.0, .35, 12, 0.0, 1.0, .7, "organ and choir, plagal, moving inner voices"),
    VLMode("extreme_metal_orchestration", 38, 84, 9, .2, 5, .5, .2, 14, -.1, .8, .8, "brass and strings around a guitar register, bold outer lines"),
]}

STYLE_MODE = {"dark_ambient": "ambient_drone", "ritual_ambient": "ambient_drone", "industrial_dark_ambient": "ambient_drone", "drone_ambient": "ambient_drone",
              "cosmic_horror_ambient": "minimal_movement", "dark_space_ambient": "ambient_drone", "dungeon_synth": "dungeon_synth",
              "medieval_dark_ambient": "medieval", "dark_berlin_school": "berlin_school", "dark_synthwave": "minimal_movement", "dark_cinematic": "open_cinematic",
              "gothic_ambient": "gothic", "ethereal_darkwave": "minimal_movement", "darkwave": "minimal_movement",
              "true_black_metal": "extreme_metal_orchestration", "symphonic_black_metal": "extreme_metal_orchestration",
              "atmospheric_black_metal": "open_cinematic", "death_doom_atmospheric": "dark_choir"}


def get_mode(name: str | None, style: str = "dark_ambient") -> VLMode:
    key = (name or STYLE_MODE.get(style, "minimal_movement")).lower().replace(" ", "_").replace("-", "_")
    if key not in MODES:
        raise KeyError(f"unknown voice-leading mode '{name}'. Known: {sorted(MODES)}")
    return MODES[key]


def voice_ranges(mode: VLMode, voices: int) -> list[tuple[int, int]]:
    """Overlapping ranges bottom -> top."""
    span = mode.hi - mode.lo
    width = max(14, round(span / (voices * .5 + .5)))
    if voices == 1:
        return [(mode.lo, mode.hi)]
    step = (span - width) / (voices - 1)
    return [(round(mode.lo + i * step), round(mode.lo + i * step + width)) for i in range(voices)]


def _pair_cost(mode: VLMode, a_low, a_high, b_low, b_high) -> float:
    """Parallel perfects between two voices moving a -> b."""
    if a_low == b_low or a_high == b_high:
        return 0.0
    ia, ib = (a_high - a_low) % 12, (b_high - b_low) % 12
    if ia == ib and ia in (0, 7) and (b_low - a_low) * (b_high - a_high) > 0:
        return mode.parallel_perfect * (1.3 if ia == 0 else 1.0)
    return 0.0


def _expand(pcs: Sequence[int], root: int, bass: int | None, prev: tuple[int, ...] | None, ranges, mode: VLMode, width: int, keep: int,
            static_bonus: float) -> list[tuple[float, tuple[int, ...]]]:
    pcs = list(dict.fromkeys(pcs))
    third = next((p for p in pcs if (p - root) % 12 in (3, 4)), None)
    beams: list[tuple[float, tuple[int, ...]]] = [(0.0, ())]
    n = len(ranges)
    for v, (lo, hi) in enumerate(ranges):
        allowed = [bass % 12] if (v == 0 and bass is not None) else pcs
        opts = [p for p in range(lo, hi + 1) if p % 12 in allowed] or [p for p in range(lo - 6, hi + 7) if p % 12 in allowed]
        if prev is not None:
            near = [p for p in opts if abs(p - prev[v]) <= mode.max_leap + (3 if v == 0 else 0)]
            opts = near or sorted(opts, key=lambda p: abs(p - prev[v]))[:2]
        nxt = []
        for c0, chosen in beams:
            for p in opts:
                c = c0
                if chosen:
                    gap = p - chosen[-1]
                    if gap < 0:
                        c += mode.crossing
                    elif gap == 0:
                        c += 1.8  # unison: one voice disappears
                    elif chosen[-1] < 48 and gap < 5:
                        c += 1.5  # mud
                    if v > 1 and gap > mode.upper_gap:
                        c += .5 * (gap - mode.upper_gap)
                    c += mode.close * max(0, gap) * .5
                    r = max(ROUGHNESS[(p - q) % 12] for q in chosen)
                    if r >= .99 and abs(p - chosen[-1]) <= 2 and p < 60:
                        c += 1.0  # low semitone rub
                if prev is not None:
                    d = p - prev[v]
                    c += mode.motion * abs(d) - (mode.common_tone * static_bonus if d == 0 else 0)
                    for u, q in enumerate(chosen):
                        c += _pair_cost(mode, prev[u], prev[v], q, p)
                    if v == n - 1 and chosen and d * (chosen[0] - prev[0]) < 0:
                        c -= mode.contrary
                else:
                    c += .06 * abs(p - (lo + hi) / 2)
                nxt.append((c, chosen + (p,)))
        nxt.sort(key=lambda x: x[0])
        beams = nxt[:width]
    out = []
    for c, ch in beams:
        have = {p % 12 for p in ch}
        for p in pcs:
            if p not in have:
                c += (3.0 if p == root % 12 else 2.6 * mode.third if p == third else 1.0 if (p - root) % 12 == 7 else 1.8) * (1 if n >= len(pcs) else .3)
        if third is not None and mode.third >= .8 and sum(p % 12 == third for p in ch) > max(1, n // 4):
            c += .5
        out.append((c, ch))
    out.sort(key=lambda x: x[0])
    return out[:keep]


def lead_voices(chords: Sequence[TimedChord], voices: int = 4, mode: str | VLMode = "minimal_movement", *, basses: Sequence[int | None] | None = None,
                start: Sequence[int] | None = None, width: int = 40, keep: int = 10) -> list[tuple[int, ...]]:
    """Beam search over whole progressions. Fills `TimedChord.voicing`; returns one tuple per chord, bottom voice first."""
    m = mode if isinstance(mode, VLMode) else get_mode(mode)
    if not 2 <= voices <= 8:
        raise ValueError("2..8 voices")
    ranges = voice_ranges(m, voices)
    paths: list[tuple[float, list[tuple[int, ...]]]] = [(0.0, [tuple(start)] if start and len(start) == voices else [])]
    skip = len(paths[0][1])
    for i, tc in enumerate(chords):
        bass = basses[i] if basses else (tc.chord.bass if tc.chord.bass is not None else tc.chord.root)
        nxt = []
        for c0, path in paths:
            prev = path[-1] if path else None
            for c, ch in _expand(tc.chord.pcs, tc.chord.root, bass, prev, ranges, m, width, keep, 1.0):
                if len(path) >= 2 and ch == path[-1] == path[-2]:
                    c += 1.0  # do not freeze completely
                nxt.append((c0 + c, path + [ch]))
        nxt.sort(key=lambda x: x[0])
        seen, paths = set(), []
        for c, p in nxt:  # keep different endings, not one ending with different histories
            if p[-1] not in seen:
                seen.add(p[-1])
                paths.append((c, p))
            if len(paths) >= keep:
                break
    best = paths[0][1][skip:]
    for tc, v in zip(chords, best):
        tc.voicing = list(v)
    return best


def analyze(voicings: Sequence[Sequence[int]], mode: str | VLMode = "classical") -> dict:
    """Facts about a progression of equal-sized voicings; what counts as an issue depends on the mode."""
    m = mode if isinstance(mode, VLMode) else get_mode(mode)
    vs = [list(v) for v in voicings]
    issues, moves, held, par, cross, leaps, contrary, outer = [], [], 0, 0, 0, 0, 0, 0
    per_voice: list[list[int]] = [[] for _ in range(max((len(v) for v in vs), default=0))]
    for i, (a, b) in enumerate(zip(vs, vs[1:]), 1):
        if len(a) != len(b):
            issues.append({"at": i, "type": "voice_count_changes", "from": len(a), "to": len(b)})
            continue
        for k, (x, y) in enumerate(zip(a, b)):
            moves.append(abs(x - y))
            per_voice[k].append(y - x)
            held += x == y
            if abs(x - y) > m.max_leap + (3 if k == 0 else 0):
                leaps += 1
                issues.append({"at": i, "type": "large_leap", "voice": k, "semitones": y - x})
        for u in range(len(a)):
            for v in range(u + 1, len(a)):
                ia, ib = (a[v] - a[u]) % 12, (b[v] - b[u]) % 12
                if ia == ib and ia in (0, 7) and a[u] != b[u] and a[v] != b[v] and (b[u] - a[u]) * (b[v] - a[v]) > 0:
                    par += 1
                    if m.parallel_perfect >= 1.0:
                        issues.append({"at": i, "type": "parallel_" + ("octave" if ia == 0 else "fifth"), "voices": [u, v]})
        if any(b[k] > b[k + 1] for k in range(len(b) - 1)):
            cross += 1
            issues.append({"at": i, "type": "voice_crossing"})
        d0, d1 = b[0] - a[0], b[-1] - a[-1]
        if d0 and d1:
            outer += 1
            contrary += d0 * d1 < 0
    n = max(1, len(moves))
    return {"mode": m.name, "transitions": max(0, len(vs) - 1), "voices": len(vs[0]) if vs else 0, "mean_motion": round(sum(moves) / n, 2), "held_ratio": round(held / n, 3),
            "stepwise_ratio": round(sum(1 for x in moves if x <= 2) / n, 3), "large_leaps": leaps, "parallel_perfects": par, "crossings": cross,
            "contrary_outer_ratio": round(contrary / outer, 3) if outer else None,
            "distinct_pitches_per_voice": [len({v[k] for v in vs if len(v) > k}) for k in range(len(per_voice))], "issues": issues[:40]}


def compare(ours: Sequence[Sequence[int]], theirs: Sequence[Sequence[int]], mode: str = "classical") -> dict:
    """Nocturne voice leading against what Scaler made of the same chords (from a readback)."""
    a, b = analyze(ours, mode), analyze(theirs, mode)

    def cost(x):
        return x["mean_motion"] + 1.5 * x["large_leaps"] / max(1, x["transitions"]) + 2 * x["crossings"] / max(1, x["transitions"]) + \
            get_mode(mode).parallel_perfect * x["parallel_perfects"] / max(1, x["transitions"])
    ca, cb = cost(a), cost(b)
    return {"nocturne": a, "scaler": b, "cost": {"nocturne": round(ca, 3), "scaler": round(cb, 3)}, "smoother": "nocturne" if ca < cb - .05 else "scaler" if cb < ca - .05 else "equal"}


def split_voices(chords: Sequence[TimedChord], velocity: int = 64) -> list[list[Note]]:
    """The voicings as separate lines, bottom voice first; repeated pitches are tied."""
    n = max((len(c.voicing) for c in chords), default=0)
    out: list[list[Note]] = [[] for _ in range(n)]
    for c in chords:
        for k, p in enumerate(c.voicing):
            last = out[k][-1] if out[k] else None
            if last and last.pitch == p and abs(last.end - c.start) < 1e-6:
                last.duration += c.duration
            else:
                out[k].append(Note(p, c.start, c.duration, velocity))
    return out


def animate(lines: Sequence[list[Note]], chords: Sequence[TimedChord], scale_at, *, independence: float = .5, dissonance: float = .4, meter: int = 4,
            seed: int = 0) -> list[list[Note]]:
    """Hidden counterpoint: voices no longer change together. Per change a voice may be suspended (arrives late and resolves
    by step), anticipate, or reach a third by a passing tone. Only one kind of move per change and voice, never all voices."""
    import random
    rng = random.Random(seed)
    starts = {round(c.start, 6): c for c in chords}
    out: list[list[Note]] = []
    busy: dict[float, int] = {}
    for k, line in enumerate(lines):
        new = [Note(n.pitch, n.start, n.duration, n.velocity) for n in line]
        i = 1
        while i < len(new):
            a, b = new[i - 1], new[i]
            step = b.pitch - a.pitch
            room = min(a.duration, b.duration)
            used = busy.get(round(b.start, 6), 0)
            if room >= 2 and rng.random() < independence and used < max(1, len(lines) - 1) and round(b.start, 6) in starts:
                shift = 1.0 if room < 4 else rng.choice((1.0, 2.0)) if room < 8 else rng.choice((2.0, float(meter)))
                sc: Scale = scale_at(b.start)
                chord = starts[round(b.start, 6)]
                rough = max((ROUGHNESS[(a.pitch - q) % 12] for q in chord.voicing if q != b.pitch), default=0)
                if -2 <= step < 0 and rough <= .3 + dissonance:  # suspension resolving down by step
                    a.duration += shift
                    b.start, b.duration = b.start + shift, b.duration - shift
                elif 3 <= abs(step) <= 4 and a.duration > shift:  # passing tone before the change
                    mid = sc.step(a.pitch, 1 if step > 0 else -1) if sc.contains(a.pitch) else a.pitch + (1 if step > 0 else -1)
                    if min(a.pitch, b.pitch) < mid < max(a.pitch, b.pitch):
                        a.duration -= shift
                        new.insert(i, Note(mid, a.start + a.duration, shift, max(30, a.velocity - 6)))
                        i += 1
                elif step > 0 and step <= 2 and a.duration > shift + 1 and rough <= .3:  # anticipation upwards
                    a.duration -= shift / 2
                    b.start, b.duration = b.start - shift / 2, b.duration + shift / 2
                else:
                    i += 1
                    continue
                busy[round(chord.start, 6)] = used + 1
            i += 1
        out.append(new)
    return out
