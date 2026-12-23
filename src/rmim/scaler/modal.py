"""Modal harmony: which collections and sonorities a mode offers, and how strongly a tonal centre is really heard.

Darkness is not automatic dissonance: `sonorities` ranks chords by the task's own dissonance limit, and a Locrian centre
is supported by duration, bass, melodic return and the bII -> i step instead of the perfect fifth it does not have.
"""
from __future__ import annotations

from typing import Sequence

from ..theory.core import CHORD_TEMPLATES, CHARACTERISTIC_DEGREE, Chord, Note, Scale, TimedChord, dissonance, mode_intervals, note_name, prefers_flats, register_mode

DARK_MODES = ["natural_minor", "phrygian", "locrian", "dorian", "harmonic_minor", "melodic_minor", "phrygian_dominant", "hungarian_minor", "neapolitan_minor",
              "double_harmonic", "octatonic", "octatonic_hw", "whole_tone"]

# lower = darker: sum of alterations against the natural minor, the usual "brightness" order of the church modes
TRIADS = {"m", "", "dim", "aug"}


def brightness(mode: str) -> float:
    """Mean pitch height of the mode's degrees; Locrian < Phrygian < Aeolian < Dorian ..."""
    iv = mode_intervals(mode)
    return round(sum(iv) / len(iv) - 6 * (len(iv) - 1) / len(iv), 3)


def tonic_chord(scale: Scale, open_fifth: bool = False) -> Chord:
    """The mode's own tonic sonority: minor, major, diminished (Locrian) or a bare fifth. Never invents a perfect fifth."""
    iv = set(scale.intervals)
    if 7 in iv:
        if open_fifth or not ({3, 4} & iv):
            return Chord(scale.root, "5")
        return Chord(scale.root, "m" if 3 in iv else "")
    if 3 in iv and 6 in iv:
        return Chord(scale.root, "dim")
    if 4 in iv and 8 in iv:
        return Chord(scale.root, "aug")
    return Chord(scale.root, "sus4" if {5, 7} <= iv else "dim" if 3 in iv else "aug")


def chords_in(pcs: Sequence[int], qualities: Sequence[str] = ("m", "", "dim")) -> list[Chord]:
    s = {p % 12 for p in pcs}
    return [Chord(r, q) for r in sorted(s) for q in qualities if {(r + i) % 12 for i in CHORD_TEMPLATES[q]} <= s]


def cadence(scale: Scale) -> list[Chord]:
    """A two-chord confirmation that belongs to the mode itself: bII-i, bVII-i, iv-i, V-i ..."""
    iv, r = set(scale.intervals), scale.root
    pool = {c.root: c for c in reversed(chords_in(scale.pcs))}
    order = [11, 1, 10, 5, 8] if 11 in iv and 7 in iv else [1, 10, 5, 8] if 1 in iv else [10, 5, 7, 8, 2]
    if 11 in iv and 7 in iv and (r + 7) % 12 in pool:
        return [pool[(r + 7) % 12], tonic_chord(scale)]
    for o in order:
        c = pool.get((r + o) % 12)
        if c:
            return [c, tonic_chord(scale)]
    return [tonic_chord(scale)]


def characteristic(scale: Scale) -> int | None:
    d = CHARACTERISTIC_DEGREE.get(scale.mode)
    return None if d is None else (scale.root + d) % 12


def color_quality(chord: Chord, scale: Scale, colour: str) -> Chord:
    """Recolour a triad inside the local collection: no third, added second, quartal, extended ... Returns it unchanged if the mode has no such chord."""
    want = {"no_third": ["5"], "add2": ["madd9", "add9", "sus2"], "sus": ["sus4", "sus2"], "quartal": ["quartal"], "extended": ["m9", "m7", "maj7", "m7b5", "7"],
            "cluster": ["cluster", "m(b9)"], "minor_major": ["mMaj7"]}.get(colour)
    if want is None:
        raise KeyError(f"unknown colour '{colour}'")
    for q in want:
        c = Chord(chord.root, q, chord.bass)
        if q not in ("add9",) or chord.quality == "":
            if set(c.pcs) <= set(scale.pcs):
                return c
    return chord


# --------------------------------------------------------------------------------------- what is heard
def pitch_weights(notes: Sequence[Note], start: float, end: float) -> tuple[list[float], list[float]]:
    """(all voices, lowest voice) duration weight per pitch class inside a window."""
    allv, low = [0.0] * 12, [0.0] * 12
    ns = [(max(n.start, start), min(n.end, end), n.pitch) for n in notes if n.start < end - 1e-6 and n.end > start + 1e-6]
    for a, b, p in ns:
        allv[p % 12] += b - a
    cuts = sorted({x for a, b, _ in ns for x in (a, b)})
    for a, b in zip(cuts, cuts[1:]):
        here = [p for x, y, p in ns if x <= a + 1e-9 and y >= b - 1e-9]
        if here:
            low[min(here) % 12] += b - a
    return allv, low


def centre_strength(notes: Sequence[Note], scale: Scale, start: float, end: float) -> dict:
    """0..1: how clearly `scale.root` with this mode is the centre of a window. Works for modes without a perfect fifth."""
    allv, low = pitch_weights(notes, start, end)
    tot, lowt = sum(allv), sum(low)
    if tot <= 0:
        return {"strength": 0.0, "in_mode": 0.0, "root_share": 0.0, "bass_root": 0.0, "ends_on_root": 0.0, "characteristic": 0.0, "rival": None}
    r = scale.root
    in_mode = sum(allv[p] for p in scale.pcs) / tot
    share = allv[r] / tot
    bass = low[r] / lowt if lowt else 0.0
    last = max((n.end for n in notes if n.start < end - 1e-6), default=end)
    tail = [n for n in notes if n.end > min(last, end) - 1e-3 and n.start < end - 1e-6]
    ends = 1.0 if tail and min(n.pitch for n in tail) % 12 == r else .5 if any(n.pitch % 12 == r for n in tail) else 0.0
    ch = characteristic(scale)
    chs = 1.0 if ch is None else min(1.0, allv[ch] / tot / .06)
    rival = max((p for p in range(12) if p != r), key=lambda p: low[p] * 1.5 / max(lowt, 1e-9) + allv[p] / tot)
    rival_w = low[rival] / max(lowt, 1e-9)
    s = .34 * in_mode ** 3 + .2 * min(1.0, share / .22) + .24 * min(1.0, bass / .5) + .12 * ends + .10 * chs
    if rival_w > bass:
        s *= .85
    return {"strength": round(min(1.0, s), 3), "in_mode": round(in_mode, 3), "root_share": round(share, 3), "bass_root": round(bass, 3), "ends_on_root": ends,
            "characteristic": round(chs, 3), "rival": note_name(rival, prefers_flats(r, scale.mode), False)}


def centre_formed(notes: Sequence[Note], src: Scale, dst: Scale, start: float, end: float, threshold: float = .62) -> dict:
    """Did the new centre really appear? It must be strong by itself AND stronger than the old one."""
    d, s = centre_strength(notes, dst, start, end), centre_strength(notes, src, start, end)
    ok = d["strength"] >= threshold and d["strength"] > s["strength"] + .03
    why = [] if ok else [w for c, w in [
        (d["in_mode"] < .85, f"only {d['in_mode']:.0%} of the sound belongs to {dst.name()}"), (d["bass_root"] < .3, "the new root is rarely in the bass"),
        (d["ends_on_root"] < 1, "the window does not end on the new root"), (d["strength"] <= s["strength"] + .03, f"{src.name()} is still as strong")] if c]
    return {"formed": ok, "target": d, "source": s, "threshold": threshold, "reasons": why}


def map_degree(pitch: int, src: Scale, dst: Scale, near: int | None = None) -> int:
    """The same scale degree in another mode, in the nearest octave: how a motif survives a modulation."""
    base = src.snap(pitch)
    d = src.degree_of(base) or 0
    alter = pitch - base
    d = round(d * dst.size / src.size) if dst.size != src.size else d
    return dst.degree_pitch(d % dst.size, near if near is not None else pitch) + alter


def describe(chords: Sequence[TimedChord]) -> str:
    return " - ".join(c.chord.symbol(True) for c in chords)


def custom_mode(name: str, intervals: Sequence[int]) -> dict:
    """Register a user scale for this session of the server."""
    key = name.strip().lower().replace(" ", "_").replace("-", "_")
    register_mode(key, intervals)
    s = Scale(0, key)
    return {"mode": key, "intervals": list(s.intervals), "brightness": brightness(key), "tonic": tonic_chord(s).symbol(), "tertian_chords_on_C": [c.symbol(True) for c in chords_in(s.pcs)],
            "roughness_of_whole_mode": round(dissonance([60 + i for i in s.intervals]), 3)}
