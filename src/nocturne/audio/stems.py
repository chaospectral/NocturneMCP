"""Checks on audio exported from Cubase, track by track: cancelling lows, stereo per band, dynamics, movement inside held sounds, clicks, silence.

They come from the work on a finished song (2026-12-24): meters and notes looked right there while bass and drone cancelled each other, a pad stood still for eight bars
and the master lost its peaks. Everything is measured on the files; thresholds are working values, not a verdict on taste."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path

import numpy as np
from scipy import signal

from .analysis import load, loudness, true_peak

LOW = (30.0, 130.0)
BANDS = [(40, 120), (120, 350), (350, 700), (700, 1400), (1400, 4000), (4000, 12000)]
MASTER = {"stereo out", "main out", "master", "stereo output"}
FLOOR = 1e-6  # mean square of a low band that counts as sounding (-60 dB)


def _db(v) -> np.ndarray:
    return 10 * np.log10(np.asarray(v, dtype=float) + 1e-15)


def find(folder: Path) -> tuple[dict[str, Path], Path | None]:
    """Files of an export with 'Multiple': '<name> - <nr> - <channel>.wav' or '<channel>.wav'. Returns (tracks, master)."""
    tracks: dict[str, Path] = {}
    master = None
    for f in sorted(folder.glob("*.wav")):
        name = f.stem.split(" - ")[-1].strip()
        if name.lower() in MASTER:
            if master:
                raise ValueError(f"two files of the main output in {folder}: {master.name}, {f.name}")
            master = f
        elif name in tracks:
            raise ValueError(f"two files for '{name}' in {folder}: {tracks[name].name}, {f.name}. Use one folder per export")
        else:
            tracks[name] = f
    if not tracks and not master:
        raise ValueError(f"no .wav files in {folder}")
    return tracks, master


def low_part(x: np.ndarray, sr: int) -> tuple[np.ndarray, int]:
    """Mono between 30 and 130 Hz, decimated: small enough to keep all tracks at once."""
    sos = signal.butter(4, LOW, "band", fs=sr, output="sos")
    k = max(1, sr // 3000)
    return signal.sosfiltfilt(sos, x.mean(1) if x.ndim > 1 else x)[::k], sr // k


def cancelling(low: dict[str, np.ndarray], sr: int, step_s: float) -> list[dict]:
    """Energy of the sum against the sum of the energies, per window in which both tracks are about as loud (within 12 dB): 0 = no relation, -3 = half the energy is lost."""
    n = max(64, round(step_s * sr))
    out = []
    for a, b in combinations(low, 2):
        x, y = low[a], low[b]
        m = min(x.size, y.size) // n * n
        if not m:
            continue
        x, y = x[:m].reshape(-1, n), y[:m].reshape(-1, n)
        ex, ey = (x ** 2).mean(1), (y ** 2).mean(1)
        on = (np.minimum(ex, ey) > FLOOR) & (np.abs(_db(ex) - _db(ey)) < 12)
        if on.sum() < 8:
            continue
        v = _db(((x + y)[on] ** 2).mean(1)) - _db(ex[on] + ey[on])
        share = float((v < -2).mean())
        out.append({"a": a, "b": b, "windows": int(on.sum()), "median_db": round(float(np.median(v)), 1), "worst_tenth_db": round(float(np.percentile(v, 10)), 1), "share_below_-2_db": round(share, 2),
                    "conflict": bool(np.median(v) < -1.5 or share > .33)})
    return sorted(out, key=lambda r: r["median_db"])


def stereo_bands(x: np.ndarray, sr: int) -> dict[str, float | None]:
    """Correlation left/right per band; None where nothing sounds. Below 0 the band gets weaker in mono."""
    if x.shape[1] < 2:
        return {}
    out = {}
    for a, b in BANDS:
        if b >= sr / 2:
            continue
        y = signal.sosfilt(signal.butter(2, [a, b], "band", fs=sr, output="sos"), x[:, :2], axis=0)
        e = (y ** 2).sum(0)
        out[f"{a}-{b}"] = round(float((y[:, 0] * y[:, 1]).sum() / np.sqrt(e[0] * e[1])), 2) if min(e) / len(y) > 1e-10 else None
    return out


def dynamics(x: np.ndarray, sr: int, sections: list[dict]) -> dict:
    """sections: [{name, start_s, end_s}]"""
    whole = loudness(x, sr)
    tp = true_peak(x)
    rows = []
    for s in sections:
        y = x[round(s["start_s"] * sr):round(s["end_s"] * sr)]
        if len(y) < sr:
            continue
        crest = [float(_db(np.abs(q).max() ** 2) - _db((q ** 2).mean())) for q in (y[i:i + sr] for i in range(0, len(y) - sr + 1, sr)) if (q ** 2).mean() > 1e-9]
        rows.append({"section": s["name"], "lufs": loudness(y, sr)["integrated_lufs"], "peak_db": round(float(_db(np.abs(y).max() ** 2)), 1), "crest_db_median": round(float(np.median(crest)), 1) if crest else None})
    plr = round(tp - whole["integrated_lufs"], 1)
    crests = [r["crest_db_median"] for r in rows if r["crest_db_median"] is not None]
    flat = plr < 8 or bool(crests) and float(np.median(crests)) < 7
    return {**whole, "true_peak_dbtp": round(tp, 2), "peak_to_loudness_db": plr, "sections": rows, "squashed": flat}


def movement(x: np.ndarray, sr: int, spans: list[tuple[float, float]]) -> dict:
    """How far the spectrum travels inside held chords or notes: 0 = the sound stands still, 1 = nothing of it is left. Per second, half-octave bands from 30 Hz to 7.7 kHz."""
    f = np.fft.rfftfreq(sr, 1 / sr)
    edges = [30 * 2 ** (i / 2) for i in range(17)]
    w = np.hanning(sr)[:, None]
    rows = []
    for a, z in spans:
        sec = [x[round((a + i) * sr):round((a + i) * sr) + sr] for i in range(int(z - a + 1e-6))]
        e = np.array([[(np.abs(np.fft.rfft(s * w, axis=0)) ** 2).sum(1)[(f >= p) & (f < q)].sum() for p, q in zip(edges, edges[1:])] for s in sec if len(s) == sr])
        if len(e) < 3 or e.sum() / len(e) < 1e-3:
            continue
        e = e[1:]  # the attack is not movement
        p = e / (e.sum(1, keepdims=True) + 1e-15)
        rows.append({"start_s": round(a, 2), "end_s": round(z, 2), "travel": round(float(max(np.abs(q - p[0]).sum() / 2 for q in p[1:])), 3)})
    if not rows:
        raise ValueError("nothing sounds for three seconds or more in the given spans")
    v = [r["travel"] for r in rows]
    return {"median_travel": round(float(np.median(v)), 3), "stands_still": float(np.median(v)) < .08, "spans": rows}


def clicks(x: np.ndarray, sr: int) -> list[float]:
    """Seconds where the wave breaks far more sharply than around it. Candidates: a drum hit can be one too."""
    n = max(1, sr // 100)
    d = np.abs(np.diff(x, 2, axis=0)).max(1)
    c = d[:len(d) // n * n].reshape(-1, n).max(1)
    if not c.size:
        return []
    med = signal.medfilt(c, 41) if c.size >= 41 else np.full_like(c, np.median(c))
    return [round(int(i) * n / sr, 3) for i in np.where((c > med * 12) & (c > .02))[0]]


def gaps(x: np.ndarray, sr: int, floor_db: float = -60) -> list[tuple[float, float]]:
    """Silences of 0.1 s and more between the first and the last sound."""
    n = max(1, sr // 20)
    m = _db((x[:len(x) // n * n].reshape(-1, n * x.shape[1]) ** 2).mean(1)) < floor_db
    on = np.where(~m)[0]
    if not on.size:
        return [(0.0, len(x) / sr)]
    out, start = [], None
    for i in range(on[0], on[-1] + 1):
        if m[i] and start is None:
            start = i
        elif not m[i] and start is not None:
            if i - start >= 2:
                out.append((round(start / 20, 2), round(i / 20, 2)))
            start = None
    return out


def check(folder: Path, sections: list[dict], beat_s: float) -> dict:
    """One file at a time, so that a long song with many tracks fits into memory."""
    tracks, master = find(folder)
    low, rows, rate, length = {}, {}, None, None
    for name, f in [*tracks.items(), *([("__master__", master)] if master else [])]:
        x, sr = load(f)
        if rate is None:
            rate, length = sr, len(x)
        if sr != rate or abs(len(x) - length) > sr:
            raise ValueError(f"{f.name} has another sample rate or length than the others: export all channels in one go")
        peak = float(np.abs(x).max()) if len(x) else 0.0
        if name == "__master__":
            main = {"file": f.name, "seconds": round(len(x) / sr, 2), **dynamics(x, sr, sections), "stereo_correlation": stereo_bands(x, sr), "silences_s": gaps(x, sr)[:20], "click_candidates_s": clicks(x, sr)[:40]}
            continue
        row = {"file": f.name, "peak_db": round(float(_db(peak ** 2)), 1), "silent": peak < 1e-4}
        if not row["silent"]:
            row["stereo_correlation"] = stereo_bands(x, sr)
            y, lr = low_part(x, sr)
            if (y ** 2).max() > FLOOR:
                low[name] = y
        rows[name] = row
    pairs = cancelling(low, lr, beat_s / 2) if len(low) > 1 else []
    problems = [f"'{n}' is silent in this export" for n, r in rows.items() if r["silent"]]
    problems += [f"{p['a']} and {p['b']} cancel each other between 30 and 130 Hz ({p['median_db']} dB in the middle): shift one by an octave or in time, turn its phase, or give the lows to one of them" for p in pairs if p["conflict"]]
    problems += [f"'{n}' loses {b} Hz in mono (correlation {v})" for n, r in rows.items() for b, v in (r.get("stereo_correlation") or {}).items() if v is not None and v < -.2]
    if master:
        if main["true_peak_dbtp"] > -.1:
            problems.append(f"the main output reaches {main['true_peak_dbtp']} dBTP: lower it before a limiter does")
        if main["squashed"]:
            problems.append(f"little life in the main output: peaks only {main['peak_to_loudness_db']} dB above the loudness")
    return {"tracks": rows, "low_end": pairs, "main": main if master else None, "problems": problems}
