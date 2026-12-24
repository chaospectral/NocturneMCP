"""Bassline, Rhythm and Sequencer engines. All output is plain editable note lists (beats)."""
from __future__ import annotations

import random
from typing import Sequence

from ..theory.analysis import metric_weight
from ..theory.core import Note, Scale, TimedChord
from .styles import get_style

# ===================================================================================== BASS
BASS_STYLES = ["pedal", "root", "root_fifth", "ostinato", "arpeggiated", "berlin_sequence", "synthwave", "modal_walk", "drone"]


def generate_bass(chords: Sequence[TimedChord], scale: Scale, *, kind: str = "root", meter: int = 4, register=(28, 50),
                  seed: int = 0, velocity: int = 84, timbre: dict | None = None, tempo_bpm: float = 90.0,
                  approach_next_section: float | None = None) -> list[Note]:
    rng = random.Random(seed)
    lo, hi = register
    out: list[Note] = []
    sustain = bool(timbre and float(timbre.get("release_s", 0) or 0) > 1.0)

    def bass_pitch(pc_, near=None):
        cands = [p for p in range(lo, hi + 1) if p % 12 == pc_]
        if not cands:
            cands = [lo + ((pc_ - lo) % 12)]
        ref = near if near is not None else (lo + hi) // 2 - 4
        return min(cands, key=lambda p: abs(p - ref))

    last = None
    for ci, tc in enumerate(chords):
        root = tc.chord.bass if tc.chord.bass is not None else tc.chord.root
        r = bass_pitch(root, last)
        fifth = bass_pitch((tc.chord.root + 7) % 12, r)
        t0, d = tc.start, tc.duration
        if kind in ("pedal", "drone"):
            r = bass_pitch(scale.root)
            out.append(Note(r, t0, d, velocity - 10))
        elif kind == "root":
            if sustain:
                out.append(Note(r, t0, d, velocity))
            else:
                t = t0
                while t < t0 + d - 1e-6:
                    out.append(Note(r, t, min(meter, t0 + d - t) * .95, velocity if metric_weight(t, meter) >= 1 else velocity - 12))
                    t += meter
        elif kind == "root_fifth":
            t, k = t0, 0
            while t < t0 + d - 1e-6:
                p = r if k % 2 == 0 else fifth
                out.append(Note(p, t, min(meter / 2, t0 + d - t) * .9, velocity - 6 * (k % 2)))
                t += meter / 2
                k += 1
        elif kind == "ostinato":
            cell = [0, 0, 7, 0, 3, 0, 7, 10] if 3 in [(p - tc.chord.root) % 12 for p in tc.chord.pcs] else [0, 0, 7, 0, 4, 0, 7, 11]
            t, k = t0, 0
            while t < t0 + d - 1e-6:
                p = r + cell[k % len(cell)] if scale.contains(r + cell[k % len(cell)]) else r
                out.append(Note(p, t, .45, velocity - (0 if k % 4 == 0 else 14)))
                t += .5
                k += 1
        elif kind == "arpeggiated":
            tones = sorted({bass_pitch(p, r) for p in tc.chord.pcs})
            pattern = tones + tones[-2:0:-1]
            t, k = t0, 0
            while t < t0 + d - 1e-6:
                out.append(Note(pattern[k % len(pattern)], t, .45, velocity - (0 if k % 4 == 0 else 10)))
                t += .5
                k += 1
        elif kind == "berlin_sequence":
            # 16th sequence: root, octave, fifth, minor 7th/6th — accent shifts every cycle (phasing feel)
            cell = [0, 12, 0, 7, 0, 12, 10, 7, 0, 12, 0, 3, 0, 12, 7, 5]
            t, k = t0, 0
            acc = 3 + (ci % 3)
            while t < t0 + d - 1e-6:
                iv = cell[k % len(cell)]
                p = scale.snap(r + iv) if not scale.contains(r + iv) else r + iv
                v = velocity if k % acc == 0 else velocity - 22
                out.append(Note(p, t, .2, v))
                t += .25
                k += 1
        elif kind == "synthwave":
            t, k = t0, 0
            while t < t0 + d - 1e-6:
                p = r + (12 if k % 4 == 3 else 0)
                out.append(Note(p, t, .42, velocity - (0 if k % 2 == 0 else 12)))
                t += .5
                k += 1
        elif kind == "modal_walk":
            nxt = chords[ci + 1] if ci + 1 < len(chords) else None
            target = bass_pitch(nxt.chord.root, r) if nxt else r
            beats = int(d)
            line = [r]
            for b in range(1, beats):
                cur = line[-1]
                if b == beats - 1 and nxt:
                    cand = scale.step(target, -1 if target > cur else 1)
                else:
                    cand = scale.step(cur, rng.choice((-1, 1, 2, -2)))
                line.append(max(lo, min(hi, cand)))
            for b, p in enumerate(line):
                out.append(Note(p, t0 + b, .9, velocity - (0 if b == 0 else 10)))
        else:
            raise KeyError(f"unknown bass kind '{kind}'. Known: {BASS_STYLES}")
        last = r
    if approach_next_section is not None and out:
        # chromatic/diatonic approach into the next section's root on the last beat
        tgt = bass_pitch(scale.root, out[-1].pitch)
        t = max(n.end for n in out) - 1
        out = [n for n in out if n.start < t - 1e-6] + [Note(scale.step(tgt, -1), t, .5, velocity - 8), Note(tgt - 1, t + .5, .5, velocity - 4)]
    return out


# =================================================================================== RHYTHM
GM_DRUMS = {"kick": 36, "snare": 38, "rim": 37, "clap": 39, "hat_closed": 42, "hat_pedal": 44, "hat_open": 46, "tom_low": 45,
            "tom_mid": 47, "tom_high": 50, "floor_tom": 41, "crash": 49, "ride": 51, "china": 52, "tambourine": 54,
            "cowbell": 56, "shaker": 70, "low_conga": 64, "high_conga": 63, "frame_drum": 45, "taiko": 41, "gong": 52}


def euclid(pulses: int, steps: int, rotate: int = 0) -> list[int]:
    """Bjorklund-equivalent even distribution."""
    if steps <= 0:
        return []
    pulses = max(0, min(pulses, steps))
    pat = [1 if (i * pulses) % steps < pulses else 0 for i in range(steps)]
    # shift so first hit is on step 0
    if 1 in pat:
        first = pat.index(1)
        pat = pat[first:] + pat[:first]
    rotate %= steps
    return pat[-rotate:] + pat[:-rotate] if rotate else pat


def _hit(out, drum_map, role, t, vel, dur=.1):
    note = drum_map.get(role)
    if note is None:
        return
    out.append(Note(int(note), round(t, 6), dur, int(max(1, min(127, vel))), 9))


def generate_rhythm(*, bars: int = 4, meter: int = 4, kind: str = "ritual", seed: int = 0, drum_map: dict | None = None,
                    density: float = .5, swing: float = 0.0, humanize: float = 0.0, ghost_notes: bool = True,
                    fill_last_bar: bool = True, accent_pattern: Sequence[int] | None = None, timbre: dict | None = None,
                    tempo_bpm: float = 90.0) -> dict:
    """kind: ritual | four_floor | halftime | cinematic | march | sequencer | polyrhythm | euclidean | sparse."""
    rng = random.Random(seed)
    dm = dict(GM_DRUMS)
    assumed = drum_map is None
    if drum_map:
        dm.update(drum_map)
    out: list[Note] = []
    total = bars * meter
    # timbre: long-decay drums (e.g. ritual toms with 3 s tails) need sparser patterns
    decay_beats = (float(timbre.get("release_s", 0)) * tempo_bpm / 60) if timbre else 0
    if decay_beats > 2:
        density *= .6
    for b in range(bars):
        t0 = b * meter
        last_bar = fill_last_bar and b == bars - 1 and bars > 1
        if kind == "ritual":
            pat = euclid(3 + round(density * 3), 8, rotate=b % 2)
            for i, h in enumerate(pat):
                if h:
                    _hit(out, dm, "frame_drum" if i % 4 else "taiko", t0 + i * meter / 8, 96 if i == 0 else 70 + rng.randint(-6, 6), .4)
            if ghost_notes:
                for i in range(meter * 2):
                    if rng.random() < .25 * density:
                        _hit(out, dm, "rim", t0 + i * .5 + .25, 30 + rng.randint(0, 12))
        elif kind == "four_floor":
            for i in range(meter):
                _hit(out, dm, "kick", t0 + i, 108 if i == 0 else 100)
                if i % 2 == 1:
                    _hit(out, dm, "snare", t0 + i, 104)
                for h in (0, .5):
                    _hit(out, dm, "hat_closed", t0 + i + h, 78 if h == 0 else 62)
                if ghost_notes and rng.random() < .3 * density:
                    _hit(out, dm, "snare", t0 + i + .75, 34)
        elif kind == "halftime":
            _hit(out, dm, "kick", t0, 108)
            _hit(out, dm, "snare", t0 + meter / 2, 104)
            if rng.random() < density:
                _hit(out, dm, "kick", t0 + meter / 2 + 1.5 if meter >= 4 else t0 + 1.5, 86)
            for i in range(meter * 2):
                _hit(out, dm, "hat_closed", t0 + i * .5, 66 if i % 2 else 76)
        elif kind == "cinematic":
            _hit(out, dm, "taiko", t0, 112)
            if meter >= 4:
                _hit(out, dm, "taiko", t0 + 2.5, 90)
                _hit(out, dm, "tom_low", t0 + 3, 84)
            if density > .5:
                for i in range(4):
                    _hit(out, dm, "tom_mid", t0 + 3 + i * .25, 60 + i * 10)
        elif kind == "march":
            for i in range(meter):
                _hit(out, dm, "kick" if i % 2 == 0 else "snare", t0 + i, 92 if i == 0 else 78)
                if density > .4:
                    _hit(out, dm, "snare", t0 + i + .75, 48)
        elif kind == "sequencer":
            pat = euclid(5 + round(density * 4), 16, rotate=b % 3)
            for i, h in enumerate(pat):
                if h:
                    _hit(out, dm, "hat_closed" if i % 4 else "kick", t0 + i * .25, 96 if i % 4 == 0 else 58 + rng.randint(-5, 5))
        elif kind == "polyrhythm":
            for i in range(3):
                _hit(out, dm, "low_conga", t0 + i * meter / 3, 88)
            for i in range(4):
                _hit(out, dm, "high_conga", t0 + i * meter / 4, 70)
        elif kind == "euclidean":
            for role, (k, n, rot) in {"kick": (3, 8, 0), "rim": (5, 16, 2), "shaker": (7, 12, 1)}.items():
                steps = euclid(k + round(density * 2) if role != "kick" else k, n, rot)
                for i, h in enumerate(steps):
                    if h:
                        _hit(out, dm, role, t0 + i * meter / n, 90 if role == "kick" else 60)
        elif kind == "sparse":
            _hit(out, dm, "taiko", t0, 100)
            if rng.random() < density:
                _hit(out, dm, "frame_drum", t0 + meter * .75, 70)
        else:
            raise KeyError(kind)
        if last_bar:
            out = [n for n in out if n.start < t0 + meter / 2 - 1e-6] + generate_fill(t0 + meter / 2, meter / 2, dm, rng, kind)
    # accents
    if accent_pattern:
        for n in out:
            step = int(round((n.start % meter) * 4))
            if step < len(accent_pattern) and accent_pattern[step]:
                n.velocity = min(127, n.velocity + 15)
    out = apply_groove(out, swing=swing, humanize=humanize, seed=seed)
    return {"notes": [n.as_dict() for n in out], "drum_map": {k: v for k, v in dm.items()},
            "drum_map_assumed_general_midi": assumed, "kind": kind, "bars": bars,
            "warning": "General MIDI note numbers assumed; verify against the loaded kit (rhythm_analyze_drum_mapping)." if assumed else None}


def generate_fill(start: float, length: float, dm: dict, rng: random.Random, kind: str = "ritual") -> list[Note]:
    out: list[Note] = []
    roles = ["tom_high", "tom_mid", "tom_low", "floor_tom"] if kind not in ("ritual", "sparse") else ["frame_drum", "tom_low", "taiko"]
    step = .25 if length <= 2 else .5
    n = int(length / step)
    for i in range(n):
        role = roles[min(len(roles) - 1, i * len(roles) // max(1, n))]
        _hit(out, dm, role, start + i * step, 70 + int(40 * i / max(1, n - 1)) + rng.randint(-4, 4))
    _hit(out, dm, "crash" if kind not in ("ritual", "sparse") else "gong", start + length, 110, .5)
    return [x for x in out if x.start < start + length + 1e-6]


def apply_groove(notes: list[Note], *, swing: float = 0.0, humanize: float = 0.0, seed: int = 0, grid: float = .5) -> list[Note]:
    """Swing delays every second subdivision by swing*grid/2; humanize jitters timing (beats) & velocity."""
    rng = random.Random(seed + 991)
    out = []
    for n in notes:
        s = n.start
        if swing > 0:
            pos = (s / (grid / 2))
            if abs(pos - round(pos)) < 1e-6 and int(round(pos)) % 2 == 1:
                s += swing * grid / 2 * .66
        if humanize > 0:
            s = max(0.0, s + rng.gauss(0, humanize * .02))
            v = int(max(1, min(127, n.velocity + rng.gauss(0, humanize * 8))))
        else:
            v = n.velocity
        out.append(Note(n.pitch, round(s, 6), n.duration, v, n.channel))
    return out


# ================================================================================ SEQUENCER
def arpeggiate(chords: Sequence[TimedChord], *, rate: float = .25, direction: str = "up", octaves: int = 1, gate: float = .8,
               velocity: int = 80, accent_every: int = 4, ratchet_prob: float = 0.0, seed: int = 0, register=(55, 84)) -> list[Note]:
    rng = random.Random(seed)
    out: list[Note] = []
    for tc in chords:
        base = sorted(tc.voicing) if tc.voicing else sorted(register[0] + ((p - register[0]) % 12) for p in tc.chord.pcs)
        tones = [p + 12 * o for o in range(octaves) for p in base if p + 12 * o <= register[1] + 12]
        if direction == "down":
            seq = tones[::-1]
        elif direction == "updown":
            seq = tones + tones[-2:0:-1]
        elif direction == "random":
            seq = tones[:]
        elif direction == "order":
            seq = base
        else:
            seq = tones
        t, k = tc.start, 0
        while t < tc.end - 1e-6:
            p = rng.choice(seq) if direction == "random" else seq[k % len(seq)]
            v = velocity + (12 if accent_every and k % accent_every == 0 else 0)
            if ratchet_prob and rng.random() < ratchet_prob:
                for r in range(2):
                    out.append(Note(p, t + r * rate / 2, rate / 2 * gate, v - 10 * r))
            else:
                out.append(Note(p, t, rate * gate, v))
            t += rate
            k += 1
    return out


def sequence(scale: Scale, *, steps: int = 16, rate: float = .25, bars: int = 4, meter: int = 4, seed: int = 0,
             pattern: Sequence[int | None] | None = None, octave_base: int = 48, probability: float = 1.0,
             gate: float = .7, accents: Sequence[int] | None = None, ratchet_prob: float = 0.0, octave_jump_prob: float = 0.0,
             direction: str = "forward", mutation: float = 0.0, evolve_every_cycles: int = 1, density: float = 1.0) -> dict:
    """Step sequencer over scale degrees with probability, ratchets, octave jumps and gradual mutation."""
    rng = random.Random(seed)
    if pattern is None:
        pattern = [rng.choice([0, 0, 2, 4, 6, 7, 3, 1]) for _ in range(steps)]
    pat = list(pattern)
    total = bars * meter
    out: list[Note] = []
    t, i, cycle = 0.0, 0, 0
    history = []
    while t < total - 1e-6:
        idx = i % len(pat)
        if direction == "reverse":
            idx = len(pat) - 1 - idx
        elif direction == "pingpong":
            period = 2 * len(pat) - 2 if len(pat) > 1 else 1
            j = i % period
            idx = j if j < len(pat) else period - j
        elif direction == "random":
            idx = rng.randrange(len(pat))
        deg = pat[idx]
        play = deg is not None and rng.random() < probability * density
        if play:
            p = scale.degree_pitch(int(deg), octave_base + 6)
            if p < octave_base:
                p += 12
            if octave_jump_prob and rng.random() < octave_jump_prob:
                p += 12
            v = 96 if accents and accents[idx % len(accents)] else 70
            if ratchet_prob and rng.random() < ratchet_prob:
                for r in range(3):
                    out.append(Note(p, t + r * rate / 3, rate / 3 * gate, v - 8 * r))
            else:
                out.append(Note(p, round(t, 6), rate * gate, v))
        t += rate
        i += 1
        if i % len(pat) == 0:
            cycle += 1
            if mutation > 0 and cycle % max(1, evolve_every_cycles) == 0:
                k = rng.randrange(len(pat))
                old = pat[k]
                if rng.random() < mutation:
                    pat[k] = None if old is not None and rng.random() < .2 else rng.choice([0, 1, 2, 3, 4, 5, 6, 7])
                    history.append({"cycle": cycle, "step": k, "from": old, "to": pat[k]})
    return {"notes": [n.as_dict() for n in out], "final_pattern": pat, "mutations": history, "seed": seed}


def polymetric_sequence(scale: Scale, layers: Sequence[dict], *, bars: int = 4, meter: int = 4, seed: int = 0) -> dict:
    """Layers with different lengths (e.g. 16, 12, 7 steps) phase against each other."""
    out = []
    info = []
    for li, layer in enumerate(layers):
        res = sequence(scale, steps=layer.get("steps", 16), rate=layer.get("rate", .25), bars=bars, meter=meter,
                       seed=seed + li, pattern=layer.get("pattern"), octave_base=layer.get("octave_base", 48 + 12 * li),
                       probability=layer.get("probability", 1.0), gate=layer.get("gate", .7), mutation=layer.get("mutation", 0.0))
        for n in res["notes"]:
            n["channel"] = li
        out.append(res["notes"])
        info.append({"layer": li, "steps": layer.get("steps", 16), "realigns_after_beats": layer.get("steps", 16) * layer.get("rate", .25)})
    import math
    lcm = 1.0
    for x in info:
        a, b = int(round(lcm * 1000)), int(round(x["realigns_after_beats"] * 1000))
        lcm = a * b // math.gcd(a, b) / 1000
    return {"layers": out, "info": info, "full_cycle_beats": lcm}
