"""The structured task and a deterministic reader of Russian / English requests.

The MCP client (the language model) is expected to fill the structured task itself; `parse_prompt` is the offline
fallback and never calls a paid API. Everything it had to assume is listed in `assumptions`.
"""
from __future__ import annotations

import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..compose.styles import STYLES, StyleProfile, blend, get_style
from ..theory.core import mode_intervals, pc


class Status(str, Enum):
    PLAN_ONLY = "PLAN_ONLY"
    APPLIED_IN_SCALER = "APPLIED_IN_SCALER"
    VERIFIED_IN_SCALER = "VERIFIED_IN_SCALER"
    EXPORTED_MIDI_ONLY = "EXPORTED_MIDI_ONLY"
    MANUAL_ACTION_REQUIRED = "MANUAL_ACTION_REQUIRED"
    FAILED = "FAILED"


DIALS = ["darkness", "tension", "melancholy", "mysticism", "dissonance", "complexity", "harmonic_motion", "spectral_density",
         "rhythmic_intensity", "modulation_intensity", "monotony", "voice_independence"]

ROLES = ["harmony", "melody", "counterpoint1", "counterpoint2", "choir_upper", "choir_lower", "pad_voices", "drone", "bass",
         "sequence1", "sequence2", "arpeggio", "ostinato", "transition"]
ROLE_NAMES = {"harmony": "Harmony Main", "melody": "Lead Melody", "counterpoint1": "Counterpoint I", "counterpoint2": "Counterpoint II",
              "choir_upper": "Choir Upper", "choir_lower": "Choir Lower", "pad_voices": "Pad Voices", "drone": "Drone", "bass": "Modal Bass",
              "sequence1": "Berlin Sequence I", "sequence2": "Berlin Sequence II", "arpeggio": "Arpeggio", "ostinato": "Ostinato",
              "transition": "Transition Layer"}


def _known_mode(v: str) -> str:
    v = v.strip().lower().replace(" ", "_").replace("-", "_")
    try:
        mode_intervals(v)
    except KeyError as e:
        raise ValueError(e.args[0]) from None
    return v


class ModulationSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    root: str
    mode: str
    bars: int = Field(16, ge=1, le=64, description="length of the transition itself")
    at_bar: int | None = Field(None, ge=1, description="1-based first bar of the transition; None = spread evenly")
    variant: Literal["seamless", "dark_cinematic", "abyssal"] | None = None

    @field_validator("root")
    @classmethod
    def _root(cls, v):
        pc(v)
        return v[0].upper() + v[1:]

    @field_validator("mode")
    @classmethod
    def _mode(cls, v):
        return _known_mode(v)


class ScalerTask(BaseModel):
    """What to compose. Every field has a musically sensible default; explicit values override genre advice."""
    model_config = ConfigDict(extra="forbid")

    prompt: str = ""
    root: str = "D"
    mode: str = "phrygian"
    styles: dict[str, float] = Field(default_factory=lambda: {"dark_ambient": 1.0})
    bars: int = Field(16, ge=1, le=512)
    bpm: float = Field(60.0, ge=20, le=300)
    meter: int = Field(4, ge=2, le=12)
    voices: int = Field(4, ge=2, le=8)
    voice_leading: str | None = None
    tracks: list[str] = Field(default_factory=lambda: ["harmony"])
    dials: dict[str, float] = Field(default_factory=dict)
    bars_per_chord: float | None = Field(None, gt=0, le=16)
    modulations: list[ModulationSpec] = Field(default_factory=list)
    melody: list[dict] | None = Field(None, description="source melody: {pitch,start,duration,velocity} in beats")
    chords: list[str] | None = Field(None, description="existing progression as chord symbols, one per slot")
    form: list[str] | None = None
    counterpoint: Literal["free", "imitation", "canon", "inversion", "augmentation", "diminution"] | None = Field(None, description="None = what the style suggests")
    variants: int = Field(3, ge=1, le=6)
    seed: int = 0
    timbres: dict[str, str] = Field(default_factory=dict, description="role -> instrument / timbre id")
    assumptions: list[str] = Field(default_factory=list)

    @field_validator("root")
    @classmethod
    def _root(cls, v):
        pc(v)
        return v[0].upper() + v[1:]

    @field_validator("mode")
    @classmethod
    def _mode(cls, v):
        return _known_mode(v)

    @field_validator("dials")
    @classmethod
    def _dials(cls, v):
        for k, x in v.items():
            if k not in DIALS:
                raise ValueError(f"unknown dial '{k}'. Known: {DIALS}")
            if not 0 <= float(x) <= 10:
                raise ValueError(f"dial '{k}' must be 0..10")
        return {k: float(x) for k, x in v.items()}

    @field_validator("tracks")
    @classmethod
    def _tracks(cls, v):
        bad = [t for t in v if t not in ROLES]
        if bad:
            raise ValueError(f"unknown tracks {bad}. Known: {ROLES}")
        return list(dict.fromkeys(["harmony", *v]))

    @field_validator("styles")
    @classmethod
    def _styles(cls, v):
        out = {get_style(k).name: float(x) for k, x in v.items() if float(x) > 0}
        if not out:
            raise ValueError("at least one style with weight > 0 is needed")
        s = sum(out.values())
        return {k: round(x / s, 4) for k, x in out.items()}

    @model_validator(mode="after")
    def _fits(self):
        need = sum(m.bars for m in self.modulations)
        if need >= self.bars:
            raise ValueError(f"the transitions take {need} bars, the piece has only {self.bars}")
        return self

    @property
    def main_style(self) -> str:
        return max(self.styles, key=self.styles.get)

    def dial(self, name: str) -> float:
        """0..1. Explicit value, else the genre's own recommendation."""
        if name in self.dials:
            return self.dials[name] / 10
        return genre_dials(self.styles)[name] / 10

    def profile(self) -> StyleProfile:
        """Style profile of the blend with the 0..10 dials applied; explicit dials win over the genre."""
        st = blend(self.styles, {})
        d = self.dials
        if "dissonance" in d:
            st.dissonance = d["dissonance"] / 10
            if d["dissonance"] <= 3.5:  # clusters are the genre's idea of dissonance, the user asked for little of it
                st.chord_kinds["cluster"] = 0.0
                st.chord_kinds["quartal"] = st.chord_kinds.get("quartal", 0) * .5
                st.chord_kinds["tertian"] = max(.9, st.chord_kinds.get("tertian", 0))
        if "tension" in d and "dissonance" not in d:
            st.dissonance = min(1.0, max(0.0, st.dissonance + .3 * (d["tension"] / 10 - .5)))
        if "complexity" in d:
            c = d["complexity"] / 10
            st.chord_kinds["seventh"] = max(0.0, st.chord_kinds.get("seventh", 0) + .8 * (c - .4))
            st.chord_kinds["add9"] = max(0.0, st.chord_kinds.get("add9", 0) + .6 * (c - .4))
        lo, hi = st.harmonic_rhythm_bars
        if "harmonic_motion" in d:
            f = 2 ** ((5 - d["harmonic_motion"]) / 2.5)
            lo, hi = lo * f, hi * f
        if "monotony" in d:
            f = 2 ** ((d["monotony"] - 5) / 5)
            lo, hi = lo * f, hi * f
        st.harmonic_rhythm_bars = (max(.5, lo), max(.5, hi))
        if "rhythmic_intensity" in d:
            st.rhythmic_density *= .4 + 1.2 * d["rhythmic_intensity"] / 10
        if d.get("melancholy", 5) > 6:
            st.melodic_intervals[1] = st.melodic_intervals.get(1, 0) + .4
        return st


GENRE_DIALS: dict[str, dict[str, float]] = {
    "dark_ambient": dict(darkness=8, tension=5, melancholy=5, mysticism=6, dissonance=4, complexity=5, harmonic_motion=3, spectral_density=6,
                         rhythmic_intensity=1, modulation_intensity=3, monotony=7, voice_independence=5),
    "ritual_ambient": dict(darkness=8, tension=6, mysticism=9, dissonance=4, harmonic_motion=2, monotony=8, rhythmic_intensity=4),
    "industrial_dark_ambient": dict(darkness=9, tension=7, dissonance=6, harmonic_motion=2, monotony=8, rhythmic_intensity=3, spectral_density=8),
    "dark_berlin_school": dict(darkness=7, tension=5, mysticism=6, dissonance=3, harmonic_motion=3, rhythmic_intensity=7, monotony=7),
    "dungeon_synth": dict(darkness=7, tension=4, melancholy=7, mysticism=7, dissonance=2, complexity=4, harmonic_motion=6, monotony=5),
    "dark_synthwave": dict(darkness=6, tension=6, dissonance=3, harmonic_motion=6, rhythmic_intensity=8, monotony=5),
    "dark_cinematic": dict(darkness=7, tension=8, dissonance=4, complexity=6, harmonic_motion=6, modulation_intensity=7, monotony=3),
    "gothic_ambient": dict(darkness=7, tension=4, melancholy=8, mysticism=7, dissonance=2, harmonic_motion=4, monotony=5),
    "ethereal_darkwave": dict(darkness=5, melancholy=8, dissonance=2, harmonic_motion=6, rhythmic_intensity=5, monotony=4),
    "cosmic_horror_ambient": dict(darkness=10, tension=9, mysticism=8, dissonance=8, complexity=8, harmonic_motion=2, monotony=6),
    "true_black_metal": dict(darkness=9, tension=8, melancholy=6, dissonance=4, harmonic_motion=7, rhythmic_intensity=10, monotony=6),
    "symphonic_black_metal": dict(darkness=8, tension=8, complexity=8, dissonance=4, harmonic_motion=8, rhythmic_intensity=9, voice_independence=8, monotony=2),
    "atmospheric_black_metal": dict(darkness=7, tension=6, melancholy=9, dissonance=3, harmonic_motion=4, rhythmic_intensity=7, monotony=7),
    "death_doom_atmospheric": dict(darkness=9, tension=7, melancholy=9, dissonance=5, harmonic_motion=3, rhythmic_intensity=3, monotony=5),
}


def genre_dials(styles: dict[str, float]) -> dict[str, float]:
    out = {k: 0.0 for k in DIALS}
    tot = sum(styles.values())
    for s, w in styles.items():
        d = GENRE_DIALS.get(s, {})
        for k in DIALS:
            out[k] += w / tot * d.get(k, 5.0)
    return {k: round(v, 2) for k, v in out.items()}


# ------------------------------------------------------------------------------------------------ prompt reader
_MODE_WORDS = [  # longer names first
    ("phrygian_dominant", r"фригийск\w*[ -]доминант\w*|фригийск\w* мажор\w*|phrygian dominant"),
    ("double_harmonic_minor", r"двойн\w* гармоническ\w* минор\w*|double harmonic minor"),
    ("neapolitan_minor", r"неаполитанск\w* минор\w*|neapolitan minor"),
    ("hungarian_minor", r"венгерск\w* минор\w*|hungarian minor"),
    ("harmonic_minor", r"гармоническ\w* минор\w*|harmonic minor"),
    ("melodic_minor", r"мелодическ\w* минор\w*|melodic minor"),
    ("whole_tone", r"целотон\w*|whole[- ]tone"),
    ("octatonic", r"октатон\w*|тон[- ]полутон|octatonic"),
    ("locrian", r"локрийск\w*|locrian"), ("phrygian", r"фригийск\w*|phrygian"), ("dorian", r"дорийск\w*|dorian"),
    ("aeolian", r"эолийск\w*|натуральн\w* минор\w*|aeolian|natural minor"), ("lydian", r"лидийск\w*|(?<!\w)lydian"),
    ("mixolydian", r"миксолидийск\w*|mixolydian"), ("chromatic", r"хроматическ\w* (?:лад|гамм)\w*|chromatic (?:mode|scale)"),
    ("aeolian", r"минор\w*|minor"),
]
_NOTE = r"(?P<n>[A-Ha-hСАВЕНК]|до|ре|ми|фа|соль|ля|си)(?P<a>[- ]?(?:диез|бемоль|sharp|flat)|[#♯b♭])?"
_RU_NOTE = {"до": "C", "ре": "D", "ми": "E", "фа": "F", "соль": "G", "ля": "A", "си": "B", "h": "B", "с": "C", "а": "A", "в": "B", "е": "E"}

_STYLE_WORDS = [
    ("industrial_dark_ambient", r"industrial(?: dark)? ambient|индастриал\w*(?: дарк)? эмбиент\w*"),
    ("cosmic_horror_ambient", r"cosmic horror(?: ambient)?|космическ\w* ужас\w*"), ("ritual_ambient", r"ritual(?: dark)? ambient|ритуальн\w* эмбиент\w*"),
    ("gothic_ambient", r"gothic ambient|готическ\w* эмбиент\w*"), ("dark_ambient", r"dark ambient|дарк[- ]?эмбиент\w*|т[её]мн\w* эмбиент\w*"),
    ("dark_berlin_school", r"(?:dark )?berlin(?:[- ]school)?|берлинск\w* школ\w*"), ("dungeon_synth", r"dungeon synth|данжен[- ]?синт\w*"),
    ("dark_synthwave", r"(?:dark )?synthwave|синтвейв\w*"), ("dark_cinematic", r"dark cinematic|кинематограф\w*"),
    ("ethereal_darkwave", r"ethereal(?: darkwave)?|эфирн\w* дарквейв\w*"), ("symphonic_black_metal", r"symphonic black(?: metal)?|симфоническ\w* блэк\w*(?:[- ]метал\w*)?"),
    ("atmospheric_black_metal", r"atmospheric black(?: metal)?|атмосферн\w* блэк\w*(?:[- ]метал\w*)?"),
    ("true_black_metal", r"(?:true |raw )?black metal|(?:тру[- ])?блэк[- ]?метал\w*"), ("death_doom_atmospheric", r"death[- /]?doom\w*(?: atmospheric)?|дэт[- ]?дум\w*"),
]
_DIAL_WORDS = {"darkness": r"мрачност\w*|темнот\w*|darkness", "tension": r"напряж[её]нност\w*|напряжени\w*|tension", "melancholy": r"меланхоли\w*|melancholy",
               "mysticism": r"мистицизм\w*|мистичност\w*|mysticism", "dissonance": r"диссонанс\w*|диссонантност\w*|dissonance", "complexity": r"сложност\w*|complexity",
               "harmonic_motion": r"гармоническ\w* движени\w*|harmonic motion", "spectral_density": r"спектральн\w* плотност\w*|плотност\w*|spectral density|density",
               "rhythmic_intensity": r"ритмическ\w* интенсивност\w*|rhythmic intensity", "modulation_intensity": r"интенсивност\w* модуляц\w*|modulation intensity",
               "monotony": r"монотонност\w*|monotony", "voice_independence": r"независимост\w* голос\w*|voice independence"}
_NUM_WORDS = {"один": 1, "одну": 1, "одна": 1, "два": 2, "две": 2, "двумя": 2, "двух": 2, "три": 3, "тремя": 3, "четыре": 4, "четырьмя": 4, "четырёх": 4, "четырех": 4, "пять": 5,
              "шесть": 6, "семь": 7, "восемь": 8, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
_N = r"(\d+|" + "|".join(sorted(_NUM_WORDS, key=len, reverse=True)) + r")"


def _num(s: str) -> int:
    return int(s) if s.isdigit() else _NUM_WORDS[s.lower()]


def _note_name(m: re.Match) -> str:
    n = m.group("n").lower()
    base = _RU_NOTE.get(n, n.upper())
    a = (m.group("a") or "").strip(" -").lower()
    return base + ("#" if a in ("диез", "sharp", "#", "♯") else "b" if a in ("бемоль", "flat", "b", "♭") else "")


def find_centres(text: str) -> list[tuple[int, str, str]]:
    """[(position, root, mode)] of every 'D Locrian' / 'ре локрийский' in the text, in reading order."""
    out, taken = [], []
    for mode, rx in _MODE_WORDS:
        for m in re.finditer(rf"(?<![\w#]){_NOTE}[ -]+(?:{rx})(?!\w)", text, re.I):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            out.append((m.start(), _note_name(m), mode))
    return sorted(out)


def parse_prompt(text: str, **overrides) -> ScalerTask:
    """Deterministic RU/EN reader. Explicit keyword arguments win over what the text says."""
    t = text.replace("ё", "е").replace("\u2011", "-")
    low = t.lower()
    f: dict = {"prompt": text}
    notes: list[str] = []
    # styles, with optional percentages ("45% Dark Ambient")
    styles: dict[str, float] = {}
    rest = low
    for name, rx in _STYLE_WORDS:
        m = re.search(rf"(?:(\d+(?:[.,]\d+)?)\s*%\s*)?(?:{rx.replace('ё', 'е')})(?:\s*[-–—:]?\s*(\d+(?:[.,]\d+)?)\s*%)?", rest)
        if m:
            w = m.group(1) or m.group(2)
            styles[name] = float(w.replace(",", ".")) if w else 100.0
            rest = rest[:m.start()] + "." * (m.end() - m.start()) + rest[m.end():]
    if styles:
        f["styles"] = styles
    else:
        notes.append("style: dark_ambient (not named in the request)")
    main = max(styles, key=styles.get) if styles else "dark_ambient"
    st = get_style(main)
    # centres
    cs = find_centres(t)
    if cs:
        f["root"], f["mode"] = cs[0][1], cs[0][2]
    else:
        mode = max(st.modes, key=st.modes.get)
        f["root"], f["mode"] = "D", mode
        notes.append(f"centre: D {mode} (the first choice of {main})")
    # tempo, length
    m = re.search(r"(\d{2,3}(?:[.,]\d+)?)\s*(?:bpm|уд\w*|бпм)", low) or re.search(r"(?:темп\w*|tempo)\D{0,6}(\d{2,3})", low)
    if m:
        f["bpm"] = float(m.group(1).replace(",", "."))
    else:
        f["bpm"] = float(sum(st.tempo) // 2)
        notes.append(f"tempo: {f['bpm']:g} BPM (middle of the genre's range)")
    m = re.search(r"\b(\d{1,2})/([48])\b", low)
    if m:
        f["meter"] = int(m.group(1)) if m.group(2) == "4" else max(2, int(m.group(1)) // 2)
    meter = f.get("meter", 4)
    bars_all = [(m.start(), int(m.group(1))) for m in re.finditer(r"(\d+)[- ]?(?:тактов\w*|такта|такт|bars?\b|measures?\b)", low)]
    mod_word = re.search(r"модул\w*|переход\w*|modulat\w*|transition\w*|перейд\w*|перевед\w*", low)
    piece_bars = [b for p, b in bars_all if not re.search(r"(?:последн\w*|last|final)\s*$", low[:p]) and not (mod_word and p > mod_word.start() and len(bars_all) > 1)]
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(секунд\w*|сек\b|seconds?|минут\w*|мин\b|minutes?)", low)
    if piece_bars:
        f["bars"] = piece_bars[0]
    elif m:
        sec = float(m.group(1).replace(",", ".")) * (60 if m.group(2).startswith(("мин", "min")) else 1)
        f["bars"] = max(1, round(sec * f["bpm"] / 60 / meter))
        notes.append(f"length: {sec:g} s = {f['bars']} bars at {f['bpm']:g} BPM")
    else:
        f["bars"] = 16
        notes.append("length: 16 bars (not given)")
    # modulations
    targets = []
    for p, r, md in cs[1:]:
        if (r, md) != ((targets[-1][1], targets[-1][2]) if targets else (f["root"], f["mode"])):
            targets.append((p, r, md))
    if targets:
        tail = re.search(r"(?:последн\w*|last|final)\s+(\d+)[- ]?(?:такт\w*|bars?)", low)
        tb = [b for p, b in bars_all if mod_word and p > mod_word.start()]
        if tail:
            length, at = int(tail.group(1)), f["bars"] - int(tail.group(1)) + 1
        else:
            length, at = (tb[0] if tb else 0), None
            if mod_word and len(bars_all) == 1 and not tb:
                length = bars_all[0][1]
        if not length:
            length = max(4, min(16, f["bars"] // (3 * len(targets)) // 4 * 4))
            notes.append(f"transition length: {length} bars")
        if length * len(targets) >= f["bars"]:  # "a 16 bar modulation from X to Y": give both centres room to be heard
            extra = max(4, length // 2)
            f["bars"] = length * len(targets) + extra * (len(targets) + 1)
            notes.append(f"length: {f['bars']} bars = the transition plus {extra} bars of each centre")
            at = None
        f["modulations"] = [{"root": r, "mode": md, "bars": length, "at_bar": at if len(targets) == 1 else None} for _, r, md in targets]
    # dials
    dials = {}
    for k, rx in _DIAL_WORDS.items():
        m = re.search(rf"(?:{rx.replace('ё', 'е')})\s*(?:[-–—:=]|на|уровн\w*|of|at)?\s*(\d+(?:[.,]\d+)?)", low)
        if m and float(m.group(1).replace(",", ".")) <= 10:
            dials[k] = float(m.group(1).replace(",", "."))
    if re.search(r"избег\w* (?:излишн\w*|лишн\w*|чрезмерн\w*)? ?диссонанс|без (?:лишн\w* )?диссонанс|avoid\w* (?:excess\w* )?dissonan|low dissonance", low):
        dials.setdefault("dissonance", 2.0)
    if dials:
        f["dials"] = dials
    # voices and tracks
    m = re.search(_N + r"[- ]*(?:независим\w* |independent )?(?:голос\w*|voices?\b|voice\b)", low)
    if m and 2 <= _num(m.group(1)) <= 8:
        f["voices"] = _num(m.group(1))
    tracks = ["harmony"]
    if re.search(r"контрапункт|противосложени|counterpoint|countermelod|втор\w* (?:мелоди|голос)", low):
        tracks.append("counterpoint1")
        if re.search(r"(?:два|две|двумя|two|2)\s+(?:\w+\s+){0,3}(?:контрапункт|counterpoint|противослож)|контрапункт\w* i+\b", low):
            tracks.append("counterpoint2")
    no_neg = lambda rx: re.search(rx, low) is not None
    if no_neg(r"мелоди|melod|главн\w* мотив|main motif|тема\b"):
        tracks.append("melody")
    if no_neg(r"дрон\w*|drone"):
        tracks.append("drone")
    if no_neg(r"\bбас\w*|\bbass"):
        tracks.append("bass")
    if no_neg(r"хор\w*|choir"):
        tracks += ["choir_upper", "choir_lower"]
        if "voices" not in f:
            f["voices"] = 4
    if no_neg(r"секвенци|секвенс|sequence"):
        tracks.append("sequence1")
        if no_neg(r"(?:две|обе\w*|двух|both|two|2)\s+(?:\w+\s+){0,2}(?:секвен|sequence)"):
            tracks.append("sequence2")
    if no_neg(r"арпеджи|arpegg"):
        tracks.append("arpeggio")
    if no_neg(r"остинато|ostinato"):
        tracks.append("ostinato")
    if no_neg(r"атмосферн\w* голос|независим\w* голос|(?<!\w)п[эа]д\w*|\bpads?\b|atmospheric voices"):
        tracks.append("pad_voices")
    if ("counterpoint1" in tracks) and "melody" not in tracks:
        tracks.append("melody")
        notes.append("a lead melody was added: a counterpoint needs a line to answer")
    f["tracks"] = tracks
    if no_neg(r"хор\w*|choir"):
        f["voice_leading"] = "medieval" if no_neg(r"средневеков|medieval") else "dark_choir"
    for k, rx in (("canon", r"канон|canon"), ("imitation", r"имитац|imitat")):
        if re.search(rx, low):
            f["counterpoint"] = k
            break
    m = re.search(r"(?:смен\w* аккорд\w*|chord change\w*|chords?)\s*(?:кажд\w*|every)\s*(\d+)\s*(?:такт|bar)", low)
    if m:
        f["bars_per_chord"] = float(m.group(1))
    if re.search(r"(?:один|единственн\w*) вариант|single variant|one version", low):
        f["variants"] = 1
    f.update({k: v for k, v in overrides.items() if v is not None})
    f["assumptions"] = notes + list(f.get("assumptions", []))
    return ScalerTask(**f)
