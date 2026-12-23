"""Counterpoint Engine.

A counter-line is searched with a beam over (onset, pitch) states. Scores combine:
  * vertical consonance against everything sounding (melody AND the counter-line's own release tail),
    with style-dependent dissonance tolerance, preparation/resolution of strong-beat dissonances;
  * motion type vs the melody (contrary/oblique rewarded, parallel perfects penalised unless allowed);
  * melodic quality (steps, leap recovery, range, repetition);
  * readability of the main melody: registral separation, no crossing, reduced activity where the
    melody moves (rhythmic independence), and a masking penalty driven by TimbreProfiles (spectral
    overlap, attack, release) when both instruments occupy the same band.
Variants are returned with a metric breakdown so the client can choose with reasons.
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Sequence

from ..theory.analysis import metric_weight
from ..theory.core import ROUGHNESS, Note, Scale, TimedChord, notes_from, sounding_at
from .styles import StyleProfile, get_style

ROLES = ["atmospheric_slow", "active", "ostinato", "pedal", "imitation", "canon", "question_answer", "rhythmic_independent"]


@dataclass
class TimbreHint:
    attack_s: float = 0.0
    release_s: float = 0.3
    spectral_centroid_hz: float = 1500.0
    spectral_density: float = .5  # 0..1
    low_hz: float = 80.0
    high_hz: float = 8000.0

    @staticmethod
    def from_any(d) -> "TimbreHint":
        if d is None:
            return TimbreHint()
        if isinstance(d, TimbreHint):
            return d
        return TimbreHint(float(d.get("attack_s", 0) or 0), float(d.get("release_s", .3) or .3),
                          float(d.get("spectral_centroid_hz", 1500) or 1500), float(d.get("spectral_density", .5) or .5),
                          float(d.get("band_low_hz", d.get("low_hz", 80)) or 80), float(d.get("band_high_hz", d.get("high_hz", 8000)) or 8000))


def spectral_overlap(a: TimbreHint, b: TimbreHint) -> float:
    """0..1 overlap of the instruments' main bands (log-frequency)."""
    import math
    lo, hi = max(a.low_hz, b.low_hz), min(a.high_hz, b.high_hz)
    if hi <= lo:
        return 0.0
    span = lambda l, h: math.log2(max(h, l + 1) / max(l, 1))
    ov = span(lo, hi) / max(1e-6, min(span(a.low_hz, a.high_hz), span(b.low_hz, b.high_hz)))
    cdist = abs(math.log2(a.spectral_centroid_hz / b.spectral_centroid_hz))
    return max(0.0, min(1.0, ov * (1 - min(1.0, cdist / 3))))


def _onset_grid(mel: list[Note], total: float, meter: int, role: str, rng: random.Random, min_dur: float,
                density: float) -> list[tuple[float, float]]:
    """Rhythm for the counter line: complementary to the melody's onsets."""
    if role in ("atmospheric_slow", "pedal"):
        unit = max(meter, min_dur)
        if role == "pedal":
            unit = max(unit, meter * 2)
        out, t = [], 0.0
        while t < total - 1e-6:
            d = min(unit * rng.choice((1, 1, 2)) if role != "pedal" else unit, total - t)
            out.append((t, d))
            t += d
        return out
    if role == "ostinato":
        cell = [1.0, .5, .5, 1.0, 1.0] if meter == 4 else [1.0] * meter
        out, t, i = [], 0.0, 0
        while t < total - 1e-6:
            d = max(min_dur, cell[i % len(cell)])
            out.append((t, min(d, total - t)))
            t += d
            i += 1
        return out
    mel_onsets = {round(n.start, 4) for n in mel}
    step = .5 if density >= .8 else 1.0
    import math as _m
    step = max(step, _m.ceil(min_dur * 2 - 1e-9) / 2)
    out, t = [], 0.0
    while t < total - 1e-6:
        moving = round(t, 4) in mel_onsets
        sustained = any(n.start < t - 1e-6 and n.end > t + step - 1e-6 for n in mel)
        if role == "rhythmic_independent":
            take = sustained or (not moving and rng.random() < .5) or metric_weight(t, meter) >= 1
        else:
            take = metric_weight(t, meter) >= .6 or sustained
            if moving and metric_weight(t, meter) < .8 and rng.random() < .6:
                take = False
        if take:
            out.append(t)
        t += step
    if not out or out[0] > 0:
        out = [0.0] + list(out)
    res = []
    for i, s in enumerate(out):
        e = out[i + 1] if i + 1 < len(out) else total
        res.append((s, max(min_dur, e - s) if e - s >= min_dur else e - s))
    return [(s, d) for s, d in res if d > 1e-6]


def _vertical_cost(p: int, others: Sequence[int], tol: float, strong: bool) -> float:
    c = 0.0
    for q in others:
        ic = abs(p - q) % 12
        r = ROUGHNESS[ic]
        if ic in (0,) and p != q:
            r = .15  # octave doubling of melody is weak voice independence
        if p == q:
            r = .6  # unison with melody
        c += r * (1.4 if strong else .7) * (1.0 - .75 * tol)
    return c


def generate_counterpoint(melody: Sequence, scale: Scale, *, chords: Sequence[TimedChord] | None = None, meter: int = 4,
                          style: str | StyleProfile = "dark_ambient", role: str = "atmospheric_slow", position: str = "below",
                          register: tuple[int, int] | None = None, variants: int = 3, seed: int = 0, beam: int = 40,
                          melody_timbre=None, counter_timbre=None, tempo_bpm: float = 80.0, imitation_delay: float | None = None,
                          imitation_steps: int = -2) -> dict:
    st = get_style(style) if isinstance(style, str) else style
    mel = notes_from(melody)
    if not mel:
        raise ValueError("melody is empty")
    total = max(n.end for n in mel)
    mt, ct = TimbreHint.from_any(melody_timbre), TimbreHint.from_any(counter_timbre)
    overlap = spectral_overlap(mt, ct)
    beat_s = 60.0 / tempo_bpm
    import math as _m
    min_dur = max(.25, _m.ceil(ct.attack_s / beat_s * 1.2 * 4 - 1e-9) / 4)  # never shorter than the attack can speak (1/16 grid)
    release_beats = ct.release_s / beat_s
    m_lo, m_hi = min(n.pitch for n in mel), max(n.pitch for n in mel)
    if register is None:
        if position == "below":
            register = (max(36, m_lo - 19), max(40, m_lo - 2))
        else:
            register = (min(m_hi + 2, 96), min(m_hi + 19, 100))
    lo, hi = register
    cands_all = scale.pitches(lo, hi)
    if role in ("imitation", "canon"):
        delay = imitation_delay or float(meter)
        return _imitation(mel, scale, st, delay, imitation_steps, lo, hi, meter, total, variants)
    results = []
    prev_paths: list[list[int]] = []
    for v in range(variants):
        rng = random.Random(seed * 1000 + v)
        grid = _onset_grid(mel, total, meter, role, rng, min_dur, st.rhythmic_density)
        beams: list[tuple[float, list[int]]] = [(0.0, [])]
        for i, (t, d) in enumerate(grid):
            strong = metric_weight(t, meter) >= .8
            mel_now = [n.pitch for n in mel if n.start < t + d and n.end > t]
            mel_at = [n.pitch for n in sounding_at(mel, t)]
            tc = None
            if chords:
                tc = next((c for c in chords if c.start <= t < c.end), chords[-1])
            if role == "pedal":
                pool = [p for p in cands_all if p % 12 in (scale.root, (scale.root + 7) % 12)] or cands_all
            else:
                pool = cands_all
            nxt = []
            for sc, path in beams:
                prev = path[-1] if path else None
                prev2 = path[-2] if len(path) > 1 else None
                for p in pool:
                    s = 0.0
                    # vertical against melody (whole duration, onset weighted)
                    s -= _vertical_cost(p, mel_at, st.dissonance, strong) * 1.2
                    s -= _vertical_cost(p, [q for q in mel_now if q not in mel_at], st.dissonance, False) * .5
                    # own release tail: previous note still ringing
                    if prev is not None and release_beats > .5 and p != prev:
                        s -= ROUGHNESS[abs(p - prev) % 12] * min(1.0, release_beats / 4) * .6
                    # chord membership
                    if tc is not None:
                        if p % 12 in tc.chord.pcs:
                            s += .6 if strong else .25
                        elif strong:
                            s -= .3
                    # melodic quality
                    if prev is not None:
                        iv = abs(p - prev)
                        if iv == 0:
                            s += .2 if role in ("atmospheric_slow", "pedal") else -.35
                        elif iv <= 2:
                            s += .35
                        elif iv <= 4:
                            s += .15
                        elif iv <= 7:
                            s -= .15
                        elif iv <= 12:
                            s -= .5
                        else:
                            s -= 2.0
                        if prev2 is not None and abs(prev - prev2) > 4 and (p - prev) * (prev - prev2) > 0:
                            s -= .45  # unrecovered leap
                        # motion vs melody
                        mprev = [n.pitch for n in sounding_at(mel, grid[i - 1][0])] if i else []
                        if mprev and mel_at:
                            dm = mel_at[-1] - mprev[-1]
                            dc = p - prev
                            if dm == 0 or dc == 0:
                                s += .2  # oblique
                            elif dm * dc < 0:
                                s += .35  # contrary
                            else:
                                ia, ib = abs(prev - mprev[-1]) % 12, abs(p - mel_at[-1]) % 12
                                if ia == ib and ia in (0, 7) and not st.allow_parallel_fifths:
                                    s -= 1.5
                                elif ia == ib and ia in (0, 7):
                                    s -= .3
                                else:
                                    s -= .05
                        # dissonance resolution: a strong-beat dissonance must resolve by step down
                        if mel_now and grid and i:
                            was_diss = any(ROUGHNESS[abs(prev - q) % 12] > .5 for q in [n.pitch for n in sounding_at(mel, grid[i - 1][0])])
                            if was_diss and not (0 < prev - p <= 2):
                                s -= .4 * (1 - st.dissonance)
                    # readability / masking
                    if mel_at:
                        sep = min(abs(p - q) for q in mel_at)
                        crossed = (position == "below" and p > min(mel_at)) or (position == "above" and p < max(mel_at))
                        if crossed:
                            s -= 1.2
                        if sep < 3:
                            s -= .6
                        if sep < 8:
                            s -= .7 * overlap * (1 + ct.spectral_density)
                    # variety vs previous variants
                    for pp in prev_paths:
                        if i < len(pp) and pp[i] == p:
                            s -= .25
                    s += rng.gauss(0, .05)
                    nxt.append((sc + s, path + [p]))
            nxt.sort(key=lambda x: x[0], reverse=True)
            beams = nxt[:beam]
        score, path = beams[0]
        prev_paths.append(path)
        notes = [Note(p, t, d, int(58 + 14 * metric_weight(t, meter)), 0) for p, (t, d) in zip(path, grid)]
        metrics = check_counterpoint(mel, notes, meter, st.allow_parallel_fifths, position)
        metrics["spectral_overlap"] = round(overlap, 3)
        metrics["masking_risk"] = round(overlap * metrics["close_spacing_ratio"], 3)
        results.append({"variant": v, "score": round(score, 3), "role": role, "position": position,
                        "notes": [n.as_dict() for n in notes], "metrics": metrics})
    results.sort(key=lambda r: r["score"], reverse=True)
    return {"scale": scale.name(), "style": st.name, "register": [lo, hi], "min_note_beats": round(min_dur, 3),
            "timbre_constraints": {"counter_attack_s": ct.attack_s, "counter_release_s": ct.release_s, "spectral_overlap": round(overlap, 3)},
            "variants": results}


def _imitation(mel, scale, st, delay, steps, lo, hi, meter, total, variants):
    from .melody import transpose_diatonic
    out = []
    for v in range(variants):
        st_steps = steps - v  # each variant imitates at a different interval
        moved = transpose_diatonic(mel, scale, st_steps)
        notes = []
        for n in moved:
            s = n.start + delay
            if s >= total - 1e-6:
                continue
            p = n.pitch
            while p > hi:
                p -= 12
            while p < lo:
                p += 12
            # repair harsh strong-beat clashes by stepping to the nearest consonant scale tone
            mel_at = [m.pitch for m in sounding_at(mel, s)]
            if mel_at and metric_weight(s, meter) >= .8 and any(ROUGHNESS[abs(p - q) % 12] > .6 for q in mel_at):
                alts = [scale.step(p, k) for k in (-1, 1, -2, 2)]
                good = [a for a in alts if all(ROUGHNESS[abs(a - q) % 12] <= .3 for q in mel_at)]
                if good:
                    p = good[0]
            notes.append(Note(p, s, min(n.duration, total - s), max(40, n.velocity - 8)))
        metrics = check_counterpoint(mel, notes, meter, st.allow_parallel_fifths, "below")
        out.append({"variant": v, "score": round(-metrics["strong_beat_dissonance_ratio"] * 3 - metrics["parallel_perfects"] * .5, 3),
                    "role": "imitation", "imitation_interval_steps": st_steps, "delay_beats": delay,
                    "notes": [n.as_dict() for n in notes], "metrics": metrics})
    out.sort(key=lambda r: r["score"], reverse=True)
    return {"scale": scale.name(), "style": st.name, "register": [lo, hi], "variants": out}


def check_counterpoint(upper: Sequence, lower: Sequence, meter: int = 4, allow_parallels: bool = False,
                       position: str = "below") -> dict:
    """Two-voice analysis; `lower` is the counter-line when position='below'."""
    mel, cp = notes_from(upper), notes_from(lower)
    onsets = sorted({round(n.start, 6) for n in mel + cp})
    pairs = []
    for t in onsets:
        a = sounding_at(mel, t)
        b = sounding_at(cp, t)
        if a and b:
            pairs.append((t, a[-1].pitch, b[0].pitch))
    par, diss_strong, strong_n, crossings, close, motions = 0, 0, 0, 0, 0, {"contrary": 0, "oblique": 0, "similar": 0, "parallel": 0}
    issues = []
    for (t0, a0, b0), (t1, a1, b1) in zip(pairs, pairs[1:]):
        da, db = a1 - a0, b1 - b0
        if da == 0 and db == 0:
            continue
        if da == 0 or db == 0:
            motions["oblique"] += 1
        elif da * db < 0:
            motions["contrary"] += 1
        else:
            i0, i1 = abs(a0 - b0) % 12, abs(a1 - b1) % 12
            if i0 == i1:
                motions["parallel"] += 1
                if i1 in (0, 7):
                    par += 1
                    if not allow_parallels:
                        issues.append({"at": t1, "type": "parallel_" + ("octaves" if i1 == 0 else "fifths")})
            else:
                motions["similar"] += 1
    for t, a, b in pairs:
        if metric_weight(t, meter) >= .8:
            strong_n += 1
            if ROUGHNESS[abs(a - b) % 12] > .5:
                diss_strong += 1
        if (position == "below" and b > a) or (position == "above" and b < a):
            crossings += 1
            issues.append({"at": t, "type": "voice_crossing"})
        if abs(a - b) < 5:
            close += 1
    mel_on = {round(n.start, 4) for n in mel}
    cp_on = [round(n.start, 4) for n in cp]
    indep = sum(1 for o in cp_on if o not in mel_on) / max(1, len(cp_on))
    return {"pairs": len(pairs), "motion": motions, "parallel_perfects": par, "voice_crossings": crossings,
            "strong_beat_dissonance_ratio": round(diss_strong / max(1, strong_n), 3), "close_spacing_ratio": round(close / max(1, len(pairs)), 3),
            "rhythmic_independence": round(indep, 3), "issues": issues[:40]}
