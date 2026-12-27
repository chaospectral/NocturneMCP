"""Two exports of the same song, levels bar by bar, and how voices enter. Measured on files; the limits are working values.

From the work on a song (2026-12-25): a bus compressor made pad and drone heavier in the loud part and lifted the quiet bars by 8 to 10 dB at the same time, which flattened the rise of the intro. A point of
automation left behind where the old ending had been made the drone jump by 7 dB in the middle of a fade. Neither shows in peaks or in the average of the song."""
from __future__ import annotations

from pathlib import Path
from typing import Sequence

import numpy as np

from .analysis import load
from .faults import flat_tops
from .stems import _db, find

BANDS = [(30, 60), (60, 120), (120, 250), (250, 500), (500, 1000), (1000, 3000), (3000, 10000)]
QUIET = -70.0     # dB: below it a bar counts as silent
FLATTENED = 3.0   # dB that the quiet bars may gain more than the loud ones
JUMP = 5.0        # dB from one bar to the next
HARD = 10.0       # dB within 0.1 s at an entry
HOLE = 10.0       # dB that both voices together fall at a joint
FALL = 8.0        # dB within 0.35 s at the end of a phrase
FLOOR = 18.0      # dB below the level of the turn where an entry begins to be heard


def files(folder: Path) -> dict[str, Path]:
    tracks, master = find(folder)
    return {**tracks, **({"Stereo Out": master} if master else {})}


def _bands(x: np.ndarray, sr: int) -> np.ndarray:
    """Energy per band in dB from windows spread over the piece."""
    m = x.mean(1)
    n = min(len(m), 2 ** 16)
    if n < sr // 4:
        return np.full(len(BANDS), -150.0)
    at = np.linspace(0, len(m) - n, min(40, max(1, len(m) // n))).astype(int)
    w = np.hanning(n)
    p = sum(np.abs(np.fft.rfft(m[i:i + n] * w)) ** 2 for i in at) / len(at) / n / n
    f = np.fft.rfftfreq(n, 1 / sr)
    return np.array([float(_db(p[(f >= a) & (f < b)].sum())) for a, b in BANDS])


def _level(x: np.ndarray) -> float:
    return float(_db((x.astype("float64") ** 2).mean())) if len(x) else -150.0


def _peak(x: np.ndarray) -> float:
    return float(_db(float(np.abs(x).max()) ** 2)) if len(x) else -150.0


def per_bar(x: np.ndarray, sr: int, bar_s: float | Sequence[float], start_s: float = 0.0) -> np.ndarray:
    """bar_s = seconds of a bar, or the seconds at which the bars begin (and the last one ends) when the tempo changes."""
    if not isinstance(bar_s, (int, float)):
        at = [start_s + t for t in bar_s if start_s + t <= len(x) / sr + 1e-3]
        return np.array([_level(x[round(a * sr):round(z * sr)]) for a, z in zip(at, at[1:])])
    n = max(0, int((len(x) / sr - start_s) / bar_s + 1e-3))
    return np.array([_level(x[round((start_s + i * bar_s) * sr):round((start_s + (i + 1) * bar_s) * sr)]) for i in range(n)])


def compare(new: Path, old: Path, sections: Sequence[dict], bar_s: float | Sequence[float], shift_s: float = 0.0, only: Sequence[str] | None = None, other_tempo: tuple[Sequence[dict], Sequence[float], Sequence[float]] | None = None) -> dict:
    """sections: [{name, start_s, end_s}] in seconds of the new export; shift_s = how much later the same music lies in the old one. other_tempo, when the old one has another tempo: the same sections in its seconds, and the beginnings of the
    same bars in the new and in the old export."""
    a, b = files(old), files(new)
    names = [n for n in b if n in a and (not only or n in only)]
    if not names:
        raise ValueError(f"no track is in both exports{' under these names' if only else ''}: old {sorted(a)}, new {sorted(b)}")
    rows, problems, mix = {}, [], {}
    for name in sorted(names, key=lambda n: n != "Stereo Out"):  # the mix first: the tracks are compared with it
        x, sr = load(b[name])
        y, sr2 = load(a[name])
        if sr != sr2:
            raise ValueError(f"'{name}': the exports differ in sample rate")
        cut = lambda z, s, off: z[max(0, round((s["start_s"] + off) * sr)):max(0, round((s["end_s"] + off) * sr))]  # noqa: E731
        out = []
        for s, before in zip(sections, other_tempo[0] if other_tempo else sections):
            u, v = cut(y, before, 0.0 if other_tempo else shift_s), cut(x, s, 0.0)
            m = min(len(u), len(v))
            if m < sr:
                continue
            if not other_tempo:
                u, v = u[:m], v[:m]
            ru, rv = _level(u), _level(v)
            if max(ru, rv) < QUIET:
                continue
            row = {"section": s["name"], "rms_db": [round(ru, 1), round(rv, 1)], "peak_db": [round(_peak(u), 1), round(_peak(v), 1)], "crest_db": [round(_peak(u) - ru, 1), round(_peak(v) - rv, 1)],
                   "bands_change_db": {f"{p}-{q}": round(float(d), 1) for (p, q), d, e in zip(BANDS, _bands(v, sr) - _bands(u, sr), _bands(v, sr)) if e > -100}}
            if name == "Stereo Out":
                mix[s["name"]] = rv - ru
            elif s["name"] in mix:
                row["change_against_the_mix_db"] = round(rv - ru - mix[s["name"]], 1)
            out.append(row)
        r = rows[name] = {"sections": out, "flat_tops": len(flat_tops(x, sr))}
        if r["flat_tops"]:
            problems.append(f"'{name}' has {r['flat_tops']} flat tops: something clips")
        start = max(0.0, -shift_s)
        bars = bar_s if isinstance(bar_s, (int, float)) else [t for t in bar_s if t + shift_s >= -1e-6]
        start = start if bars is bar_s else 0.0
        p, q = (per_bar(y, sr, other_tempo[2]), per_bar(x, sr, other_tempo[1])) if other_tempo else (per_bar(y, sr, bars, start + shift_s), per_bar(x, sr, bars, start))
        m = min(len(p), len(q))
        p, q = p[:m], q[:m]
        on = np.flatnonzero((p > QUIET) & (q > QUIET))
        if len(on) >= 8:
            k = max(2, len(on) // 4)
            order = on[np.argsort(p[on])]
            quiet, loud = (float(np.median((q - p)[i])) for i in (order[:k], order[-k:]))
            r["quiet_bars_change_db"], r["loud_bars_change_db"] = round(quiet, 1), round(loud, 1)
            if quiet - loud > FLATTENED:
                problems.append(f"'{name}': its quiet bars gained {quiet - loud:.0f} dB more than the loud ones. Rises and fades are flattened: less make-up gain, a higher threshold or a lower ratio")
    return {"tracks": rows, "not_compared": {"only_new": sorted(set(b) - set(a)), "only_old": sorted(set(a) - set(b))}, "problems": problems}


def levels(folder: Path, first_bar: int, from_bar: int, to_bar: int, bar_s: float | Sequence[float], only: Sequence[str] | None = None, expect: str | None = None, phrase: int = 1) -> dict:
    """RMS per bar for from_bar..to_bar (included). bar_s: seconds of a bar, or the seconds at which the bars from first_bar on begin. expect = fade_out or rise: every bar where the level goes the other way is named. phrase: that many bars are taken together."""
    rows, problems = {}, []
    found = files(folder)
    if only and (lost := [n for n in only if n not in found]):
        raise ValueError(f"no file for {lost}; there are {sorted(found)}")
    for name, f in found.items():
        if only and name not in only:
            continue
        x, sr = load(f)
        if isinstance(bar_s, (int, float)):
            v = per_bar(x, sr, bar_s, (from_bar - first_bar) * bar_s)[:to_bar - from_bar + 1]
        else:
            v = per_bar(x, sr, bar_s[from_bar - first_bar:to_bar - first_bar + 2])
        if not len(v):
            raise ValueError(f"bars {from_bar}-{to_bar} are not in this export: is the bar where it begins right?")
        if v.max() < QUIET:
            continue
        if phrase > 1:
            v = np.array([_db((10 ** (v[i:i + phrase] / 10)).mean()) for i in range(0, len(v), phrase)])
        steps = np.diff(v)
        heard = np.maximum(v[:-1], v[1:]) > max(QUIET, v.max() - 30)
        r = rows[name] = {"db": [round(float(q), 1) if q > QUIET else None for q in v],
                          "jumps": [{"bar": from_bar + (i + 1) * phrase, "db": round(float(d), 1)} for i, d in enumerate(steps) if heard[i] and abs(d) >= JUMP and min(v[i], v[i + 1]) > QUIET]}
        if expect:
            wrong = [{"bar": from_bar + (i + 1) * phrase, "db": round(float(d), 1)} for i, d in enumerate(steps) if heard[i] and (d if expect == "fade_out" else -d) > .5]
            r["as_expected"] = not wrong and bool((v[0] - v[-1] if expect == "fade_out" else v[-1] - v[0]) > 3)
            r["against_it"] = wrong
    if not rows:
        raise ValueError("nothing sounds in these bars")
    if expect and "Stereo Out" in rows and not rows["Stereo Out"]["as_expected"]:
        w = rows["Stereo Out"]["against_it"]
        guilty = {q["bar"]: [n for n, r in rows.items() if n != "Stereo Out" and any(j["bar"] == q["bar"] for j in r["against_it"])] for q in w}
        what = "fade steadily" if expect == "fade_out" else "rise steadily"
        problems.append(f"the mix does not {what}: " + ("; ".join(f"bar {b} goes the other way ({', '.join(g) or 'no single track'})" for b, g in guilty.items()) or "it changes by less than 3 dB")
                        + ". Look at every automation lane there, those inside an Instrument Stack too: a point left from an earlier version makes such jumps")
    return {"bars": [from_bar, min(to_bar, from_bar + max(len(r["db"]) for r in rows.values()) * phrase - 1)], "tracks": rows, "problems": problems}


def phrase_ends(x: np.ndarray, sr: int, ends: Sequence[tuple[float, float]]) -> dict:
    """ends: (second where the last note of a phrase ends, seconds of rest behind it). How steeply the sound falls there: the largest fall within 0.35 s, looked for in the first 1.6 s of the rest."""
    y = (x.mean(1) if x.ndim > 1 else x).astype("float64")
    if np.abs(y).max() < 1e-4:
        raise ValueError("the audio is silent")
    at = lambda a, b: _level(y[max(0, round(a * sr)):round(b * sr)])  # noqa: E731
    rows = []
    for s, rest in sorted(ends):
        if s < .5 or s + min(rest, .6) > len(y) / sr:
            continue
        v = [at(s - .5, s), *(at(s + a, s + a + .25) for a in np.arange(0, min(rest, 1.6) - .24, .125))]
        if v[0] < QUIET or len(v) < 3:
            continue
        rows.append({"s": round(s, 2), "level_db": round(v[0], 1), "fall_db": round(max(0.0, *(a - min(v[i + 1:i + 4]) for i, a in enumerate(v[:-1]))), 1)})
    if not rows:
        raise ValueError("no end of a phrase sounds within this audio: is from_bar the bar where the export begins?")
    top = max(r["level_db"] for r in rows)
    torn = [r for r in rows if r["fall_db"] >= FALL and r["level_db"] > top - 25]
    return {"ends": len(rows), "median_fall_db": round(float(np.median([r["fall_db"] for r in rows])), 1), "torn_off": sorted(torn, key=lambda r: -r["fall_db"]), "all": rows}


def _envelope(x: np.ndarray, sr: int) -> np.ndarray:
    """Energy in dB of 40 ms around every 5 ms."""
    y = (x.mean(1) if x.ndim > 1 else x).astype("float64")
    w, hop = int(.04 * sr), sr // 200
    c = np.cumsum(np.r_[0.0, np.pad(y, w // 2) ** 2])
    return _db((c[w:] - c[:-w])[::hop] / w + 1e-12)


def entries(x: np.ndarray, sr: int, starts: Sequence[float], other: np.ndarray | None = None) -> dict:
    """starts: seconds where the voice should be there. The fastest rise within 0.1 s, and with the other voice the hole where they change."""
    if np.abs(x).max() < 1e-4:
        raise ValueError("the audio is silent")
    e = _envelope(x, sr)
    o = _envelope(other, sr) if other is not None else None
    ss = sorted(starts)
    rows = []
    for i, s in enumerate(ss):
        j = round(s * 200)
        if j < 0 or j + 40 > len(e):
            continue
        end = min(len(e), j + 400, round(ss[i + 1] * 200) - 20 if i + 1 < len(ss) and ss[i + 1] - s > .5 else j + 400)
        top = float(np.percentile(e[j:end], 90))
        if top < QUIET:
            rows.append({"s": round(s, 2), "silent": True})
            continue
        g = np.maximum(e[max(0, j - 200):min(end, j + 300)], top - FLOOR)
        rise = float((g[20:] - g[:-20]).max()) if len(g) > 20 else 0.0
        heard = np.flatnonzero(e[j:end] > top - FLOOR)
        r = {"s": round(s, 2), "level_db": round(top, 1), "rise_db_100ms": round(rise, 1), "heard_after_ms": int(heard[0]) * 5 if len(heard) else None}
        if o is not None and j >= 200:
            m = min(len(e), len(o))
            before = float(o[j - 200:min(j, m)].max()) if j < m else -150.0
            if before > QUIET and before > top - 30 and float(o[min(j - 30, m - 1)]) < before - 12:
                r["rest_before"] = True  # the other voice ended a while ago: a rest of the melody, not a hole
            elif before > QUIET and before > top - 30:  # it still sings just before the entry: this is a change of voices
                both = _db(10 ** (e[j - 100:min(m, j + 200)] / 10) + 10 ** (o[j - 100:min(m, j + 200)] / 10))
                r["hole_db"] = round(max(0.0, min(before, top) - float(both.min())), 1)
        rows.append(r)
    use = [r for r in rows if not r.get("silent")]
    if not use:
        raise ValueError("no entry lies within this audio: is from_bar the bar where the export begins?")
    hard = [r for r in use if r["rise_db_100ms"] > HARD]
    holes = [r for r in use if r.get("hole_db", 0) > HOLE]
    problems = []
    if hard:
        problems.append(f"{len(hard)} of {len(use)} entries are abrupt (up to {max(r['rise_db_100ms'] for r in hard):.0f} dB within 0.1 s): a slower attack, and let the first note begin earlier (melody_dialogue, crossfade)")
    if holes:
        problems.append(f"{len(holes)} joints have a hole (up to {max(r['hole_db'] for r in holes):.0f} dB): a longer release of the voice that leaves, an earlier start of the one that enters")
    if len(use) < len(rows):
        problems.append(f"{len(rows) - len(use)} entries are silent")
    return {"entries": len(rows), "median_rise_db_100ms": round(float(np.median([r["rise_db_100ms"] for r in use])), 1), "abrupt": len(hard), "holes": len(holes), "after_a_rest": sum(r.get("rest_before", False) for r in use), "all": rows, "problems": problems}
