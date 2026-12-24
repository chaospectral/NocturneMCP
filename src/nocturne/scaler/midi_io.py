"""MIDI files exchanged with Scaler and the exact comparison of what was sent with what came back."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import mido

from ..theory.core import CHORD_TEMPLATES, Chord, Note, TimedChord

PPQ = 960
SLOTS = (32.0, 16.0, 8.0, 4.0, 2.0, 1.0)  # chord lengths reachable with Scaler's Double / Half Length, in beats
TOL_START = .03
TOL_DUR = .12  # less than half a 1/16: the length is unambiguous on the grid (releases come up to 11 ms early at 480 BPM, measured)


def write_midi(path: Path, tracks: dict[str, Sequence[Note]], bpm: float = 120, meter: int = 4) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    f = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    head = mido.MidiTrack([mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)), mido.MetaMessage("time_signature", numerator=meter, denominator=4)])
    f.tracks.append(head)
    for i, (name, ns) in enumerate(tracks.items()):
        ch = (i if i < 9 else i + 1) % 16  # channel 10 is drums by convention
        ev = []
        for n in ns:
            a, b = round(n.start * PPQ), round(n.end * PPQ)
            ev += [(a, 1, n.pitch, n.velocity), (max(a + 1, b), 0, n.pitch, 0)]
        t = mido.MidiTrack([mido.MetaMessage("track_name", name=name.encode("latin-1", "replace").decode("latin-1"))])
        x = 0
        for tm, on, p, v in sorted(ev):
            t.append(mido.Message("note_on" if on else "note_off", note=p, velocity=v, channel=ch, time=tm - x))
            x = tm
        f.tracks.append(t)
    f.save(path)
    return path


def read_midi(path: Path) -> list[list[Note]]:
    """One list per track, in file order; Scaler writes one unnamed track per track of its Arrange page, empty ones included."""
    f = mido.MidiFile(path)
    out = []
    for t in f.tracks:
        x, on, ns = 0, {}, []
        for e in t:
            x += e.time
            if e.type == "note_on" and e.velocity > 0:
                on.setdefault((e.channel, e.note), []).append((x, e.velocity))
            elif e.type in ("note_off", "note_on") and on.get((e.channel, e.note)):
                s, v = on[(e.channel, e.note)].pop(0)
                ns.append(Note(e.note, s / f.ticks_per_beat, max(1, x - s) / f.ticks_per_beat, v))
        out.append(sorted(ns, key=lambda n: (n.start, n.pitch)))
    return out


def named_tracks(path: Path) -> dict[str, list[Note]]:
    """Tracks with their names, as Cubase writes them (names in UTF-8); empty ones are left out."""
    out: dict[str, list[Note]] = {}
    for t, ns in zip(mido.MidiFile(path, charset="latin-1").tracks, read_midi(path)):
        if not ns:
            continue
        name = t.name.encode("latin-1", "replace").decode("utf-8", "replace") or "unnamed"
        while name in out:
            name += "'"
        out[name] = ns
    return out


def compare(want: Sequence[Note], got: Sequence[Note], velocity: bool = True) -> dict:
    """Every planned note must come back once, and nothing else may be there."""
    left = list(got)
    missing, moved = [], []
    for n in sorted(want, key=lambda n: (n.start, n.pitch)):
        m = next((g for g in left if g.pitch == n.pitch and abs(g.start - n.start) <= TOL_START), None)
        if m is None:
            missing.append([round(n.start, 3), n.pitch])
            continue
        left.remove(m)
        if abs(m.duration - n.duration) > TOL_DUR or (velocity and abs(m.velocity - n.velocity) > 1):
            moved.append([round(n.start, 3), n.pitch])
    return {"exact": not missing and not left and not moved, "planned": len(want), "read": len(got), "missing": len(missing), "extra": len(left), "changed_length_or_velocity": len(moved),
            "examples": {"missing": missing[:5], "extra": [[round(g.start, 3), g.pitch] for g in left[:5]], "changed": moved[:5]}}


def constant_shift(want: Sequence[Note], got: Sequence[Note]) -> float | None:
    """A whole take that came in early or late by the same amount."""
    if len(want) != len(got) or not want:
        return None
    a, b = sorted(want, key=lambda n: (n.start, n.pitch)), sorted(got, key=lambda n: (n.start, n.pitch))
    d = [y.start - x.start for x, y in zip(a, b)]
    return round(d[0], 3) if all(x.pitch == y.pitch for x, y in zip(a, b)) and max(d) - min(d) < TOL_START * 2 and abs(d[0]) > TOL_START else None


def take_offset(want: Sequence[Note], got: Sequence[Note], grid: float = .25) -> float | None:
    """Beats by which a take missed the grid as a whole: positive = late, -grid = early, seen by the loss of nothing but the notes on the very first beat. None = another fault."""
    s = constant_shift(want, got)
    if s is not None:
        return s
    rest = [n for n in want if n.start > TOL_START]
    return -grid if rest and len(rest) < len(want) and compare(rest, got)["exact"] else None


# ------------------------------------------------------------------------------------------ chords <-> equal slots
@dataclass
class Slots:
    beats: float
    voicings: list[tuple[int, ...]] = field(default_factory=list)
    repeated: int = 0

    @property
    def notes(self) -> list[Note]:
        return [Note(p, i * self.beats, self.beats, 110) for i, v in enumerate(self.voicings) for p in v]


def to_slots(chords: Sequence[TimedChord]) -> Slots:
    """The Main Track gives all imported chords the same length: a held chord becomes repetitions of the largest common slot."""
    if not chords:
        raise ValueError("no chords")
    if abs(chords[0].start) > 1e-6 or any(abs(a.end - b.start) > 1e-6 for a, b in zip(chords, chords[1:])):
        raise ValueError("chords for the Main Track must follow each other without gaps from the first beat")
    unit = next((s for s in SLOTS if all(abs(c.duration / s - round(c.duration / s)) < 1e-6 and c.duration >= s - 1e-6 for c in chords)), None)
    if unit is None:
        raise ValueError("a chord is shorter than one beat; Scaler's Main Track cannot hold it")
    out = Slots(unit)
    for c in chords:
        v = tuple(sorted(set(c.voicing)))
        if not 1 <= len(v) <= 8:
            raise ValueError(f"a chord needs 1..8 different notes, got {len(v)}")
        k = round(c.duration / unit)
        out.voicings += [v] * k
        out.repeated += k - 1
    return out


def slots_file(path: Path, voicings: Sequence[Sequence[int]]) -> Path:
    """For Detect MIDI: one bar per chord, with a tiny gap so that repeated chords stay separate."""
    return write_midi(path, {"Chords": [Note(p, i * 4.0, 3.98, 100) for i, v in enumerate(voicings) for p in v]})


def chords_from_notes(ns: Sequence[Note]) -> list[TimedChord]:
    """Block chords of the Main Track back into chords (names by Nocturne, notes exactly as read)."""
    groups: dict[float, list[Note]] = {}
    for n in ns:
        k = next((k for k in groups if abs(k - n.start) <= TOL_START), n.start)
        groups.setdefault(k, []).append(n)
    out = []
    for s in sorted(groups):
        g = groups[s]
        ps = sorted({n.pitch for n in g})
        out.append(TimedChord(name_chord(ps), round(s * 4) / 4, round(max(n.duration for n in g) * 4) / 4, tuple(ps)))
    return out


def name_chord(pitches: Sequence[int]) -> Chord:
    ps = sorted(pitches)
    pcs = {p % 12 for p in ps}
    best = None
    for r in pcs:
        rel = {(p - r) % 12 for p in pcs}
        for q, iv in CHORD_TEMPLATES.items():
            t = {i % 12 for i in iv}
            s = 2.0 * len(rel & t) - 1.5 * len(rel - t) - 1.2 * len(t - rel) + (.8 if r == ps[0] % 12 else 0) - .02 * len(t)
            if best is None or s > best[0]:
                best = (s, r, q)
    _, r, q = best
    return Chord(r, q, ps[0] % 12 if ps[0] % 12 != r else None)


def merge_repeats(chords: Sequence[TimedChord]) -> list[TimedChord]:
    out: list[TimedChord] = []
    for c in chords:
        if out and out[-1].voicing == c.voicing and abs(out[-1].end - c.start) < .1:
            out[-1] = TimedChord(out[-1].chord, out[-1].start, c.end - out[-1].start, out[-1].voicing)
        else:
            out.append(TimedChord(c.chord, c.start, c.duration, c.voicing))
    return out


def fingerprint(tracks: Sequence[Sequence[Note]]) -> str:
    return hashlib.sha256(json.dumps([[(round(n.start * 32), n.pitch, round(n.duration * 16), n.velocity) for n in t] for t in tracks]).encode()).hexdigest()[:16]
