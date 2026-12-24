"""Guitar sound without a plug-in: a plucked string and an amp/cabinet/EQ/chorus chain, computed into WAV files for an audio track in Cubase.

Both follow the two REAPER effects of RMIM ('FC Synthetic Guitar', 'FC Guitar Chain'): same filters, same soft clipping, same defaults. The string is simpler than the
original: no live controllers, no glide, no vibrato, one tone per note. It is a sketch sound, not a replacement for a guitar library or a player."""
from __future__ import annotations

import math

import numpy as np
from scipy import signal

SR = 48000
# the defaults of the chain, then two louder amps in the same terms
CLEAN = {"drive": .15, "asym": .2, "bass": 0, "mid": -2, "treble": -1, "cab_lp": 5500, "cab_res": 2.5, "cab_low": 110, "hp": 110, "lp": 7000, "cold": 0, "ch_rate": .18, "ch_depth": 3, "ch_mix": 22, "width": 1, "out_db": 0}
TONES = {"clean": CLEAN, "crunch": {**CLEAN, "drive": .5, "mid": 1, "ch_mix": 8}, "high_gain": {**CLEAN, "drive": 1, "asym": .1, "bass": -3, "mid": -1, "cab_lp": 5000, "hp": 90, "ch_mix": 0}}
RANGE = {"drive": (0, 1), "asym": (0, 1), "bass": (-12, 12), "mid": (-12, 12), "treble": (-12, 12), "cab_lp": (2000, 12000), "cab_res": (0, 9), "cab_low": (60, 200), "hp": (20, 300), "lp": (2000, 16000),
         "cold": (-6, 6), "ch_rate": (.02, 2), "ch_depth": (.2, 8), "ch_mix": (0, 60), "width": (0, 2), "out_db": (-24, 12)}
MUTED = {"palm_mute": .55, "palm_mute_down": .55, "palm_mute_up": .55, "palm_mute_half": .4, "palm_mute_full": .75, "percussive_chug": .8, "staccato": .5}
SOFT = {"tap", "hammer_on", "pull_off", "slide", "slide_in", "slide_out"}


def tone(name: str = "clean", changes: dict | None = None) -> dict:
    if name not in TONES:
        raise ValueError(f"tone must be one of {list(TONES)}")
    p = {**TONES[name], **(changes or {})}
    for k, v in p.items():
        if k not in RANGE or not RANGE[k][0] <= v <= RANGE[k][1]:
            raise ValueError(f"{k}: allowed are {RANGE}")
    return p


def _bq(kind: str, f: float, q: float, sr: int, gain: float = 0) -> tuple[np.ndarray, np.ndarray]:
    w = 2 * math.pi * f / sr
    cs, al = math.cos(w), math.sin(w) / (2 * q)
    a = 10 ** (gain / 40)
    if kind == "peak":
        b, d = [1 + al * a, -2 * cs, 1 - al * a], [1 + al / a, -2 * cs, 1 - al / a]
    elif kind == "low":
        b, d = [(1 - cs) / 2, 1 - cs, (1 - cs) / 2], [1 + al, -2 * cs, 1 - al]
    elif kind == "high":
        b, d = [(1 + cs) / 2, -(1 + cs), (1 + cs) / 2], [1 + al, -2 * cs, 1 - al]
    else:  # low shelf
        s = 2 * math.sqrt(a) * math.sin(w) / math.sqrt(2)
        b = [a * ((a + 1) - (a - 1) * cs + s), 2 * a * ((a - 1) - (a + 1) * cs), a * ((a + 1) - (a - 1) * cs - s)]
        d = [(a + 1) + (a - 1) * cs + s, -2 * ((a - 1) + (a + 1) * cs), (a + 1) + (a - 1) * cs - s]
    return np.array(b) / d[0], np.array(d) / d[0]


def chain(x: np.ndarray, sr: int, p: dict, stages: tuple[str, ...] = ("amp", "cab", "eq", "chorus")) -> np.ndarray:
    """x: (n, 2)"""
    y = x.astype(float)
    run = lambda *a: signal.lfilter(*_bq(a[0], a[1], a[2], sr, *a[3:]), y, axis=0)  # noqa: E731
    if "amp" in stages:
        g = 1 + 24 * p["drive"] ** 2
        y = run("peak", 120, .7, p["bass"])
        z = y * g + p["asym"] * .3 * y * y * g
        z = z / (1 + np.abs(z))
        y = signal.lfilter([1, -1], [1, -.999], z, axis=0) * 1.5 / (.6 + .4 * math.sqrt(g))
        y = run("peak", 650, .8, p["mid"])
        y = run("peak", 2800, .7, p["treble"])
    if "cab" in stages:
        y = run("low", p["cab_lp"], .8)
        y = run("low", min(p["cab_lp"] * 1.3, sr * .45), .6)
        y = run("peak", 2200, 1.4, p["cab_res"])
        y = run("peak", p["cab_low"], 1.2, 2)
    if "eq" in stages:
        y = run("high", p["hp"], .707)
        y = run("low", p["lp"], .707)
        y = run("shelf", 300, 1, -p["cold"])
        y = run("peak", 4000, .9, p["cold"] * .8)
    if "chorus" in stages and p["ch_mix"]:
        n = np.arange(len(y))
        m = p["ch_mix"] / 100
        wet = []
        for c, turn in ((0, 0), (1, 2.1)):
            late = (.009 + p["ch_depth"] * .001 * (.5 + .5 * np.sin(2 * math.pi * p["ch_rate"] * n / sr + turn))) * sr
            wet.append(np.interp(n - late, n, y[:, c], left=0))
        y = y * (1 - .5 * m) + np.stack([wet[1], wet[0]], 1) * m
    mid, side = y.mean(1), (y[:, 0] - y[:, 1]) / 2 * p["width"]
    return np.stack([mid + side, mid - side], 1) * 10 ** (p["out_db"] / 20)


def pluck(pitch: float, held_s: float, velocity: int, sr: int, rng: np.random.Generator, mute: float = 0, soft: bool = False, sustain: float = .45, age: float = .45, cold: float = .5, pick: float = .5) -> np.ndarray:
    """One string: a delay loop with damping and stiffness, computed one round trip of the string at a time."""
    f0 = 440 * 2 ** ((pitch - 69) / 12)
    v = velocity / 127
    d = min(.9, .015 + .22 * age + .4 * mute)
    st = -.04 - .5 * cold
    late = max(2.0, sr / f0 - d - (1 - st) / (1 + st))
    t60 = max(.03, (.4 + 11.6 * sustain ** 2) * (1 - .92 * mute) * (82.4 / f0) ** .35)
    n = int((min(held_s, t60) + .6) * sr)
    # the pick: a short pulse and noise, combed by its place on the string
    bright = min(.97, .08 + .5 * pick + .38 * v)
    e = np.zeros(n)
    k = min(n, max(16, int(.012 * sr)))
    plen = .0003 * sr * (1 + 2.5 * (1 - bright))
    i = np.arange(k)
    noise = signal.lfilter([bright], [1, bright - 1], rng.uniform(-1, 1, k))
    e[:k] = (np.where(i < plen, .5 - .5 * np.cos(2 * math.pi * i / plen), 0) * 1.4 + noise * (1 - i / k) ** 2 * .14) * (.06 + .94 * v ** 1.7) * (.45 + .9 * pick) * (.6 if soft else 1)
    at = max(1, int(.18 * late))
    e[at:] -= .92 * e[:-at].copy()
    whole, part = int(late), late - int(late)
    g = 10 ** (-3 / (t60 * f0))
    loop = np.convolve(np.convolve([1 - d, d], [st, 1]), [1 - part, part]) * g
    src = signal.lfilter([1, st], [1], e)
    lead = whole + len(loop) - 1
    buf, zi = np.zeros(lead + n), np.zeros(1)
    for a in range(0, n, whole):
        z = min(n, a + whole)
        back = np.convolve(buf[a:lead + z - whole], loop, "valid")  # what went into the string one round trip ago
        buf[lead + a:lead + z], zi = signal.lfilter([1], [1, st], src[a:z] + back, zi=zi)
    y = buf[lead:]
    off = int(held_s * sr)
    if off < n:
        y[off:] *= 10 ** (-3 * np.arange(n - off) / sr / .3)
    return y


def render(notes: list[dict], sr: int = SR, seed: int = 1, tail_s: float = 1.5) -> np.ndarray:
    """notes: start_s, length_s, pitch, velocity, art. Returns the dry strings, stereo, with body resonance."""
    if not notes:
        raise ValueError("no notes to render")
    rng = np.random.default_rng(seed)
    total = max(n["start_s"] + n["length_s"] for n in notes) + tail_s
    if total > 1200:
        raise ValueError("longer than 20 minutes: render sections")
    out = np.zeros((int(total * sr) + sr, 2))
    for i, n in enumerate(notes):
        art = n.get("art", "picked")
        y = pluck(n["pitch"] + (12 if "harmonic" in art else 0) + rng.uniform(-.025, .025), n["length_s"], n["velocity"], sr, rng, MUTED.get(art, 0), art in SOFT)
        a = int(n["start_s"] * sr)
        y = y[:len(out) - a]
        pan = (1 if i % 2 else -1) * .5 * (.25 + .6 * rng.random())
        out[a:a + len(y), 0] += y * (1 - max(0, pan))
        out[a:a + len(y), 1] += y * (1 + min(0, pan))
    out = signal.lfilter([1, -1], [1, -.9995], out * .3, axis=0)
    mono, body = out.mean(1), 0
    for f, q, amount in ((105, 1.3, .9), (240, 1.6, .6), (2500, 1.0, .35)):
        w = 2 * math.pi * f / sr
        al = math.sin(w) / (2 * q)
        body = body + amount * signal.lfilter(np.array([al, 0, -al]) / (1 + al), np.array([1 + al, -2 * math.cos(w), 1 - al]) / (1 + al), mono)
    return out + .3 * np.asarray(body)[:, None]
