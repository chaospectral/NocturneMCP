"""Faults that levels do not show, measured on exported audio: distortion made inside an instrument, notes that are struck anew, resonances that stay on one frequency.

From the work on a song (2026-12-25). No track came near 0 dB and still the listener heard overload: the distortion sat in effects and layers inside the synthesizers. It showed as noise
between the partials. Thresholds are working values; sounds that are noisy by nature (drums, choirs, grains, breath) are not faulty."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np
from scipy import signal

from .analysis import load, true_peak
from .stems import _db, find

NOISE_BANDS = [(60, 150), (150, 300), (300, 700), (700, 1500), (1500, 4000)]
CHANGE = 3.0      # dB that count as a change between two exports
STRUCK = 6.0      # dB of dip before a note, or of rise within 80 ms after it
CORNER = 5e-4     # of the peak: a step that large right beside equal samples is a cut, not a round top
RESONANCE = 4.0   # dB above the lowest place of the octave below


def flat_tops(x: np.ndarray, sr: int) -> list[float]:
    """Seconds with three or more equal neighbouring samples near the maximum, entered or left with a corner: the mark of clipping, at any level. The round top of a slow wave can have equal samples too,
    but the steps towards it get smaller and smaller; it is not counted."""
    peak = np.abs(x).max()
    if peak < 1e-4:
        return []
    out: set[float] = set()
    long = 6 if peak > .01 else 64  # so many equal samples are no accident; in a very quiet file rounding alone makes some
    for v in x.T:
        d = np.abs(np.diff(v))
        k = (np.abs(v[:-1]) > .7 * peak) & (d < 1e-7)
        if not k.any():
            continue
        edge = np.diff(np.r_[0, k.astype(np.int8), 0])
        for a, z in zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)):  # steps a..z-1 are zero
            if z - a >= 2 and (z - a >= long or d[max(0, a - 2):a].max(initial=0) > CORNER * peak or d[z:z + 2].max(initial=0) > CORNER * peak):
                out.add(round(float(a) / sr, 2))
    return sorted(out)


def noise_between(x: np.ndarray, sr: int, most: int = 12) -> dict[str, float | None]:
    """How deep the valleys between the partials are, per band, in dB (median against mean of the spectrum, 5 s windows): near 0 = noise, -20 and less = clean lines. Independent of the level."""
    y = x.mean(1) if x.ndim > 1 else x
    n = 5 * sr
    k = len(y) // n
    if not k:
        return {}
    seg = y[:k * n].reshape(k, n)
    e = (seg ** 2).mean(1)
    use = [i for i in range(k) if e[i] > max(1e-7, e.max() / 1000)]
    use = use[::max(1, -(-len(use) // most))]
    if not use:
        return {}
    p = np.abs(np.fft.rfft(seg[use] * np.hanning(n), axis=1)) ** 2
    f = np.fft.rfftfreq(n, 1 / sr)
    total = p[:, (f >= 30)].sum()
    out: dict[str, float | None] = {}
    for a, b in NOISE_BANDS:
        q = p[:, (f >= a) & (f < b)]
        out[f"{a}-{b}"] = round(float(np.mean(_db(np.median(q, 1) / (q.mean(1) + 1e-30)))), 1) if q.sum() > total * 1e-4 else None  # a band without sound says nothing
    return out


DRIVE_BANDS = [(40, 150), (150, 400), (400, 1000), (1000, 3000)]


def added(inputs: Sequence[np.ndarray], out: np.ndarray, sr: int) -> dict[str, float | None]:
    """What a chain of effects adds that no fader and no equaliser could: the part of its output that is no linear mix of its inputs, in dB of the output, per band. For every line of the spectrum the best mix of the
    inputs is fitted over time and taken away; the rest is distortion, modulation, or reverb longer than a window (about 0.1 s)."""
    n = 2 ** round(np.log2(sr * .085))
    w = np.hanning(n)

    def lines(x: np.ndarray) -> np.ndarray:
        y = x.mean(1) if x.ndim > 1 else x
        return np.stack([np.fft.rfft(y[i:i + n] * w) for i in range(0, len(y) - n, n // 2)])
    m = min(len(out), *(len(i) for i in inputs))
    k = len(inputs)
    if (m - n) // (n // 2) < 8 * k + 8:
        raise ValueError("too short: a second and more for every input is needed")
    a, b = np.stack([lines(i[:m]) for i in inputs], 2), lines(out[:m])
    f = np.fft.rfftfreq(n, 1 / sr)
    use = np.flatnonzero((f >= DRIVE_BANDS[0][0]) & (f < DRIVE_BANDS[-1][1]))
    rest, whole = np.zeros(len(f)), (np.abs(b) ** 2).sum(0)
    for i in use:
        c, *_ = np.linalg.lstsq(a[:, i], b[:, i], rcond=None)
        rest[i] = (np.abs(b[:, i] - a[:, i] @ c) ** 2).sum() * len(b) / (len(b) - k)
    total = whole[use].sum()
    r: dict[str, float | None] = {"all": round(float(_db(rest[use].sum() / total)), 1) if total > 1e-9 else None}
    for lo, hi in DRIVE_BANDS:
        q = (f >= lo) & (f < hi)
        r[f"{lo}-{hi}"] = round(float(_db(rest[q].sum() / whole[q].sum())), 1) if whole[q].sum() > max(total * 1e-4, 1e-9) else None
    return r


def _true_peak(x: np.ndarray, sr: int) -> float:
    """Only around the loudest seconds: oversampling a whole song takes gigabytes."""
    a = np.abs(x).max(1)
    top = sorted(range(0, len(a), sr), key=lambda i: -a[i:i + sr].max())[:30]
    return max(true_peak(x[max(0, i - 200):i + sr + 200]) for i in top)


def _row(x: np.ndarray, sr: int) -> dict:
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if peak < 1e-4:
        return {"silent": True}
    flat = flat_tops(x, sr)
    return {"peak_db": round(float(_db(peak ** 2)), 1), "true_peak_db": round(float(_true_peak(x, sr)), 1), "rms_db": round(float(_db((x ** 2).mean())), 1), "samples_at_0_db": int((np.abs(x).max(1) >= .999).sum()),
            "flat_tops": len(flat), "flat_tops_s": flat[:10], "noise_between_partials_db": noise_between(x, sr)}


def _files(folder: Path) -> dict[str, Path]:
    tracks, master = find(folder)
    return {**tracks, **({"Stereo Out": master} if master else {})}


def overload(folder: Path, before: Path | None = None) -> dict:
    """One export with 'Multiple', and if wanted an earlier one of the same bars to compare with."""
    rows, problems = {}, []
    old = _files(before) if before else {}
    for name, f in _files(folder).items():
        x, sr = load(f)
        r = rows[name] = _row(x, sr)
        if r.get("silent"):
            continue
        if r["samples_at_0_db"] or r["true_peak_db"] > -.1:
            problems.append(f"'{name}' reaches {r['true_peak_db']} dB: lower it before the effects")
        if r["flat_tops"]:
            problems.append(f"'{name}' has flat tops at {r['flat_tops_s'][:5]} s: something clips")
        if name in old:
            y, sr2 = load(old[name])
            if sr2 != sr or abs(len(y) - len(x)) > sr:
                raise ValueError(f"'{name}': the two exports differ in length or sample rate, export the same bars")
            b = _row(y, sr2)
            if b.get("silent"):
                continue
            q, p = r["noise_between_partials_db"], b["noise_between_partials_db"]
            d = {k: round(q[k] - p[k], 1) for k in q if q[k] is not None and p.get(k) is not None}
            r["change_db"] = {"rms": round(r["rms_db"] - b["rms_db"], 1), "noise": d}
            r["verdict"] = "dirtier" if any(v >= CHANGE for v in d.values()) and not any(v <= -CHANGE for v in d.values()) else "cleaner" if any(v <= -CHANGE for v in d.values()) and not any(v >= CHANGE for v in d.values()) else "mixed" if any(abs(v) >= CHANGE for v in d.values()) else "same"
    worst = {n: max(v) for n, r in rows.items() if (v := [q for q in (r.get("noise_between_partials_db") or {}).values() if q is not None])}
    return {"tracks": rows, "noisiest_first": sorted(worst, key=lambda n: -worst[n]), "problems": problems}


def _cut(notes: Sequence[tuple[float, float, float]], length: float) -> list[tuple[float, float, float]]:
    """(pitch, start, end) in seconds, whole notes inside the audio"""
    use = sorted((n for n in notes if n[1] >= -1e-6 and n[2] <= length + 1e-6), key=lambda n: n[1])
    if not use:
        raise ValueError("no note lies within this audio: is from_bar the bar where the export begins?")
    return use


def attacks(x: np.ndarray, sr: int, notes: Sequence[tuple[float, float, float]]) -> dict:
    """notes: (pitch, start_s, end_s). How far the level falls before each written note and how fast it rises after it."""
    y = x.mean(1) if x.ndim > 1 else x
    if np.abs(y).max() < 1e-4:
        raise ValueError("the audio is silent")
    use = _cut(notes, len(y) / sr)
    b = signal.sosfiltfilt(signal.butter(2, (150, min(5000, sr * .45)), "bandpass", fs=sr, output="sos"), y)
    w, step = int(.03 * sr), sr // 100
    e = _db(np.convolve(b ** 2, np.ones(w) / w, "same")[::step] + 1e-9)
    rows = []
    for p, s, z in use:
        i = round(s * 100)
        a = e[i - 15:i + 60]
        if i < 30 or len(a) < 60:
            continue
        k = int(a[:35].argmin())
        rows.append({"s": round(s, 2), "pitch": p, "dip_db": round(float(max(0.0, e[i - 30:i - 10].mean() - a[k])), 1), "rise_db_80ms": round(float(max(a[j + 8] - a[j] for j in range(k, len(a) - 8))), 1)})
    if not rows:
        raise ValueError("no note begins later than .3 s in this audio")
    dip, rise = (float(np.median([r[k] for r in rows])) for k in ("dip_db", "rise_db_80ms"))
    hard = sum(r["rise_db_80ms"] > STRUCK for r in rows)
    legato = dip < 3 and rise < 4
    problems = []
    if dip > STRUCK:
        problems.append(f"the sound falls by {dip:.0f} dB before a note and comes back: every note starts the voice anew. A longer attack will not help; for legato hold the phrase and move the pitch (mpe_melody)")
    elif rise > STRUCK:
        problems.append("the notes begin hard: longer attack of amplifier and filter, less overshoot (higher sustain)")
    return {"notes_measured": len(rows), "median_dip_db": round(dip, 1), "median_rise_db_80ms": round(rise, 1), "struck_notes": hard, "legato": legato, "hardest": sorted(rows, key=lambda r: -r["rise_db_80ms"])[:8], "problems": problems}


def resonances(x: np.ndarray, sr: int, notes: Sequence[tuple[float, float, float]], tail: float = 2.5) -> dict:
    """Places in the spectrum that stay loud whatever note is played. Only partials that no other sounding note (or its reverb, `tail` s) shares are used: shared ones look like a resonance."""
    y = x.mean(1) if x.ndim > 1 else x
    use = _cut(notes, len(y) / sr)
    size, top = 2 ** 17 if sr > 30000 else 2 ** 16, min(6300.0, sr * .45)
    hz = lambda p: 440 * 2 ** ((p - 69) / 12)  # noqa: E731
    f = np.fft.rfftfreq(size, 1 / sr)
    pts = []
    for i, (p, s, z) in enumerate(use):
        a, b = s + .35, min(z, s + 2.5)
        q = y[int(a * sr):int(b * sr)]
        if b - a < .4 or (q ** 2).mean() < 1e-7:
            continue
        w = np.abs(np.fft.rfft(q * np.hanning(len(q)), size)) ** 2 / len(q) ** 2
        others = [hz(o) for o, t, u in use if o != p and t < b and u + tail > a]
        for k in range(1, int(top / hz(p)) + 1):
            g = k * hz(p)
            if any((m := round(g / o)) > 0 and abs(g - m * o) < max(9.0, g * .014) for o in others):
                continue
            pts.append((g, float(_db(w[(f > g * .988) & (f < g * 1.012)].sum())), i))
    if len({p[2] for p in pts}) < 4:
        raise ValueError("at least four notes longer than .75 s, with partials of their own, are needed")
    lx, lv, idx = np.log2([p[0] for p in pts]), np.array([p[1] for p in pts]), np.array([p[2] for p in pts])
    c = np.arange(max(np.log2(200), lx.min()), np.log2(top), 1 / 6)
    near = np.exp(-((lx[None, :] - c[:, None]) / .1) ** 2) + 1e-9
    off = np.zeros(idx.max() + 1)
    for _ in range(30):  # level of a note + one curve for all notes
        cur = near @ (lv - off[idx]) / near.sum(1)
        e = lv - off[idx] - np.interp(lx, c, cur)
        for i in np.unique(idx):
            off[i] += np.median(e[idx == i])
    seen = np.array([len({idx[j] for j in np.flatnonzero(np.abs(lx - u) < .1)}) for u in c])
    rest = cur - np.polyval(np.polyfit(c, cur, 2), c)
    over = np.array([rest[i] - rest[max(0, i - 6):i + 1].min() for i in range(len(c))])
    found = []
    for i in np.argsort(-over):
        if over[i] >= RESONANCE and seen[i] >= 3 and rest[i] > 0 and all(abs(c[i] - np.log2(r["hz"])) > .8 for r in found):
            found.append({"hz": round(2 ** c[i]), "above_surroundings_db": round(float(over[i]), 1), "notes": int(seen[i])})
    return {"partials_used": len(pts), "curve_db": {round(2 ** u): round(float(v - cur.max()), 1) for u, v in zip(c, cur)}, "resonances": found,
            "problems": [f"around {r['hz']} Hz every note is {r['above_surroundings_db']} dB too strong: look for filter resonance, an EQ cut beside it, a chorus with a fixed delay, or cut there" for r in found]}
