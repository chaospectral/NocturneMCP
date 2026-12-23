"""MIDI performance: scale lock, white-keys mode, stuck-note-safe stream mapping and quantization.

`ScaleMapper` is the reference implementation of the logic that the REAPER JSFX
(lua/../jsfx/RMIM_ScaleMapper.jsfx) runs live; both are tested against the same vectors.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from ..theory.core import Note, Scale, mode_intervals, notes_from

WHITE_PCS = (0, 2, 4, 5, 7, 9, 11)
MAP_MODES = ["chromatic", "lock_nearest", "lock_down", "lock_up", "lock_block", "white_keys", "custom"]


@dataclass
class ScaleMapper:
    root: int = 2
    mode: str = "phrygian"
    map_mode: str = "white_keys"  # see MAP_MODES
    anchor: int = 60  # white key that maps to the tonal centre (C4 by default)
    custom_map: dict[int, int] = field(default_factory=dict)  # pc -> semitone offset
    held: dict[tuple[int, int], int] = field(default_factory=dict)  # (channel, input note) -> output note
    sustain: dict[int, bool] = field(default_factory=dict)

    def set_scale(self, root: int, mode: str) -> list[tuple]:
        """Changing the scale never strands notes: held notes keep their original mapping until released."""
        self.root, self.mode = root % 12, mode
        return []

    def map_note(self, note: int) -> int | None:
        sc = Scale(self.root, self.mode)
        if self.map_mode == "chromatic":
            return note
        if self.map_mode == "lock_nearest":
            return sc.snap(note, 0)
        if self.map_mode == "lock_down":
            return sc.snap(note, -1)
        if self.map_mode == "lock_up":
            return sc.snap(note, 1)
        if self.map_mode == "lock_block":
            return note if sc.contains(note) else None
        if self.map_mode == "custom":
            off = self.custom_map.get(note % 12)
            return None if off is None else max(0, min(127, note + off))
        if self.map_mode == "white_keys":
            if note % 12 not in WHITE_PCS:
                return None  # black keys are muted (or could be used for chromatic alterations)
            # count white-key steps from anchor
            def white_index(n):
                octv, pcv = divmod(n, 12)
                return octv * 7 + WHITE_PCS.index(pcv)
            steps = white_index(note) - white_index(self.anchor)
            iv = mode_intervals(self.mode)
            n = len(iv)
            octs, deg = divmod(steps, n)
            base_tonic = self.anchor - (self.anchor - self.root) % 12  # tonic at/below anchor
            if (self.anchor - self.root) % 12 > 6:
                base_tonic += 12
            out = base_tonic + 12 * octs + iv[deg]
            return out if 0 <= out <= 127 else None
        raise ValueError(self.map_mode)

    def process(self, msg: tuple) -> list[tuple]:
        """msg = (type, channel, data1, data2). Returns output messages."""
        typ, ch, d1, d2 = msg
        if typ == "note_on" and d2 > 0:
            out = self.map_note(d1)
            if out is None:
                return []
            # retrigger guard: same output already sounding from another key -> release it first
            res = []
            for k, v in list(self.held.items()):
                if v == out and k[0] == ch:
                    res.append(("note_off", ch, out, 0))
                    del self.held[k]
            self.held[(ch, d1)] = out
            return res + [("note_on", ch, out, d2)]
        if typ == "note_off" or (typ == "note_on" and d2 == 0):
            out = self.held.pop((ch, d1), None)
            return [] if out is None else [("note_off", ch, out, 0)]
        if typ == "cc" and d1 == 64:
            self.sustain[ch] = d2 >= 64
            return [msg]
        if typ == "cc" and d1 in (120, 123):
            return self.panic()
        return [msg]

    def panic(self) -> list[tuple]:
        res = [("note_off", ch, out, 0) for (ch, _), out in self.held.items()]
        self.held.clear()
        res += [("cc", ch, 123, 0) for ch in range(16)]
        return res


# ------------------------------------------------------------------------------ quantize
def grid_value(spec: str | float) -> float:
    """'1/16', '1/8T', '1/8.', or beats as float."""
    if isinstance(spec, (int, float)):
        return float(spec)
    s = spec.strip().lower()
    trip = s.endswith("t")
    dotted = s.endswith(".")
    core = s.rstrip("t.")
    num, den = core.split("/")
    v = 4.0 * int(num) / int(den)
    if trip:
        v *= 2 / 3
    if dotted:
        v *= 1.5
    return v


def quantize(notes: Sequence, grid: str | float = "1/16", strength: float = 1.0, swing: float = 0.0, quantize_ends: bool = False,
             duration_grid: str | float | None = None, window: float = 1.0, groove: Sequence[float] | None = None,
             scale: Scale | None = None) -> list[Note]:
    """Strength 0..1; swing delays odd grid steps by swing*grid*0.5; window limits which notes move (fraction of grid);
    groove: per-step offsets (beats) applied after snapping (groove quantize)."""
    g = grid_value(grid)
    dg = grid_value(duration_grid) if duration_grid else None
    out = []
    for n in notes_from(notes):
        k = round(n.start / g)
        target = k * g
        if swing and k % 2 == 1:
            target += swing * g * .5
        if groove:
            target += groove[k % len(groove)]
        dist = target - n.start
        if abs(dist) <= window * g / 2 + 1e-9:
            s = n.start + dist * strength
        else:
            s = n.start
        d = n.duration
        if quantize_ends:
            e = round((n.start + n.duration) / g) * g
            d = max(g / 2, n.start + (e - n.start) * strength + (1 - strength) * n.duration - s)
        if dg:
            d = max(dg, round(d / dg) * dg)
        p = scale.snap(n.pitch) if scale else n.pitch
        out.append(Note(p, round(max(0.0, s), 6), round(d, 6), n.velocity, n.channel))
    return out


def humanize(notes: Sequence, timing: float = .01, velocity: float = 6, seed: int = 0) -> list[Note]:
    import random
    rng = random.Random(seed)
    return [Note(n.pitch, round(max(0.0, n.start + rng.gauss(0, timing)), 6), n.duration,
                 int(max(1, min(127, n.velocity + rng.gauss(0, velocity)))), n.channel) for n in notes_from(notes)]


def extract_groove(notes: Sequence, grid: str | float = "1/16", steps: int = 16) -> list[float]:
    """Average deviation per grid step (for groove quantization)."""
    g = grid_value(grid)
    acc = [[] for _ in range(steps)]
    for n in notes_from(notes):
        k = round(n.start / g)
        acc[k % steps].append(n.start - k * g)
    return [round(sum(a) / len(a), 5) if a else 0.0 for a in acc]


def edit_notes(notes: Sequence, *, transpose: int = 0, velocity_scale: float = 1.0, velocity_add: int = 0, length_scale: float = 1.0,
               legato: bool = False, scale: Scale | None = None, diatonic_steps: int = 0) -> list[Note]:
    ns = notes_from(notes)
    out = []
    for i, n in enumerate(ns):
        p = n.pitch + transpose
        if scale and diatonic_steps:
            p = scale.step(p, diatonic_steps)
        d = n.duration * length_scale
        if legato and i + 1 < len(ns):
            d = max(d, ns[i + 1].start - n.start)
        out.append(Note(max(0, min(127, p)), n.start, d, int(max(1, min(127, n.velocity * velocity_scale + velocity_add))), n.channel))
    return out
