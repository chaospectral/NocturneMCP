"""Pitch classes, modes (incl. non-heptatonic and user-defined), chords and spelling.

All pitches are MIDI numbers; pitch classes are 0..11 with C=0.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Iterable, Sequence

NOTE_NAMES_SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
NOTE_NAMES_FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
_NAME_TO_PC = {n: i for i, n in enumerate(NOTE_NAMES_SHARP)} | {n: i for i, n in enumerate(NOTE_NAMES_FLAT)}
_NAME_TO_PC |= {"Cb": 11, "Fb": 4, "E#": 5, "B#": 0}

# Interval content of each mode, as semitone offsets from the tonal centre.
MODES: dict[str, tuple[int, ...]] = {
    "major": (0, 2, 4, 5, 7, 9, 11),
    "ionian": (0, 2, 4, 5, 7, 9, 11),
    "natural_minor": (0, 2, 3, 5, 7, 8, 10),
    "aeolian": (0, 2, 3, 5, 7, 8, 10),
    "minor": (0, 2, 3, 5, 7, 8, 10),
    "harmonic_minor": (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor": (0, 2, 3, 5, 7, 9, 11),
    "dorian": (0, 2, 3, 5, 7, 9, 10),
    "phrygian": (0, 1, 3, 5, 7, 8, 10),
    "lydian": (0, 2, 4, 6, 7, 9, 11),
    "mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "locrian": (0, 1, 3, 5, 6, 8, 10),
    "phrygian_dominant": (0, 1, 4, 5, 7, 8, 10),
    "hungarian_minor": (0, 2, 3, 6, 7, 8, 11),
    "double_harmonic": (0, 1, 4, 5, 7, 8, 11),
    "whole_tone": (0, 2, 4, 6, 8, 10),
    "octatonic": (0, 2, 3, 5, 6, 8, 9, 11),  # whole-half
    "octatonic_hw": (0, 1, 3, 4, 6, 7, 9, 10),  # half-whole
    "chromatic": tuple(range(12)),
    "minor_pentatonic": (0, 3, 5, 7, 10),
    "major_pentatonic": (0, 2, 4, 7, 9),
    "dorian_b2": (0, 1, 3, 5, 7, 9, 10),
    "lydian_dominant": (0, 2, 4, 6, 7, 9, 10),
    "neapolitan_minor": (0, 1, 3, 5, 7, 8, 11),
    "double_harmonic_minor": (0, 2, 3, 6, 7, 8, 11),  # another name of the hungarian minor
}
# Canonical names (aliases collapse onto these in reports)
CANONICAL = {"ionian": "major", "aeolian": "natural_minor", "minor": "natural_minor",
             "double_harmonic_minor": "hungarian_minor"}

# Modes that carry a "characteristic" degree that should be emphasised by melody/harmony
CHARACTERISTIC_DEGREE = {
    "phrygian": 1, "dorian": 9, "lydian": 6, "mixolydian": 10, "locrian": 6,
    "harmonic_minor": 11, "phrygian_dominant": 1, "hungarian_minor": 6, "double_harmonic": 1,
    "melodic_minor": 9, "neapolitan_minor": 1, "double_harmonic_minor": 6,
}

_USER_MODES: dict[str, tuple[int, ...]] = {}


def register_mode(name: str, intervals: Sequence[int]) -> str:
    """Register a user-defined mode (any number of steps 1..12)."""
    iv = tuple(sorted({int(i) % 12 for i in intervals}))
    if 0 not in iv:
        raise ValueError("a mode must contain its tonal centre (0)")
    if not 2 <= len(iv) <= 12:
        raise ValueError("a mode needs 2..12 distinct pitch classes")
    _USER_MODES[name] = iv
    mode_intervals.cache_clear()
    return name


@lru_cache(maxsize=None)
def mode_intervals(mode: str) -> tuple[int, ...]:
    key = mode.strip().lower().replace(" ", "_").replace("-", "_")
    if key in _USER_MODES:
        return _USER_MODES[key]
    if key in MODES:
        return MODES[key]
    raise KeyError(f"unknown mode '{mode}'. Known: {sorted(set(MODES) | set(_USER_MODES))}")


def all_modes(core_only: bool = True) -> list[str]:
    if core_only:
        return ["major", "natural_minor", "harmonic_minor", "melodic_minor", "dorian", "phrygian", "lydian",
                "mixolydian", "locrian", "phrygian_dominant", "hungarian_minor", "double_harmonic", "whole_tone",
                "octatonic", "octatonic_hw"] + list(_USER_MODES)
    return sorted(set(MODES) | set(_USER_MODES))


def pc(name_or_pc: str | int) -> int:
    if isinstance(name_or_pc, int):
        return name_or_pc % 12
    s = name_or_pc.strip()
    s = s[0].upper() + s[1:]
    if s not in _NAME_TO_PC:
        raise KeyError(f"unknown note name '{name_or_pc}'")
    return _NAME_TO_PC[s]


def prefers_flats(root_pc: int, mode: str) -> bool:
    iv = mode_intervals(mode)
    # Decide by the relative-major key signature where possible
    if 3 in iv and 4 not in iv:  # minor third modes -> relative major is +3
        rel = (root_pc + 3) % 12
    else:
        rel = root_pc
    return rel in (5, 10, 3, 8, 1, 6) or (mode in ("phrygian", "locrian") and root_pc in (2, 7, 0, 5))


def note_name(pitch: int, flats: bool = False, octave: bool = True) -> str:
    names = NOTE_NAMES_FLAT if flats else NOTE_NAMES_SHARP
    n = names[pitch % 12]
    return f"{n}{pitch // 12 - 1}" if octave else n


@dataclass(frozen=True)
class Scale:
    root: int  # pitch class
    mode: str

    @property
    def intervals(self) -> tuple[int, ...]:
        return mode_intervals(self.mode)

    @property
    def pcs(self) -> tuple[int, ...]:
        return tuple((self.root + i) % 12 for i in self.intervals)

    @property
    def size(self) -> int:
        return len(self.intervals)

    def name(self) -> str:
        return f"{note_name(self.root, prefers_flats(self.root, self.mode), False)} {CANONICAL.get(self.mode, self.mode)}"

    def contains(self, pitch: int) -> bool:
        return pitch % 12 in self.pcs

    def degree_of(self, pitch: int) -> int | None:
        try:
            return self.pcs.index(pitch % 12)
        except ValueError:
            return None

    def pitches(self, lo: int, hi: int) -> list[int]:
        s = set(self.pcs)
        return [p for p in range(lo, hi + 1) if p % 12 in s]

    def snap(self, pitch: int, direction: int = 0) -> int:
        """Nearest scale pitch; direction -1/1 forces downward/upward on ties or always."""
        if self.contains(pitch):
            return pitch
        for d in range(1, 7):
            cands = []
            if direction >= 0:
                cands.append(pitch + d)
            if direction <= 0:
                cands.append(pitch - d)
            for c in cands:
                if self.contains(c):
                    return c
        return pitch

    def step(self, pitch: int, steps: int) -> int:
        """Move a (scale) pitch by n scale steps. Non-scale pitches are snapped first."""
        p = self.snap(pitch)
        lst = self.pitches(max(0, p - 48), min(127, p + 48))
        i = lst.index(p) + steps
        i = max(0, min(len(lst) - 1, i))
        return lst[i]

    def degree_pitch(self, degree: int, octave_pitch_near: int) -> int:
        """Pitch of scale degree (0-based, can exceed size) nearest to a register reference."""
        n = self.size
        pcv = (self.root + self.intervals[degree % n]) % 12
        base = octave_pitch_near - ((octave_pitch_near - pcv) % 12)
        cands = [base, base + 12, base - 12]
        return min(cands, key=lambda c: abs(c - octave_pitch_near))

    def triad(self, degree: int, kind: str = "tertian") -> tuple[int, ...]:
        """Diatonic chord pcs built by stacking every other step (tertian) or by fourths/fifths."""
        n = self.size
        if kind == "tertian":
            idx = (degree, degree + 2, degree + 4)
        elif kind == "seventh":
            idx = (degree, degree + 2, degree + 4, degree + 6)
        elif kind == "quartal":
            idx = (degree, degree + 3, degree + 6)
        elif kind == "sus2":
            idx = (degree, degree + 1, degree + 4)
        elif kind == "sus4":
            idx = (degree, degree + 3, degree + 4)
        elif kind == "add9":
            idx = (degree, degree + 2, degree + 4, degree + 1)
        else:
            raise ValueError(kind)
        return tuple(self.pcs[i % n] for i in idx)


# ----------------------------------------------------------------------------------- chords
CHORD_TEMPLATES: dict[str, tuple[int, ...]] = {
    "": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6), "aug": (0, 4, 8),
    "sus2": (0, 2, 7), "sus4": (0, 5, 7), "5": (0, 7),
    "maj7": (0, 4, 7, 11), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "mMaj7": (0, 3, 7, 11),
    "m7b5": (0, 3, 6, 10), "dim7": (0, 3, 6, 9), "add9": (0, 2, 4, 7), "madd9": (0, 2, 3, 7),
    "m6": (0, 3, 7, 9), "6": (0, 4, 7, 9), "7sus4": (0, 5, 7, 10), "maj7#11": (0, 4, 6, 7, 11),
    "m(b9)": (0, 1, 3, 7), "quartal": (0, 5, 10), "cluster": (0, 1, 2), "m9": (0, 2, 3, 7, 10),
}
TEMPLATE_WEIGHT = {"": 1.0, "m": 1.0, "dim": .8, "aug": .7, "sus2": .85, "sus4": .85, "5": .7, "maj7": .85,
                   "7": .85, "m7": .9, "mMaj7": .6, "m7b5": .75, "dim7": .65, "add9": .8, "madd9": .8, "m6": .7,
                   "6": .7, "7sus4": .7, "maj7#11": .5, "m(b9)": .45, "quartal": .6, "cluster": .35, "m9": .7}


@dataclass(frozen=True)
class Chord:
    root: int  # pc
    quality: str  # key into CHORD_TEMPLATES
    bass: int | None = None  # pc of bass when inverted / slash

    @property
    def pcs(self) -> tuple[int, ...]:
        return tuple((self.root + i) % 12 for i in CHORD_TEMPLATES[self.quality])

    def symbol(self, flats: bool = False) -> str:
        s = note_name(self.root, flats, False) + self.quality
        if self.bass is not None and self.bass != self.root:
            s += "/" + note_name(self.bass, flats, False)
        return s

    def inversion(self) -> int:
        if self.bass is None or self.bass == self.root:
            return 0
        try:
            return self.pcs.index(self.bass)
        except ValueError:
            return -1  # slash chord with foreign bass

    @staticmethod
    def from_pcs(pcs: Iterable[int], bass: int | None = None) -> "Chord | None":
        return identify_chord(set(p % 12 for p in pcs), bass)


def parse_chord(symbol: str) -> Chord:
    s = symbol.strip()
    bass = None
    if "/" in s:
        s, b = s.split("/", 1)
        bass = pc(b)
    root_len = 2 if len(s) > 1 and s[1] in "#b" else 1
    root = pc(s[:root_len])
    q = s[root_len:]
    q = {"min": "m", "maj": "", "M": "", "-": "m", "M7": "maj7", "ø": "m7b5", "o": "dim", "°": "dim", "+": "aug"}.get(q, q)
    if q not in CHORD_TEMPLATES:
        raise KeyError(f"unknown chord quality in '{symbol}'")
    return Chord(root, q, bass)


def identify_chord(pcs: set[int], bass: int | None = None) -> Chord | None:
    """Best template match; prefers templates covering all pcs, with root = bass when tied."""
    if not pcs:
        return None
    best: tuple[float, Chord] | None = None
    for r in range(12):
        for q, tpl in CHORD_TEMPLATES.items():
            tset = {(r + i) % 12 for i in tpl}
            if r not in pcs:
                continue
            covered = len(pcs & tset)
            missing = len(tset - pcs)
            extra = len(pcs - tset)
            score = covered * 2 - missing * 1.2 - extra * 2.5 + TEMPLATE_WEIGHT[q]
            if bass is not None and r == bass % 12:
                score += 0.6
            if best is None or score > best[0]:
                best = (score, Chord(r, q, None if bass is None else bass % 12))
    return best[1] if best else None


def roman_numeral(chord: Chord, scale: Scale) -> str:
    numerals = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
    rel = (chord.root - scale.root) % 12
    deg = scale.degree_of(chord.root)
    if deg is None:
        # chromatic root: describe as alteration of the nearest major-scale degree
        major = MODES["major"]
        if rel in major:
            base = major.index(rel)
            acc = ""
        else:
            base = major.index((rel + 1) % 12)
            acc = "b"
        txt = acc + numerals[base]
    else:
        major = MODES["major"]
        acc = ""
        if rel not in major:
            acc = "b" if (rel + 1) % 12 in major else "#"
        txt = acc + numerals[deg if scale.size == 7 else major.index(rel) if rel in major else major.index((rel + 1) % 12)]
    minorish = chord.quality.startswith("m") and not chord.quality.startswith("maj")
    if minorish or chord.quality in ("dim", "dim7", "m7b5"):
        txt = txt.lower()
    suffix = {"dim": "°", "dim7": "°7", "m7b5": "ø7", "aug": "+"}.get(chord.quality, chord.quality.lstrip("m") if minorish else chord.quality)
    return txt + suffix


def harmonic_function(chord: Chord, scale: Scale) -> str:
    """Tonic / predominant / dominant / modal-colour / chromatic, mode-aware."""
    rel = (chord.root - scale.root) % 12
    if scale.degree_of(chord.root) is None or any(p not in scale.pcs for p in chord.pcs):
        if rel in (1,) and scale.mode in ("phrygian", "phrygian_dominant", "natural_minor", "harmonic_minor", "locrian"):
            return "modal_colour"  # bII / Neapolitan
        return "chromatic"
    if rel == 0:
        return "tonic"
    if rel in (3, 4, 8, 9):
        return "tonic_substitute"
    if rel in (2, 5):
        return "predominant"
    if rel in (7, 11):
        third = (chord.root + 4) % 12 in chord.pcs
        return "dominant" if third or rel == 11 else "modal_dominant"
    if rel in (1, 10, 6):
        return "modal_colour"
    return "other"


INTERVAL_NAMES = ["P1", "m2", "M2", "m3", "M3", "P4", "TT", "P5", "m6", "M6", "m7", "M7"]
CONSONANCE = {0: "perfect", 7: "perfect", 3: "imperfect", 4: "imperfect", 8: "imperfect", 9: "imperfect",
              5: "fourth", 1: "dissonant", 2: "dissonant", 6: "dissonant", 10: "dissonant", 11: "dissonant"}
# Rough sensory roughness per interval class (Hutchinson-Knopoff inspired, normalised 0..1)
ROUGHNESS = {0: 0.0, 1: 1.0, 2: .7, 3: .3, 4: .25, 5: .15, 6: .55, 7: .05, 8: .25, 9: .25, 10: .45, 11: .8}


def interval_class(a: int, b: int) -> int:
    return abs(a - b) % 12


def dissonance(pitches: Sequence[int]) -> float:
    """Average pairwise roughness (0 consonant .. 1 very rough), register-weighted."""
    ps = sorted(set(pitches))
    if len(ps) < 2:
        return 0.0
    tot, n = 0.0, 0
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            ic = interval_class(ps[i], ps[j])
            span = ps[j] - ps[i]
            w = 1.0 if span < 12 else 0.6 if span < 24 else 0.35
            # low register intervals sound rougher
            low = min(ps[i], ps[j])
            if low < 48 and ic not in (0, 7, 5):
                w *= 1.4
            tot += ROUGHNESS[ic] * w
            n += 1
    return min(1.0, tot / n)


@dataclass
class Note:
    pitch: int
    start: float  # beats (quarter notes) from piece/block start
    duration: float
    velocity: int = 80
    channel: int = 0

    @property
    def end(self) -> float:
        return self.start + self.duration

    def as_dict(self) -> dict:
        return {"pitch": self.pitch, "start": round(self.start, 6), "duration": round(self.duration, 6),
                "velocity": self.velocity, "channel": self.channel}

    @staticmethod
    def from_any(d) -> "Note":
        if isinstance(d, Note):
            return d
        if isinstance(d, (list, tuple)):
            p, s, du, *rest = d
            return Note(int(p), float(s), float(du), int(rest[0]) if rest else 80)
        return Note(int(d["pitch"]), float(d.get("start", d.get("time", 0))), float(d.get("duration", d.get("dur", 1))),
                    int(d.get("velocity", 80)), int(d.get("channel", 0)))


def notes_from(seq) -> list[Note]:
    return sorted((Note.from_any(x) for x in (seq or [])), key=lambda n: (n.start, n.pitch))


def sounding_at(notes: Sequence[Note], t: float) -> list[Note]:
    return [n for n in notes if n.start <= t + 1e-9 < n.end]


@dataclass
class TimedChord:
    chord: Chord
    start: float
    duration: float
    voicing: list[int] = field(default_factory=list)

    @property
    def end(self) -> float:
        return self.start + self.duration

    def as_dict(self, scale: Scale | None = None) -> dict:
        d = {"symbol": self.chord.symbol(flats=prefers_flats(scale.root, scale.mode) if scale else False),
             "root": self.chord.root, "quality": self.chord.quality, "bass": self.chord.bass,
             "start": round(self.start, 6), "duration": round(self.duration, 6), "voicing": self.voicing,
             "inversion": self.chord.inversion()}
        if scale:
            d["roman"] = roman_numeral(self.chord, scale)
            d["function"] = harmonic_function(self.chord, scale)
        return d
