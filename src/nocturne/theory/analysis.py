"""Melody / material analysis: mode detection with ambiguity, phrase segmentation, motif finding.

Mode detection weights each note by duration, metric accent and phrase position instead of
just counting pitch classes, then reports several ranked hypotheses with a confidence.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Sequence

from .core import (CHARACTERISTIC_DEGREE, Note, Scale, all_modes, mode_intervals, note_name, notes_from,
                   prefers_flats)


def metric_weight(t: float, meter_num: int = 4, beat_unit: float = 1.0) -> float:
    """Accent of an onset (t in quarter-note beats). Downbeat 1, strong beat .8, beat .6, offbeat .35..."""
    bar_len = meter_num * beat_unit
    pos = t % bar_len
    if abs(pos) < 1e-6 or abs(pos - bar_len) < 1e-6:
        return 1.0
    if meter_num in (4, 6, 12) and abs(pos - bar_len / 2) < 1e-6:
        return 0.8
    if abs(pos / beat_unit - round(pos / beat_unit)) < 1e-6:
        return 0.6
    if abs(pos * 2 / beat_unit - round(pos * 2 / beat_unit)) < 1e-6:
        return 0.38
    return 0.22


def segment_phrases(notes: Sequence[Note], meter_num: int = 4, gap: float = 0.75, max_bars: int = 4) -> list[list[Note]]:
    """Split a monophonic line at rests >= gap beats, long notes after which motion restarts, or every max_bars."""
    ns = notes_from(notes)
    phrases: list[list[Note]] = []
    cur: list[Note] = []
    bar_len = meter_num
    for i, n in enumerate(ns):
        if cur:
            prev = cur[-1]
            rest = n.start - prev.end
            too_long = (n.start - cur[0].start) >= max_bars * bar_len - 1e-6
            long_tail = prev.duration >= 2 * bar_len / 4 and rest >= 0 and metric_weight(n.start, meter_num) >= .8
            if rest >= gap or too_long or long_tail:
                phrases.append(cur)
                cur = []
        cur.append(n)
    if cur:
        phrases.append(cur)
    return phrases


def weighted_pc_histogram(notes: Sequence[Note], meter_num: int = 4) -> tuple[list[float], dict]:
    ns = notes_from(notes)
    hist = [0.0] * 12
    evidence = {"phrase_finals": [], "first": None, "last": None, "longest": None}
    if not ns:
        return hist, evidence
    phrases = segment_phrases(ns, meter_num)
    finals = {id(p[-1]) for p in phrases}
    for n in ns:
        w = (0.35 + min(n.duration, 4.0)) * metric_weight(n.start, meter_num)
        if id(n) in finals:
            w *= 1.8
        hist[n.pitch % 12] += w
    evidence["phrase_finals"] = [p[-1].pitch % 12 for p in phrases]
    evidence["first"] = ns[0].pitch % 12
    evidence["last"] = ns[-1].pitch % 12
    evidence["longest"] = max(ns, key=lambda n: (n.duration, -n.start)).pitch % 12
    lowest = min(ns, key=lambda n: n.pitch)
    evidence["lowest"] = lowest.pitch % 12
    return hist, evidence


def _profile(mode: str) -> list[float]:
    iv = mode_intervals(mode)
    prof = [0.0] * 12
    for i in iv:
        prof[i] = 2.2
    prof[0] = 6.0
    if 7 in iv:
        prof[7] = 4.2
    for third in (3, 4):
        if third in iv:
            prof[third] = 3.6
    ch = CHARACTERISTIC_DEGREE.get(mode)
    if ch is not None and ch in iv:
        prof[ch] = max(prof[ch], 3.0)
    return prof


def _pearson(a: Sequence[float], b: Sequence[float]) -> float:
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    da = math.sqrt(sum((x - ma) ** 2 for x in a))
    db = math.sqrt(sum((y - mb) ** 2 for y in b))
    return 0.0 if da == 0 or db == 0 else num / (da * db)


@dataclass
class ModeHypothesis:
    root: int
    mode: str
    score: float
    confidence: float
    out_of_scale_weight: float
    reasons: list[str]

    @property
    def scale(self) -> Scale:
        return Scale(self.root, self.mode)

    def as_dict(self) -> dict:
        return {"root": note_name(self.root, prefers_flats(self.root, self.mode), False), "root_pc": self.root,
                "mode": self.mode, "name": self.scale.name(), "confidence": round(self.confidence, 3),
                "score": round(self.score, 4), "out_of_scale_weight": round(self.out_of_scale_weight, 3),
                "reasons": self.reasons}


def detect_modes(notes: Sequence[Note], meter_num: int = 4, top: int = 5, candidate_modes: Sequence[str] | None = None,
                 style_bias: dict[str, float] | None = None, chords_pcs: Sequence[Sequence[int]] | None = None) -> list[ModeHypothesis]:
    """Rank (root, mode) hypotheses. Returns several with softmax confidences (ambiguity is preserved)."""
    hist, ev = weighted_pc_histogram(notes, meter_num)
    if chords_pcs:
        for cp in chords_pcs:
            for p in cp:
                hist[p % 12] += 0.8
    total = sum(hist) or 1.0
    present = {i for i, h in enumerate(hist) if h > 0}
    modes = list(candidate_modes) if candidate_modes else all_modes()
    hyps: list[ModeHypothesis] = []
    for mode in modes:
        prof = _profile(mode)
        iv = set(mode_intervals(mode))
        for r in range(12):
            rot = [hist[(r + i) % 12] for i in range(12)]
            corr = _pearson(rot, prof)
            outside = sum(rot[i] for i in range(12) if i not in iv) / total
            reasons = []
            s = corr - 1.6 * outside
            # tonic evidence
            if ev["last"] == r:
                s += .16; reasons.append("ends on the centre")
            finals = ev["phrase_finals"]
            if finals:
                fr = sum(1 for f in finals if f == r) / len(finals)
                s += .22 * fr
                if fr >= .5:
                    reasons.append(f"{int(fr*100)}% of phrases end on the centre")
            if ev["first"] == r:
                s += .05
            if ev["longest"] == r:
                s += .06; reasons.append("longest note is the centre")
            if ev.get("lowest") == r:
                s += .04
            ch = CHARACTERISTIC_DEGREE.get(mode)
            if ch is not None and rot[ch] > 0:
                s += .05; reasons.append(f"characteristic degree ({ch} semitones) present")
            # penalise exotic/large modes slightly when the evidence does not require them (parsimony)
            unused = len(iv - {(p - r) % 12 for p in present})
            s -= .018 * unused
            if mode in ("chromatic",):
                s -= .5
            if style_bias:
                s += style_bias.get(mode, 0.0)
            if outside > 0:
                reasons.append(f"{outside*100:.0f}% weighted material outside the mode")
            hyps.append(ModeHypothesis(r, mode, s, 0.0, outside, reasons))
    hyps.sort(key=lambda h: h.score, reverse=True)
    # de-duplicate identical pc-sets with same root (e.g. aliases)
    seen = set()
    uniq = []
    for h in hyps:
        key = (h.root, tuple(sorted(h.scale.pcs)))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(h)
    best = uniq[: max(top, 1) * 3]
    temp = 0.07
    mx = best[0].score
    exps = [math.exp((h.score - mx) / temp) for h in best]
    z = sum(exps)
    for h, e in zip(best, exps):
        h.confidence = e / z
    return best[:top]


def analyze_melody(notes: Sequence[Note], meter_num: int = 4) -> dict:
    ns = notes_from(notes)
    if not ns:
        return {"note_count": 0}
    pitches = [n.pitch for n in ns]
    ints = [b.pitch - a.pitch for a, b in zip(ns, ns[1:])]
    steps = sum(1 for i in ints if 0 < abs(i) <= 2)
    leaps = sum(1 for i in ints if abs(i) > 4)
    rep = sum(1 for i in ints if i == 0)
    phrases = segment_phrases(ns, meter_num)
    contour = []
    for p in phrases:
        a, b = p[0].pitch, p[-1].pitch
        peak = max(p, key=lambda n: n.pitch)
        contour.append({"start": p[0].start, "end": p[-1].end, "notes": len(p), "direction": "up" if b > a else "down" if b < a else "level",
                        "peak": peak.pitch, "peak_position": round((peak.start - p[0].start) / max(1e-6, p[-1].end - p[0].start), 2)})
    climax = max(ns, key=lambda n: (n.pitch, n.duration))
    return {
        "note_count": len(ns), "range": [min(pitches), max(pitches)], "ambitus": max(pitches) - min(pitches),
        "length_beats": ns[-1].end - ns[0].start, "stepwise_ratio": round(steps / max(1, len(ints)), 3),
        "leap_ratio": round(leaps / max(1, len(ints)), 3), "repeat_ratio": round(rep / max(1, len(ints)), 3),
        "interval_histogram": dict(Counter(ints).most_common(10)), "phrases": contour,
        "climax": {"pitch": climax.pitch, "start": climax.start},
        "is_monophonic": all(b.start >= a.end - 1e-6 for a, b in zip(ns, ns[1:])),
        "modes": [h.as_dict() for h in detect_modes(ns, meter_num, top=5)],
        "motifs": find_motifs(ns),
    }


def find_motifs(notes: Sequence[Note], min_len: int = 3, max_len: int = 6) -> list[dict]:
    """Repeated interval+rhythm patterns (transposition-invariant)."""
    ns = notes_from(notes)
    out = []
    seen = set()
    for L in range(max_len, min_len - 1, -1):
        sigs: dict[tuple, list[int]] = {}
        for i in range(len(ns) - L + 1):
            seg = ns[i:i + L]
            sig = tuple((seg[k + 1].pitch - seg[k].pitch, round(seg[k + 1].start - seg[k].start, 3)) for k in range(L - 1))
            sigs.setdefault(sig, []).append(i)
        for sig, idx in sigs.items():
            # non-overlapping occurrences
            occ = []
            for i in idx:
                if not occ or i >= occ[-1] + L:
                    occ.append(i)
            if len(occ) >= 2 and not any(i in seen for i in occ):
                out.append({"length": L, "intervals": [s[0] for s in sig], "ioi": [s[1] for s in sig],
                            "occurrences": [ns[i].start for i in occ]})
                for i in occ:
                    seen.add(i)
    return out[:8]
