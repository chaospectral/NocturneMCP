"""What can be heard of a piece in Scaler: measured on Scaler's own audio export, one track at a time.

The notes say nothing about that. Main Track chords always sound with velocity 110, voices are written with 50-86, and the sounds differ by 20 dB at
the same fader. Measured on 2026-12-24 with all faders at 0 dB: a melody on 'Felt Piano' lay 23 dB under the rest, and a listener heard "only thumping".

A voice counts as heard where it stands more than 3 dB above the sum of all other tracks in its three best critical bands. These are measurements of
masking, not a judgement of taste."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np

from ..theory.core import Note
from .task import ROLE_NAMES

EDGES = (60, 120, 200, 300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700, 3150, 3700, 4400, 5300, 6400, 7700, 9500)
STEP = .1  # seconds
BACKGROUND = {"harmony", "drone", "bass", "pad_voices", "transition"}
SEQUENCES = {"sequence1", "sequence2", "arpeggio", "ostinato"}
# median dB above the rest, share of the time with more than 3 dB
TARGET = {"lead": (6.0, .8), "voice": (3.0, .5)}
STRUCK_DB, PULSES_PER_MINUTE = 12.0, 60.0  # measured: 'Felt Piano' about 20 dB; drone on 'Ethereal Wonders' 82, on 'Dream On' 3; a natural vibrato of winds 53
# Scaler sounds measured on 2026-12-24 in a real piece: these hold a melody evenly and in tune, or a long low note without throbbing
STEADY = {"lead": ("Dusty Nostalgia", "Hybrid Orchestra"), "long": ("Dream On",)}


@dataclass
class Stem:
    """One track as it sounds alone, fader and stereo position included."""
    name: str
    bands: np.ndarray  # energy per STEP and critical band
    level: np.ndarray  # dB per 50 ms
    peaks: np.ndarray  # absolute peak per 50 ms and channel
    notes: list[Note] = field(default_factory=list)
    bpm: float = 120.0

    @property
    def silent(self) -> bool:
        return float(self.peaks.max(initial=0)) < 1e-3

    def spans(self) -> list[tuple[float, float]]:
        k = 60 / self.bpm
        return [(n.start * k, n.end * k) for n in self.notes]

    def sounding(self) -> np.ndarray:
        on = np.zeros(len(self.bands), bool)
        for a, b in self.spans():
            on[int(a / STEP):int(b / STEP)] = True
        return on


def measure(path: str | Path, name: str, notes: Sequence[Note] = (), bpm: float = 120.0) -> Stem:
    import soundfile as sf
    x, sr = sf.read(str(path), always_2d=True, dtype="float32")
    hop, win = int(STEP * sr), 2 * int(STEP * sr)
    x = np.vstack([x, np.zeros((win, x.shape[1]), np.float32)])
    f = np.fft.rfftfreq(win, 1 / sr)
    cut = np.searchsorted(f, EDGES)
    w, out = np.hanning(win).astype(np.float32)[:, None], []
    for s in range(0, len(x) - win, hop * 200):
        part = np.stack([x[i:i + win] for i in range(s, min(s + hop * 200, len(x) - win), hop)]) * w
        p = (np.abs(np.fft.rfft(part, axis=1)) ** 2).sum(2)
        c = np.concatenate([np.zeros((len(p), 1)), np.cumsum(p, axis=1)], axis=1)
        out.append(c[:, np.minimum(cut[1:], p.shape[1])] - c[:, np.minimum(cut[:-1], p.shape[1])])
    h = int(.05 * sr)
    n = len(x) // h
    mono, blocks = x.mean(1)[:n * h].reshape(n, h), np.abs(x[:n * h]).reshape(n, h, -1)
    return Stem(name, np.maximum(np.concatenate(out), 0) / win, 20 * np.log10(np.sqrt((mono ** 2).mean(1)) + 1e-6), blocks.max(1), list(notes), bpm)


# ------------------------------------------------------------------ properties of one track
def dies_away(s: Stem) -> float | None:
    """How far long notes fall from their beginning to their last fifth, dB (median). A struck sound cannot carry a slow melody."""
    d = []
    for a, b in s.spans():
        if b - a >= 1.5:
            i, j, k = int(a / .05), int((a + .8 * (b - a)) / .05), int(b / .05)
            if k <= len(s.level):
                d.append(s.level[i:i + 10].max() - s.level[j:k].mean())
    return round(float(np.median(d)), 1) if len(d) >= 4 else None


def pulses(s: Stem) -> float | None:
    """Jumps of the loudness inside long notes, per minute. None if the track has no long notes."""
    keep = np.zeros(len(s.level) // 2, bool)
    for a, b in s.spans():
        if b - a >= 8:
            keep[int((a + .6) / .1):int((b - .3) / .1)] = True
    if keep.sum() < 100:
        return None
    e = 10 * np.log10((10 ** (s.level[:len(keep) * 2] / 10)).reshape(-1, 2).mean(1))
    jump = np.abs(e[2:] - e[:-2]) > 4
    return round(float(jump[keep[1:-1]].sum() / (keep.sum() / 600)), 1)


# ------------------------------------------------------------------ tracks against each other
def role_of(name: str, notes: Sequence[Note] = ()) -> str:
    if name == "Main Track":
        return "harmony"
    plain = re.sub(r" \d+$", "", name.removeprefix("SIE ")).lower()
    for k, v in ROLE_NAMES.items():
        if plain in (k, v.lower()):
            return k
    for word, role in (("melod", "melody"), ("lead", "melody"), ("theme", "melody"), ("drone", "drone"), ("bass", "bass"), ("pad", "pad_voices"), ("sequence", "sequence1"), ("counter", "counterpoint1")):
        if word in plain:
            return role
    starts = [n.start for n in notes]
    return "voice" if len(set(starts)) == len(starts) else "harmony"


def kind(role: str) -> str:
    return "lead" if role == "melody" else "background" if role in BACKGROUND else "voice"


def heard(s: Stem, rest: np.ndarray, gain: float = 0.0) -> tuple[float, float]:
    """Median dB by which the voice stands above the rest while it plays, and the share of that time in which it is clearly heard."""
    n = min(len(s.bands), len(rest))
    on = s.sounding()[:n]
    if not on.any():
        return -99.0, 0.0
    v = s.bands[:n] * 10 ** (gain / 10)
    floor = 1e-6 * max(float(v.max()), float(rest[:n].max())) + 1e-15  # 60 dB under the loudest place nothing is heard, so an empty band is no draw
    d = np.maximum(-60, 10 * np.log10((v[on] + 1e-15) / (rest[:n][on] + floor)))
    d = np.sort(d, axis=1)[:, -3:].mean(1)
    return round(float(np.median(d)), 1), round(float((d > 3).mean()), 2)


def _sum(stems: Sequence[Stem], gains: dict[str, float], but: str | None = None) -> np.ndarray:
    n = min(len(s.bands) for s in stems)
    return sum((s.bands[:n] * 10 ** (gains.get(s.name, 0) / 10) for s in stems if s.name != but), np.zeros((n, len(EDGES) - 1)))


def _peak(stems: Sequence[Stem], gains: dict[str, float]) -> float:
    n = min(len(s.peaks) for s in stems)
    p = sum(s.peaks[:n] * 10 ** (gains.get(s.name, 0) / 20) for s in stems)
    return round(float(20 * np.log10(p.max(initial=0) + 1e-6)), 1)


def _ok(what: str, h: tuple[float, float]) -> bool:
    return what == "background" or (h[0] >= TARGET[what][0] and h[1] >= TARGET[what][1])


def balance(stems: list[Stem], fixed: str | None = None, levels: dict[str, dict] | None = None, sounds: Sequence[str] = ()) -> dict:
    """`fixed` names a stem that is the sum of all other tracks and cannot be changed as one. `levels`: strips of Scaler's mixer by name."""
    levels = levels or {}
    kinds = {s.name: "background" if s.name == fixed else kind(role_of(s.name, s.notes)) for s in stems}
    if "lead" not in kinds.values() and not fixed:  # nobody is called melody: the highest single voice leads
        up = [s for s in stems if kinds[s.name] == "voice" and s.notes]
        if up:
            kinds[max(up, key=lambda s: sum(n.pitch for n in s.notes) / len(s.notes)).name] = "lead"
    rows, warnings, new = {}, [], {}
    for s in stems:
        if s.name == fixed:
            continue
        now, what = levels.get(s.name, {}), kinds[s.name]
        row = rows[s.name] = {"part": what, **{k: now[k] for k in ("sound", "volume_db", "pan") if k in now}}
        if s.silent:
            warnings.append(f"'{s.name}' makes no sound at all")
            row["silent"] = True
            continue
        fall, beat = dies_away(s), pulses(s)
        if what != "background":
            h = heard(s, _sum(stems, {}, s.name))
            row.update(above_the_rest_db=h[0], heard_share=h[1], heard=_ok(what, h))
            if not row["heard"]:
                warnings.append(f"'{s.name}' is masked: {h[0]:+.0f} dB against everything else, clearly heard {round(100 * h[1])} % of the time")
            if fall is not None and fall > STRUCK_DB and role_of(s.name, s.notes) not in SEQUENCES:
                row["notes_fall_db"] = fall
                warnings.append(f"'{s.name}' has a struck sound: long notes fall by {fall:.0f} dB, only their beginnings remain")
                new[s.name] = "lead"
        if beat is not None and beat > PULSES_PER_MINUTE and what == "background":
            row["pulses_per_minute"] = beat
            warnings.append(f"'{s.name}' throbs inside its long notes ({beat:.0f} jumps per minute)")
            new.setdefault(s.name, "long")
        first = min((a for a, _ in s.spans()), default=0)
        if what == "lead" and first > 20:
            row["enters_at_seconds"] = round(first, 1)
    peak = _peak(stems, {})
    if peak > -.5:
        warnings.append(f"the mix may clip (peaks add up to {peak:+.1f} dBFS at most)")
    volumes, solved = faders(stems, kinds, fixed, levels)
    masked = [k for k, r in rows.items() if r.get("heard") is False]
    if not solved:
        for k in masked:
            if kinds[k] == "lead":
                new.setdefault(k, "lead")
    taken, change = set(sounds) | {v.get("sound") for v in levels.values()}, {}
    for k, use in new.items():
        x = next((x for x in STEADY[use] if x not in taken), None)
        if x and (kinds[k] == "lead" or use == "long"):
            change[k] = x
            taken.add(x)
    out = {"ok": not warnings, "tracks": rows, "warnings": warnings, "peak_at_most_dbfs": peak}
    if change:  # another sound has another loudness: levels only after it was measured
        out["suggestion"] = {"sounds": change}
    elif volumes and (masked or peak > -.5):
        out["suggestion"] = {"volumes_db": volumes, "enough": solved}
    return out


def faders(stems: list[Stem], kinds: dict[str, str], fixed: str | None, levels: dict[str, dict]) -> tuple[dict[str, float], bool]:
    """Faders at which every voice is heard: masked voices up, background down, the whole as loud as before and without clipping."""
    live = [s for s in stems if not s.silent]
    g, order = {s.name: 0.0 for s in live}, sorted((s for s in live if kinds[s.name] != "background"), key=lambda s: kinds[s.name] != "lead")
    fader = lambda n: float(levels.get(n, {}).get("volume_db", 0.0))
    test = lambda: {s.name: _ok(kinds[s.name], heard(s, _sum(live, g, s.name), g[s.name])) for s in order}
    solved = False
    for i in range(60):
        state = test()
        if all(state.values()):
            solved = True
            break
        s = next(s for s in order if not state[s.name])
        up = g[s.name] < 8 and fader(s.name) + g[s.name] < 12
        low = [x.name for x in live if kinds[x.name] == "background" and x.name != fixed and g[x.name] > -14]
        if up and (i % 2 == 0 or not low):
            g[s.name] += 1
        elif low:
            for n in low:
                g[n] -= 1
        else:
            break
    if not live or not any(g.values()) and _peak(live, g) <= -.5:
        return {}, solved
    if fixed is None:
        e = lambda x: float(_sum(live, x).sum()) + 1e-12
        same = 10 * np.log10(e({}) / e(g))
        room = min([same] + [12 - fader(n) - v for n, v in g.items()])
        room = min(room, -1.5 - _peak(live, g))
        g = {n: v + room for n, v in g.items()}
    return {n: round(min(12.0, max(-96.0, fader(n) + v)) * 2) / 2 for n, v in g.items() if n != fixed and abs(v) >= .5}, solved
