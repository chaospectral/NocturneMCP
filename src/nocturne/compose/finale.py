"""A finale in the manner of the Berlin school that gets faster, denser and more threatening: sequence, bass, drums and the tempo they stand on.

From a song of 2026-12-26 whose last third had to be 'faster and more frightening'. What carried it there:
* density and tempo rise together, the threat comes from short minor-second neighbours on weak steps, never from held dissonances;
* only minor chords near the end;
* fear needs contrast: a false calm (heartbeat, thin sequence) and one bar of almost nothing before the last attack did more than another decibel."""
from __future__ import annotations

import math
import random
from typing import Sequence

from ..theory.core import Note, parse_chord

# L root, O its octave, F fifth, t third, 3 third an octave up, b the threatening neighbour, T fifth an octave up; two bars of sixteenths
LEVELS = ("L...L...L.b.L..." "L...L...L.F.t...", "L.L.F.L.b.L.F.t." "L.L.F.L.b.L.t.b.", "L.LLF.L.L.LLb.F." "L.LLO.L.L.LLF.t.", "L.LLO.LbL.LLF.Lt" "L.LLO.LbL.LL3.FL", "LLOLLbLFLLOLFLtL" "LLOLLbLFLL3LOLFb",
          "LLOLbLOLLFLOL3Lb" "LLOLbLOLLTL3LOLF", "LOLbLTLOL3LFLObL" "LOLbLTL3LOLTLFLb", "LObOLTbTL3bOLTOb" "LTbTL3TbLObT3TOb", "LTOTLbT3LTbTL3TO" "LbTOL3TbLTOT3bTb")
BASS = ("R-.RR-R-R-.RF-U-" "R-.RR-R-R-.RU-F-", "R-RRR-RRR-RRF-RU" "R-RRR-RRR-RRU-FR")
DRUMS = (0, .03, .1, .19, .31, .44, .56, .69)  # share of the way at which the drums reach their next stage
ACCENT = {0: 18, 6: 18, 11: 18, 3: 12, 8: 12, 14: 12}


def _tones(chord: str, low: int, scale: set[int] | None) -> dict[str, int]:
    c = parse_chord(chord)
    pcs = {(p - c.root) % 12 for p in c.pcs}
    root = low + (c.root - low) % 12
    third = next((i for i in (3, 4) if i in pcs), 7)
    fifth = next((i for i in (7, 6, 8) if i in pcs), 7)
    near = next((i for i in (1, fifth + 1) if scale is None or (root + i) % 12 in scale), None)
    return {"L": root, "O": root + 12, "F": root + fifth, "t": root + third, "3": root + 12 + third, "T": root + 12 + fifth, "b": root + (near if near is not None else fifth), "bass": 24 + (c.root - 24) % 12, "minor": 3 in pcs}


def tempo(first: int, end: int, start_bpm: float, end_bpm: float, after_bpm: float | None) -> list[dict]:
    """The same ratio in every bar: a rise in equal steps of bpm seems to slow down towards its end."""
    n = max(1, round((end - first) / 8))
    out = [{"bar": round(first + (end - first) * i / n), "bpm": round(start_bpm * (end_bpm / start_bpm) ** (i / n), 1)} for i in range(n + 1)]
    return out + ([{"bar": end + 1, "bpm": after_bpm}] if after_bpm else [])


def steps(edges: Sequence[int], start_bpm: float, end_bpm: float, hold_s: float = 30, ramp_bars: int = 1, hold_first: bool = False, meter: int = 4) -> list[dict]:
    """A stair instead of a slope: the tempo rises, stays for about hold_s seconds, rises again. edges = bars where something begins in the arrangement, the last one = the bar behind the end; the stair takes those
    whose distance fits best. Equal ratios. hold_first: the first stage still has start_bpm, else the first rise is reached at edges[0]."""
    es = sorted({int(e) for e in edges})
    if len(es) < 2 or es[0] < 1:
        raise ValueError("bars = the places where the tempo may change, and the bar behind the end")
    if not hold_s > 0 or ramp_bars < 0:
        raise ValueError("hold_s above 0, ramp_bars 0 or more")
    if not hold_first and es[0] <= ramp_bars:
        raise ValueError(f"the first rise needs {ramp_bars} bars before it: begin at bar {ramp_bars + 1} or later")
    best = None
    for n in range(1, len(es)):  # n rises
        bpm = [start_bpm * (end_bpm / start_bpm) ** (i / n) for i in range(0 if hold_first else 1, n + 1)]
        if len(bpm) > len(es) - 1:
            break
        cost: dict[int, tuple[float, list[int]]] = {0: (0.0, [0])}  # reached edge -> cost, way
        for v in bpm:
            new: dict[int, tuple[float, list[int]]] = {}
            for j, (c, way) in cost.items():
                for k in range(j + 1, len(es)):
                    if es[k] - es[j] <= ramp_bars:  # nothing would be left to hold
                        continue
                    d = c + math.log((es[k] - es[j]) * meter * 60 / v / hold_s) ** 2
                    if k not in new or d < new[k][0]:
                        new[k] = (d, [*way, k])
            cost = new
        if (end := cost.get(len(es) - 1)) and (best is None or end[0] / len(bpm) < best[0] - 1e-9):
            best = (end[0] / len(bpm), bpm, [es[i] for i in end[1]])
    if best is None:
        raise ValueError("the bars lie too close together for a rise and a stage")
    return [{"bar": a, "bars": z - a, "bpm": round(v, 1)} for v, a, z in zip(best[1], best[2], best[2][1:])]


def step_points(stages: Sequence[dict], start_bpm: float, ramp_bars: int = 1, after_bpm: float | None = None) -> list[dict]:
    """Points for the tempo track: each stage flat, the rise in the last ramp_bars before it (0 = at once)."""
    out: list[dict] = []
    now = start_bpm
    for s in stages:
        if s["bpm"] == now:
            out.append({"bar": s["bar"], "bpm": now})
            continue
        if ramp_bars:
            if not out or out[-1]["bar"] < s["bar"] - ramp_bars:
                out.append({"bar": s["bar"] - ramp_bars, "bpm": now})
            out.append({"bar": s["bar"], "bpm": s["bpm"]})
        else:
            out.append({"bar": s["bar"], "bpm": s["bpm"], "jump": True})
        now = s["bpm"]
    end = stages[-1]["bar"] + stages[-1]["bars"]
    return out + ([{"bar": end, "bpm": now}, {"bar": end + 1, "bpm": after_bpm}] if after_bpm else [])


def build(chords: Sequence[dict], calm: Sequence[dict] = (), breath: Sequence[int] = (), low: int = 38, bass_from: float = .56, scale: set[int] | None = None, seed: int = 21) -> dict:
    """chords = [{bar, bars, chord}] without holes, 4/4; calm = [{bar, bars}]; breath = single bars of near silence. Notes in beats, 0 = bar 1."""
    cs = sorted(chords, key=lambda c: c["bar"])
    if not cs or any(c["bar"] != int(c["bar"]) or c["bars"] != int(c["bars"]) or c["bars"] < 1 or c["bar"] < 1 for c in cs):
        raise ValueError("chords = [{bar, bars, chord}] in whole bars")
    for a, b in zip(cs, cs[1:]):
        if a["bar"] + a["bars"] != b["bar"]:
            raise ValueError(f"the chords leave a hole or overlap at bar {b['bar']}")
    first, end = int(cs[0]["bar"]), int(cs[-1]["bar"] + cs[-1]["bars"])
    if end - first < 16:
        raise ValueError("a finale that grows needs 16 bars or more")
    if not 24 <= low <= 60 or not 0 <= bass_from <= 1:
        raise ValueError("low 24..60, bass_from 0..1 (share of the finale)")
    quiet = {int(c["bar"]) + i for c in calm for i in range(int(c["bars"]))}
    stop = {int(b) for b in breath}
    if bad := sorted(b for b in quiet | stop if not first < b < end - 1):
        raise ValueError(f"calm and breath lie inside the finale, not at its edges: {bad}")
    if quiet & stop:
        raise ValueError(f"bars {sorted(quiet & stop)} are calm and breath at once")
    rng = random.Random(seed)
    where = {b: c["chord"] for c in cs for b in range(int(c["bar"]), int(c["bar"] + c["bars"]))}
    seq: list[Note] = []
    bass: list[Note] = []
    drums: list[Note] = []
    cuts: list[dict] = []
    stages, last = [], None

    def hit(bar: int, step: float, pitch: int, vel: float) -> None:
        drums.append(Note(pitch, max(0.0, (bar - 1) * 4 + step / 4 + rng.uniform(-.008, .01)), .12, max(20, min(118, round(vel) + rng.randint(-4, 4)))))
    for bar in range(first, end):
        x = (bar - first) / (end - first)
        t, half, beat = _tones(where[bar], low, scale), (bar - first) % 2, (bar - 1) * 4
        kind = "breath" if bar in stop else "calm" if bar in quiet else "drive"
        level = 0 if kind == "calm" else min(len(LEVELS) - 1, int(x * len(LEVELS)))
        back = kind == "drive" and (bar - 1 in quiet or bar - 1 in stop)
        key = (where[bar], kind, level, kind == "drive" and x >= bass_from, x >= .69)
        if key != last or cuts[-1]["bars"] == 8:
            cuts.append({"bar": bar, "bars": 0, "chord": where[bar]})
            stages.append({"bar": bar, "kind": kind, "density": level + 1 if kind != "breath" else 0})
            last = key
        cuts[-1]["bars"] += 1
        if kind != "breath":
            vel, gate = (44 if kind == "calm" else 60 + 46 * x), .42 if level < 3 else .5 if level < 6 else .55
            for k, c in enumerate(LEVELS[level][16 * half:16 * half + 16]):
                if c != ".":
                    seq.append(Note(t[c], beat + k / 4, gate / 4, min(124, round(vel + ACCENT.get(k, 0) * (.5 if kind == "calm" else 1) + (5 if c in "T3b" else 0)))))
        if kind == "drive" and x >= bass_from:
            row, k = BASS[x >= .69][16 * half:16 * half + 16], 0
            tone = {"R": t["bass"], "F": t["bass"] + t["F"] - t["L"], "U": t["bass"] + 12}
            while k < 16:
                if row[k] in tone:
                    size = 2 if k < 15 and row[k + 1] == "-" else 1
                    bass.append(Note(tone[row[k]], beat + k / 4, (size - .2) / 4, min(118, round(80 + 24 * x + (12 if k % 8 == 0 else 6 if k % 4 == 0 else 0)))))
                k += 1
        if kind == "breath":
            hit(bar, 0, 36, 104)
            hit(bar, 0, 41, 100)
            continue
        if kind == "calm":  # a heartbeat
            hit(bar, 0, 36, 84)
            hit(bar, 3, 36, 62)
            continue
        s, fill = max(i for i, a in enumerate(DRUMS) if x >= a), (bar - first) % 4 == 3
        roll = end - bar <= 4
        if s < 3:
            hits = [[(0, 41, 48), (3, 41, 36)], [(0, 41, 62), (3, 43, 46), (8, 41, 56), (11, 43, 42)], [(0, 41, 70), (3, 43, 52), (6, 43, 60), (8, 41, 66), (11, 43, 50), (14, 45, 58)]][s]
        else:
            use = (0, 2, 3, 6, 8, 10, 11, 14) if s == 3 else range(16)
            hits = [(k, 41 if k % 8 == 0 or s == 7 and k % 4 == 0 else 45 if k in (6, 14) and s > 3 else 43, (76 + 5 * (s - 3)) if k % 8 == 0 else (64 + 5 * (s - 3)) if k in (3, 6, 11, 14) else 44 + 4 * (s - 3)) for k in use]
        if s == 4:
            hits += [(0, 36, 82)] + ([(8, 36, 78)] if x > .37 else [])
        elif s in (5, 6):
            hits += [(k, 36, 88 + 8 * (s - 5)) for k in (0, 4, 8, 12)]
        elif s == 7:
            hits += [(k, 36, 102 if k % 4 == 0 else 84) for k in (range(0, 16, 2) if roll else (0, 3, 4, 6, 8, 11, 12, 14))]
        if roll:
            hits += [(k, 38, 62 + ((bar - end + 4) * 16 + k) * .8) for k in range(16)]
        elif s >= 6:
            hits += [(4, 38, 98), (12, 38, 102)] + ([(7, 38, 54), (9, 38, 56)] if bar % 2 or s == 7 else [])
        if fill and s >= 2 and not roll:
            hits = [h for h in hits if h[0] < 12 or h[1] == 36] + [(12, 48, 72 + 4 * (s - 2)), (13, 47, 66 + 4 * (s - 2)), (14, 45, 74 + 4 * (s - 2)), (15, 41, 80 + 4 * (s - 2))]
        if s >= 6 and (bar == int(cuts[-1]["bar"]) and cuts[-1]["bars"] == 1 or back):
            hits.append((0, 57, 106 if back else 96))
        for h in hits:
            hit(bar, *h)
    for pitch, v in ((36, 112), (41, 112), (57, 110), (49, 104)):
        hit(end, 0, pitch, v)
    return {"sequence": seq, "bass": bass, "drums": sorted(drums, key=lambda n: (n.start, n.pitch)), "pattern_chords": cuts, "stages": stages, "first_bar": first, "end_bar": end,
            "not_minor": sorted({f"bar {c['bar']} {c['chord']}" for c in cs if not _tones(c["chord"], low, scale)["minor"]})}
