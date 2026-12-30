"""A whole mixing pass on one export of all tracks, in five steps: phase, frequency conflicts, resonances, saturation, dynamics. And the proof afterwards, old export against new.

From the mix of a piece of 18 minutes with 39 channels (2026-12-30). What was learned there and is built in here:
  * narrow cuts where one semitone sticks out, not broad ones; a note that is simply played most of the time looks like a resonance and must be left alone;
  * cuts come before the saturator, or it feeds on the resonance;
  * repairs made drone and pad quieter by 1-2 dB and the mix thinner: the level is given back behind the saturator, so the proof looks for it;
  * free-running synthesizers change by 1-2 dB from export to export: smaller changes prove nothing.
Everything is measured on files; thresholds are working values, not taste."""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Sequence

import numpy as np
from scipy import signal
from scipy.fft import rfft

from . import faults
from .stems import FLOOR, LOW, _db, cancelling, find

LOWS = [(20, 60), (60, 120), (120, 250)]
EDGES = np.array([20, 40, 60, 90, 130, 180, 250, 350, 500, 700, 1000, 1500, 2500, 4500, 9000, 16000])
MIDI = np.arange(28, 109)
HZ = 440 * 2 ** ((MIDI - 69) / 12)
NOTES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
RINGS = 4.0       # dB by which a semitone sticks out of the loudest ones on both sides of it
ONE_NOTE = 10.0   # sticks out this far: nothing else is played around it, so it says nothing about the sound
UNHEARD = -12.0   # a ringing semitone this far below the mix is not worth a cut
CLIPS = 5         # flat tops in fewer places are places to look at, not a fault of the chain
WIDE = .5         # correlation left/right below 120 Hz: less than this is weak in mono
CROWD, ALONE = .3, .75
WORKERS = 6       # files at once: each takes about 1.5 GB for 18 minutes
MAIN = "Stereo Out"
RETURNS = re.compile(r"\b(room|hall|plate|echo|delay|reverb|verb|blackhole|fx)\b", re.I)  # names of effect returns: no saturation there
STEPS = ("phase", "frequencies", "resonances", "saturation", "dynamics")

PROCESS = [
    "0. The word of the user («микшируем», «сводим», 'mix it') asks for all five steps in one go. It is the yes for inserts, EQ and faders of the tracks. Ask first for anything beyond: notes, automation, main bus, replacing or resetting plug-ins the user has set, deleting.",
    "1. Save the project, copy the .cpr under a version name. cubase_check_before_export. Export ALL channels ('Multiple', with Stereo Out and effect returns) over the whole length into a new folder.",
    "2. workflow_mix_project(folder, sections or tempo, inside=[tracks that already sound inside an exported group]). Show the treatment as a table, track by track, then go on.",
    "3. PHASE: lows to mono (mono maker) where left and right disagree below 120 Hz; pairs that cancel: another octave, time, polarity, or one of them gives up the lows. Pan of a bass or sub to the middle.",
    "4. FREQUENCIES: low cut where a track only adds rumble; in a crowded band a cut of 2-4 dB on the track that loses least. Never the same cut on everything.",
    "5. RESONANCES: narrow cuts of 2-6 dB on the frequency that was measured, before the saturator. 'perhaps_the_note' = played that often: compare with the notes (sound_check_resonance) and leave it. At most two rounds; what does not move is the music.",
    "6. SATURATION: analogue colour on the clean and dull tracks, third-party plug-ins first if the user prefers them (plugin_scan). Little: overtones +1 to +5 dB at equal level, crest not more than 1-2 dB lower. Input down, output up by the same amount, no level by accident.",
    "7. DYNAMICS: no limiter and no compressor on the main bus unless asked. Peaks of the mix between -6 and -1 dB, peak to loudness not below 12 dB in this kind of music, crest alive. Too hot: all faders down alike.",
    "8. Set it with plugin_load, plugin_set_parameters, mixing_apply (read back) or by hand in the windows. Check a minute of the densest section first, then export everything again under the same settings.",
    "9. workflow_mix_project(new folder, before=old folder): proof and warnings. Give lost level back behind the saturator. mixing_check_overload if anything sounds rough.",
    "10. The user saves (or lets you save), copy as the next version, audio_encode_mp3 for listening. Report what was measured, what did not improve, and that the ear decides."]


def _k_curve(n: int, sr: int) -> np.ndarray:
    """The K weighting of BS.1770 as a gain on power, from the impulse response of the filters in analysis.py. Filtering 50 million samples takes half a minute per track, this takes nothing."""
    from .analysis import _k_weight
    one = np.zeros((n, 1))
    one[0] = 1
    return np.abs(np.fft.rfft(_k_weight(one, sr)[:, 0])) ** 2


def _loudness(z: np.ndarray) -> tuple[float, float]:
    """Integrated loudness and range from the weighted power of the windows (.7 s, side by side): within some tenths of a dB of the standard."""
    lk = -.691 + _db(z)
    if not (lk > -70).any():
        return -200.0, 0.0
    gate = max(-70.0, -.691 + float(_db(z[lk > -70].mean())) - 10)
    st = np.convolve(z, np.ones(4) / 4, "valid")
    sl = -.691 + _db(st)
    use = sl[sl > max(-70.0, -.691 + float(_db(st[sl > -70].mean())) - 20)] if (sl > -70).any() else sl[:0]
    return round(float(-.691 + _db(z[lk > gate].mean())), 1), round(float(np.percentile(use, 95) - np.percentile(use, 10)), 1) if use.size > 2 else 0.0


def thin_lows(x: np.ndarray, sr: int) -> tuple[np.ndarray, int]:
    """Mono between 30 and 130 Hz at about 3 kHz, thinned out before the filter."""
    k = max(1, sr // 3000)
    y = signal.resample_poly(x.mean(1), 1, k).astype(float)
    return signal.sosfiltfilt(signal.butter(4, LOW, "band", fs=sr / k, output="sos"), y), sr // k


def profile(x: np.ndarray, sr: int, sections: Sequence[dict]) -> dict:
    """Everything the five steps need from one file, in one pass."""
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    peak = float(np.abs(x).max()) if len(x) else 0.0
    if peak < 1e-4:
        return {"silent": True}
    n = 2 ** round(np.log2(sr * .68))
    k = len(x) // n
    if k < 4:
        raise ValueError("the export is too short: a few seconds at least")
    f, w = np.fft.rfftfreq(n, 1 / sr), np.hanning(n).astype(np.float32)
    semis = [np.flatnonzero((f >= c * 2 ** (-.5 / 12)) & (f < c * 2 ** (.5 / 12))) for c in HZ]
    lows = [(f >= a) & (f < b) for a, b in LOWS]
    at = (np.arange(k) + .5) * n / sr
    member = [(at >= s["start_s"]) & (at < s["end_s"]) for s in sections]
    psd = np.zeros((len(sections), len(f)))
    low, semi, heard, weight = np.zeros((k, len(LOWS), 3)), np.zeros((k, len(HZ))), np.zeros(k), _k_curve(n, sr)
    for i in range(0, k, 64):
        z = min(k, i + 64)
        q = x[i * n:z * n].reshape(z - i, n, x.shape[1])
        left, right = (rfft(q[:, :, c] * w, axis=1) for c in (0, 1))
        el, er, both = np.abs(left) ** 2, np.abs(right) ** 2, (left * right.conj()).real
        e = el + er
        heard[i:z] = e @ weight
        for j, m in enumerate(lows):
            low[i:z, j] = np.stack([v[:, m].sum(1) for v in (el, er, both)], 1)
        for j, m in enumerate(semis):
            if m.size:
                semi[i:z, j] = e[:, m].sum(1)
        for j, m in enumerate(member):
            if m[i:z].any():
                psd[j] += e[m[i:z]].sum(0)
    psd /= np.array([max(1, m.sum()) for m in member])[:, None] * n * n * .375  # mean square of both channels
    stereo = {}
    for j, (a, b) in enumerate(LOWS):
        el, er, both = low[:, j].T
        e = el + er
        if e.sum() / (k * n * n * .375) < FLOOR:
            continue
        on = e > e.max() * 1e-3
        stereo[f"{a}-{b}"] = {"correlation": round(float(both.sum() / np.sqrt(el.sum() * er.sum() + 1e-30)), 2), "mono_db": round(float(_db((e.sum() + 2 * both.sum()) / 2 / e.sum())), 1),
                              "against_%": round(100 * float(np.mean(both[on] / np.sqrt(el[on] * er[on] + 1e-30) < -.2)))}
    sec = x[:len(x) // sr * sr].reshape(-1, sr, x.shape[1])
    rms = _db((sec ** 2).mean((1, 2)))
    crest = _db(np.abs(sec).max((1, 2)) ** 2) - rms
    heard /= n * n * .375 / 2  # one-sided spectrum of a Hann window -> mean square
    lufs, lra = _loudness(heard)
    noise = [v for v in faults.noise_between(x, sr).values() if v is not None]
    return {"silent": False, "f": f, "psd": psd, "semi": semi[:k // 6 * 6].reshape(-1, 6, len(HZ)).mean(1), "stereo": stereo, "peak_db": round(float(_db(peak ** 2)), 1), "lufs": lufs, "lra": lra, "heard": heard, "at": at,
            "crest_db": round(float(np.median(crest[rms > rms.max() - 20])), 1), "noise_db": round(max(noise), 1) if noise else None, "flat_tops_s": faults.flat_tops(x, sr)}


def main_dynamics(x: np.ndarray, sr: int, p: dict, sections: Sequence[dict]) -> dict:
    tp = round(float(faults._true_peak(x, sr)), 1)
    rows = [{"section": s["name"], "lufs": _loudness(p["heard"][m])[0]} for s in sections if (m := (p["at"] >= s["start_s"]) & (p["at"] < s["end_s"])).any()]
    return {"lufs": p["lufs"], "lra": p["lra"], "true_peak_dbtp": tp, "peak_to_loudness_db": round(tp - p["lufs"], 1), "crest_db": p["crest_db"], "sections": rows, "squashed": tp - p["lufs"] < 8 or p["crest_db"] < 7}


def measure(folder: Path, sections: Sequence[dict]) -> dict:
    import soundfile as sf
    tracks, main = find(folder)
    if not tracks:
        raise ValueError("only the main output is in this folder: export all tracks with 'Multiple'")
    files = {**tracks, **({MAIN: main} if main else {})}
    info = {n: sf.info(str(p)) for n, p in files.items()}
    first = next(iter(info.values()))
    for n, i in info.items():
        if i.samplerate != first.samplerate or abs(i.frames - first.frames) > first.samplerate:
            raise ValueError(f"{files[n].name} has another sample rate or length than the others: export all channels in one go")
    length = min(i.duration for i in info.values())
    use = [{**s, "end_s": min(s["end_s"], length)} for s in sections if s["start_s"] < length - 1]
    if not use:
        k = int(np.clip(round(length / 60), 1, 8))
        t = np.linspace(0, length, k + 1)
        use = [{"name": f"{int(a) // 60}:{int(a) % 60:02d}-{int(z) // 60}:{int(z) % 60:02d}", "start_s": float(a), "end_s": float(z)} for a, z in zip(t, t[1:])]

    disk = Lock()  # one file at a time: a hard disk gets six times slower when several are read at once

    def one(n: str) -> tuple:
        with disk:
            x, sr = sf.read(str(files[n]), dtype="float32", always_2d=True)
        p = profile(x, sr, use)
        if n == MAIN:
            return p, None if p["silent"] else main_dynamics(x, sr, p, use)
        deep = not p["silent"] and p["psd"][:, p["f"] < 130].sum() > 1e-3 * p["psd"].sum()
        return p, thin_lows(x, sr) if deep and p["stereo"] else None
    with ThreadPoolExecutor(WORKERS) as ex:
        got = dict(zip(files, ex.map(one, files)))
    return {"sections": use, "main": got.pop(MAIN, (None, None)), "tracks": {n: g[0] for n, g in got.items()}, "low": {n: g[1] for n, g in got.items() if g[1]}}


def _bands(p: dict) -> np.ndarray:
    return np.array([[row[(p["f"] >= a) & (p["f"] < b)].sum() for a, b in zip(EDGES, EDGES[1:])] for row in p["psd"]])


def carriers(m: dict, live: Sequence[str]) -> list[str]:
    """Tracks that hold a real part of the energy below 130 Hz in some section."""
    e = {n: _bands(m["tracks"][n])[:, :4].sum(1) for n in live}
    total = sum(e.values())
    return [n for n in live if (e[n] > .05 * total)[total > total.max() * 1e-3].any()]


def phase(m: dict, live: Sequence[str]) -> dict:
    low = carriers(m, live)
    wide = [{"track": n, "band_hz": b, **v} for n in live for b, v in m["tracks"][n]["stereo"].items() if b != "120-250" and n in low and (v["correlation"] < WIDE or v["against_%"] > 25)]
    have = {n: m["low"][n][0] for n in low if n in m["low"]}
    pairs = [p for p in cancelling(have, next(iter(m["low"].values()))[1], .5) if p["conflict"]] if len(have) > 1 else []
    return {"wide_lows": sorted(wide, key=lambda r: r["correlation"]), "cancelling_pairs": pairs, "mix": m["main"][0]["stereo"] if m["main"][0] else None}


def conflicts(m: dict, live: Sequence[str]) -> dict:
    """Who fills which band, section by section. In a crowded band the track gives way whose own sound depends on it least."""
    e = {n: _bands(m["tracks"][n]) for n in live}
    total, names = sum(e.values()), [s["name"] for s in m["sections"]]
    crowd: dict[tuple, list] = {}
    alone: dict[str, list] = {}
    for s in range(len(names)):
        for i, (a, b) in enumerate(zip(EDGES, EDGES[1:])):
            if total[s, i] <= 0 or _db(total[s, i] / total[s].max()) < -25 - max(0, 5 * np.log2(a / 350)):  # nobody hears it there; dark mixes fall by about 5 dB per octave
                continue
            top = sorted(live, key=lambda n: -e[n][s, i])
            share = [float(e[n][s, i] / total[s, i]) for n in top[:2]]
            if len(top) > 1 and share[1] >= CROWD:
                gives = min(top[:2], key=lambda n: e[n][s, i] / e[n][s].sum())
                crowd.setdefault((gives, next(n for n in top[:2] if n != gives)), []).append((i, s, share[1]))
            elif share[0] >= ALONE and a >= 700:
                alone.setdefault(top[0], []).append((i, s, share[0]))

    def where(hits: list) -> dict:
        bands = sorted({i for i, _, _ in hits})
        return {"bands_hz": [f"{EDGES[i]}-{EDGES[i + 1]}" for i in bands], "sections": [names[s] for s in sorted({s for _, s, _ in hits})]}
    rumble = []
    low = carriers(m, live)
    for n in live:
        p = m["tracks"][n]
        r = _db(np.percentile(p["semi"], 90, axis=0) / p["semi"].sum(1).max())
        cut = float(.7 * HZ[np.argmax(r > -20)]) if (r > -20).any() else 0.0
        under = (p["f"] > 15) & (p["f"] < cut)
        if n in low or cut < 40 or not under.any():
            continue
        part = max(row[under].sum() / max(1e-15, sum(m["tracks"][o]["psd"][s][under].sum() for o in live)) for s, row in enumerate(p["psd"]))
        if part > .05 and _db(p["psd"][:, under].sum() / p["psd"].sum()) > -45:
            rumble.append({"track": n, "low_cut_hz": round(min(cut, 150)), "share_of_mix_below_%": round(100 * part)})
    return {"crowded": sorted(({"gives_way": k[0], "to": k[1], **where(v), "places": len(v)} for k, v in crowd.items()), key=lambda r: -r["places"])[:12],
            "alone_above_700_hz": sorted(({"track": n, **where(v), "places": len(v)} for n, v in alone.items()), key=lambda r: -r["places"])[:6], "rumble": rumble}


def excess(p: dict) -> np.ndarray:
    """Per semitone: how far its loud moments rise above the three loudest semitones on either side, 2 to 7 away. NaN where nothing can be said."""
    out = np.full(len(HZ), np.nan)
    tot = _db(p["semi"].sum(1))
    act = tot > tot.max() - 20
    if act.sum() < 10:
        return out
    top = np.percentile(_db(p["semi"][act]) - tot[act, None], 90, axis=0)
    for i in range(3, len(HZ) - 4):
        sides = [np.sort(top[max(0, a):b])[-3:] for a, b in ((i - 7, i - 1), (i + 2, i + 8))]
        if top[i] > -22 and min(len(s) for s in sides) == 3:
            out[i] = top[i] - max(s.mean() for s in sides)
    return out


def ringing(m: dict, live: Sequence[str]) -> list[dict]:
    """Semitones that stick out of a track. in_mix_db: the track against the whole mix there, in its loud moments."""
    rows, mix = [], m["main"][0]
    for n in live:
        p = m["tracks"][n]
        ex = excess(p)
        rel = _db(p["semi"]) - _db(p["semi"].sum(1))[:, None]
        tot = _db(p["semi"].sum(1))
        act = tot > tot.max() - 20
        for i in np.flatnonzero(np.nan_to_num(ex, nan=-99) > RINGS):
            hot = act & (rel[:, i] > np.percentile(rel[act, i], 90) - 4)
            on = float(hot.sum() / act.sum())
            part = round(float(np.median(_db(p["semi"][hot, i]) - _db(mix["semi"][hot, i])))) if mix and not mix["silent"] else None
            rows.append({"track": n, "hz": round(float(HZ[i])), "note": f"{NOTES[MIDI[i] % 12]}{MIDI[i] // 12 - 1}", "over_db": round(float(ex[i]), 1), "time_%": round(100 * on), "cut_db": -round(min(6.0, max(2.0, .7 * float(ex[i])))),
                         "in_mix_db": part, "perhaps_the_note": on > .4 or bool(ex[i] > ONE_NOTE)})
    return sorted(rows, key=lambda r: -r["over_db"])


def colour(m: dict, live: Sequence[str]) -> dict:
    """Clean and dull tracks that matter in the mix can take saturation; what is noisy already cannot."""
    loud = max(m["tracks"][n]["lufs"] for n in live)
    take, leave = [], []
    for n in live:
        p = m["tracks"][n]
        if p["lufs"] < loud - 20:
            continue
        e = p["psd"].sum(0)
        above = round(float(_db(e[p["f"] > 1000].sum() / e.sum())), 1)
        if RETURNS.search(n):
            continue
        if len(p["flat_tops_s"]) >= CLIPS or p["noise_db"] is not None and p["noise_db"] > -6:
            leave.append({"track": n, "why": "flat tops: repair that first" if len(p["flat_tops_s"]) >= CLIPS else "noise between the partials already (drums, breath and choirs have it by nature)"})
        elif above < -20:
            take.append({"track": n, "above_1_khz_db": above, "crest_db": p["crest_db"]})
    return {"candidates": sorted(take, key=lambda r: r["above_1_khz_db"])[:10], "leave": leave}


def session(m: dict, inside: Sequence[str] = ()) -> dict:
    """The five findings and, from them, what to do on each track in the order of the chain."""
    if lost := [n for n in inside if n not in m["tracks"]]:
        raise ValueError(f"no file for {lost}; there are {sorted(m['tracks'])}")
    live = [n for n, p in m["tracks"].items() if not p["silent"] and n not in inside]
    if not live:
        raise ValueError("every track is silent in this export")
    ph, fr, rs, sat = phase(m, live), conflicts(m, live), ringing(m, live), colour(m, live)
    todo: dict[str, dict[str, list]] = {}

    def add(track: str, step: str, text: str):
        todo.setdefault(track, {}).setdefault(step, []).append(text)
    for n in dict.fromkeys(r["track"] for r in ph["wide_lows"]):
        rows = [r for r in ph["wide_lows"] if r["track"] == n]
        add(n, "phase", f"mono below {max(int(r['band_hz'].split('-')[1]) for r in rows)} Hz (correlation {min(r['correlation'] for r in rows)}, {min(r['mono_db'] for r in rows)} dB in mono)")
    for r in ph["cancelling_pairs"]:
        add(r["b"], "phase", f"cancels with {r['a']} at 30-130 Hz ({r['median_db']} dB in the middle): polarity, time, octave, or a low cut on one of them")
    for r in fr["rumble"]:
        add(r["track"], "eq", f"low cut {r['low_cut_hz']} Hz")
    for r in fr["crowded"]:
        if r["places"] < 2 and len(m["sections"]) > 3:
            continue
        add(r["gives_way"], "eq", f"-2 to -4 dB broad at {', '.join(r['bands_hz'])} Hz for {r['to']} ({len(r['sections'])} sections)")
    for r in fr["alone_above_700_hz"]:
        add(r["track"], "eq", f"alone at {', '.join(r['bands_hz'])} Hz in {len(r['sections'])} sections: wanted, or too sharp?")
    for r in rs:
        if not r["perhaps_the_note"] and (r["in_mix_db"] is None or r["in_mix_db"] > UNHEARD):
            add(r["track"], "eq", f"narrow {r['cut_db']} dB at {r['hz']} Hz ({r['note']} sticks out by {r['over_db']} dB)")
    for r in sat["candidates"]:
        add(r["track"], "saturation", "a little, behind the cuts; level back at its output")
    main, dyn = m["main"]
    hot = []
    for n in live:
        p = m["tracks"][n]
        if p["flat_tops_s"]:
            many = len(p["flat_tops_s"]) >= CLIPS
            hot.append(f"'{n}' has flat tops in {len(p['flat_tops_s'])} places, first at {p['flat_tops_s'][:4]} s: {'something clips' if many else 'look at them'}")
            if many:
                add(n, "dynamics", "clips: less level into the chain")
    if dyn and dyn["true_peak_dbtp"] > -1:
        hot.append(f"the mix reaches {dyn['true_peak_dbtp']} dBTP: all faders down alike, before any limiter")
    if dyn and dyn["squashed"]:
        hot.append(f"the mix is flat: peaks only {dyn['peak_to_loudness_db']} dB above the loudness")
    rows = {n: {k: m["tracks"][n][k] for k in ("lufs", "lra", "peak_db", "crest_db")} for n in live}
    return {"steps": dict(zip(STEPS, (ph, fr, rs, sat, {"mix": dyn, "tracks": rows, "problems": hot}))), "treatment": todo, "silent": [n for n, p in m["tracks"].items() if p["silent"]]}


def _overtones(new: dict, old: dict) -> float | None:
    """How much the octaves above the strongest one rose, that one taken as equal: new harmonics (or a brighter EQ)."""
    edges = [40 * 2 ** i for i in range(9)]
    a, b = (_db([p["psd"].sum(0)[(p["f"] >= lo) & (p["f"] < hi)].sum() for lo, hi in zip(edges, edges[1:])]) for p in (new, old))
    k = int(b.argmax())
    d = [(a[i] - a[k]) - (b[i] - b[k]) for i in range(k + 1, len(b)) if b[i] > b[k] - 50]
    return round(float(max(d, key=abs)), 1) if d else None


def proof(new: dict, old: dict) -> dict:
    """What the pass did. Changes of 1-2 dB can come from free-running synthesizers alone."""
    rows, warn = {}, []
    pairs = {n: (p, old["tracks"][n]) for n, p in new["tracks"].items() if n in old["tracks"]}
    if new["main"][0] and old["main"][0]:
        pairs[MAIN] = new["main"][0], old["main"][0]
    for n, (p, q) in pairs.items():
        if p["silent"] or q["silent"]:
            if p["silent"] != q["silent"]:
                warn.append(f"'{n}' is silent in the {'new' if p['silent'] else 'old'} export only")
            continue
        a, b = excess(p), excess(q)
        rang = [{"hz": round(float(HZ[i])), "over_db": [round(float(b[i]), 1), None if np.isnan(a[i]) else round(float(a[i]), 1)]} for i in np.flatnonzero(np.nan_to_num(b, nan=-99) > RINGS)]
        lvl, cr = round(p["lufs"] - q["lufs"], 1), round(p["crest_db"] - q["crest_db"], 1)
        rows[n] = {"level_db": lvl, "peak_db": [q["peak_db"], p["peak_db"]], "crest_db": [q["crest_db"], p["crest_db"]], "overtones_db": _overtones(p, q),
                   "low_correlation": {k: [q["stereo"][k]["correlation"], v["correlation"]] for k, v in p["stereo"].items() if k in q["stereo"]}, "resonances": rang}
        if n != MAIN and lvl < -1:
            warn.append(f"'{n}' is {-lvl} dB quieter than before: if that was not wanted, give it back behind the saturator")
        if cr <= -2:
            warn.append(f"'{n}' lost {-cr} dB of crest: less drive")
        if len(p["flat_tops_s"]) >= CLIPS > len(q["flat_tops_s"]):
            warn.append(f"'{n}' has flat tops now, at {p['flat_tops_s'][:4]} s: the repair clips")
    if MAIN in rows:
        c = rows[MAIN]["crest_db"]
        if c[1] < c[0] - 1:
            warn.append(f"the mix gets flatter: crest {c[0]} -> {c[1]} dB")
        if new["main"][1]["true_peak_dbtp"] > -1:
            warn.append(f"the mix reaches {new['main'][1]['true_peak_dbtp']} dBTP")
    return {"tracks": rows, "warnings": warn, "missing": sorted(set(old["tracks"]) ^ set(new["tracks"]))}
