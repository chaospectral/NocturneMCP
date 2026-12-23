"""Style profiles: flexible, combinable descriptions that steer every generator.

Profiles describe *principles* abstracted from genres (no material from existing works is stored).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field


@dataclass
class StyleProfile:
    name: str
    description: str
    modes: dict[str, float]  # preferred modes -> weight
    harmonic_language: str  # functional | modal | static | drone | cluster | ostinato
    chord_kinds: dict[str, float]  # tertian/quartal/sus2/sus4/add9/seventh/power/cluster -> weight
    harmonic_rhythm_bars: tuple[float, float]  # min,max bars per chord
    progression_moves: dict[int, float]  # root motion in semitones (mod 12) -> preference
    allow_parallel_fifths: bool
    dissonance: float  # 0..1 tolerated
    tempo: tuple[int, int]
    meters: list[int]
    melodic_intervals: dict[int, float]  # interval (semitones, signed abs) -> weight
    step_ratio: float  # target stepwise motion share
    rhythmic_density: float  # notes per beat in lead
    note_values: dict[float, float]  # durations in beats -> weight
    rhythm: str  # none | ritual | sequencer | four_floor | halftime | cinematic | march
    swing: float
    sections: list[str]
    textures: list[str]
    timbres: list[str]
    space: dict[str, float]  # reverb_size, reverb_mix, delay_mix, width
    dynamics: str
    development: list[str]
    climax: str
    transitions: list[str]
    register: dict[str, tuple[int, int]] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


_REG = {"bass": (28, 50), "pad": (45, 76), "lead": (60, 86), "counter": (52, 76), "drone": (26, 50), "arp": (55, 84),
        "choir": (52, 79), "bell": (67, 96)}

STYLES: dict[str, StyleProfile] = {}


def _add(p: StyleProfile):
    p.register = {**_REG, **p.register}
    STYLES[p.name] = p


_add(StyleProfile(
    "dark_ambient", "Static or slowly drifting tonal centres, drones, clusters and long-envelope textures.",
    {"phrygian": 1.0, "natural_minor": .7, "locrian": .5, "dorian": .4, "octatonic": .35, "hungarian_minor": .3},
    "drone", {"tertian": .5, "sus2": .8, "sus4": .6, "quartal": .7, "cluster": .5, "add9": .5}, (2, 8),
    {0: .5, 1: .9, 11: .7, 5: .5, 7: .4, 8: .6, 3: .5, 9: .3, 2: .3, 10: .4}, True, .6, (45, 75), [4, 3],
    {1: 1.0, 2: .8, 3: .6, 5: .5, 7: .5, 6: .3, 8: .3, 12: .2}, .7, .35,
    {4: 1.0, 8: .9, 2: .6, 6: .5, 1: .2, 3: .4}, "none", 0.0,
    ["intro", "atmosphere", "theme_a", "development", "climax", "outro"],
    ["drone", "pad", "granular", "choir", "metallic"], ["dark spectral pad", "ritual drone", "granular soundscape", "cathedral atmosphere"],
    {"reverb_size": .95, "reverb_mix": .45, "delay_mix": .2, "width": .9}, "slow swells, wide dynamic range",
    ["registral drift", "textural accretion", "filter opening", "pedal shift by semitone"], "spectral density peak with dissonance",
    ["pedal", "reverb_tail", "timbral_morph", "chromatic_voice_leading"]))

_add(StyleProfile(
    "ritual_ambient", "Drones plus repetitive ceremonial percussion and chant-like modal lines.",
    {"phrygian": 1.0, "phrygian_dominant": .8, "double_harmonic": .6, "dorian": .4, "hungarian_minor": .5},
    "drone", {"tertian": .3, "sus4": .7, "power": .9, "quartal": .6, "cluster": .3}, (4, 16),
    {0: 1.0, 1: .6, 7: .5, 5: .4, 11: .5}, True, .5, (50, 80), [4, 3, 6],
    {1: 1.0, 2: .9, 3: .7, 4: .3, 5: .5}, .8, .5, {2: 1.0, 1: .8, 4: .7, 3: .5}, "ritual", 0.0,
    ["intro", "invocation", "theme_a", "trance", "climax", "outro"], ["drone", "percussion", "choir", "throat"],
    ["ritual drone", "frame drums", "synthetic choir", "metallic resonance"],
    {"reverb_size": .85, "reverb_mix": .35, "delay_mix": .15, "width": .8}, "hypnotic, gradual intensification",
    ["layer accretion", "tempo-stable intensification", "percussion density"], "full ritual ensemble",
    ["pedal", "rhythmic_density", "reverb_tail"]))

_add(StyleProfile(
    "dungeon_synth", "Modal medieval-flavoured melodies over simple triadic harmony, archaic timbres.",
    {"natural_minor": 1.0, "dorian": .8, "phrygian": .6, "harmonic_minor": .6, "major": .15},
    "modal", {"tertian": 1.0, "power": .5, "sus4": .3, "sus2": .3}, (1, 2),
    {5: .9, 7: .8, 3: .6, 9: .5, 10: .8, 2: .5, 8: .6, 0: .2}, True, .25, (60, 100), [4, 3, 6],
    {1: .8, 2: 1.0, 3: .8, 4: .5, 5: .7, 7: .5, 12: .2}, .7, .9, {1: 1.0, 2: .8, .5: .6, 3: .4, 4: .4}, "march", 0.0,
    ["intro", "theme_a", "theme_b", "interlude", "reprise", "outro"], ["strings", "choir", "flute", "harpsichord", "timpani"],
    ["ghostly strings", "synthetic choir", "medieval flute", "haunting bells"],
    {"reverb_size": .8, "reverb_mix": .35, "delay_mix": .05, "width": .7}, "terraced", ["theme return transformed", "countermelody", "modal shift"],
    "full tutti with choir", ["pivot", "common_tone", "modal_shift"]))

_add(StyleProfile(
    "dark_berlin_school", "Sequencer ostinatos that slowly mutate, phasing patterns, filter evolution.",
    {"natural_minor": 1.0, "phrygian": .8, "dorian": .7, "harmonic_minor": .4},
    "ostinato", {"tertian": .7, "sus2": .7, "power": .4, "seventh": .4}, (2, 8),
    {0: .6, 5: .7, 7: .6, 3: .5, 10: .6, 8: .7, 2: .3}, True, .35, (84, 126), [4],
    {2: .8, 3: 1.0, 5: .8, 7: .9, 12: .8, 1: .4}, .5, 2.0, {.25: 1.0, .5: .8, .125: .3, 1: .3}, "sequencer", 0.0,
    ["intro", "sequence_a", "theme_a", "development", "build_up", "climax", "outro"], ["sequence", "pad", "lead", "mellotron"],
    ["dark berlin school sequence", "dark analog bass", "dark analog pad"],
    {"reverb_size": .7, "reverb_mix": .25, "delay_mix": .35, "width": .85}, "slow filter arcs",
    ["sequence mutation", "polymetric phase", "filter cutoff arc", "octave displacement"], "all sequences + lead + open filters",
    ["sequence_transform", "filter_sweep", "rhythmic_density"]))

_add(StyleProfile(
    "dark_synthwave", "Driving bass, gated pads, minor-key progressions with cinematic leads.",
    {"natural_minor": 1.0, "phrygian": .6, "harmonic_minor": .6, "dorian": .4},
    "functional", {"tertian": 1.0, "seventh": .5, "sus2": .4, "power": .5}, (1, 2),
    {5: .9, 7: .9, 8: .8, 3: .7, 10: .7, 2: .4}, False, .3, (90, 118), [4],
    {2: 1.0, 3: .8, 4: .6, 5: .7, 7: .6, 12: .4}, .6, 1.0, {.5: 1.0, 1: .8, .25: .6, 2: .5}, "four_floor", 0.0,
    ["intro", "theme_a", "theme_b", "breakdown", "build_up", "climax", "outro"], ["bass", "pad", "lead", "arp", "drums"],
    ["dark synthwave lead", "dark analog bass", "dark analog pad"], {"reverb_size": .6, "reverb_mix": .2, "delay_mix": .25, "width": .8},
    "verse/chorus contrast", ["arp variation", "lead octave lift", "drum fills"], "lead octave up with full drums",
    ["filter_sweep", "drum_fill", "pivot"]))

_add(StyleProfile(
    "dark_cinematic", "Orchestral-hybrid tension, ostinati, brass swells, modal and chromatic mediants.",
    {"natural_minor": 1.0, "phrygian": .6, "harmonic_minor": .7, "dorian": .5, "octatonic": .3},
    "functional", {"tertian": 1.0, "power": .5, "sus4": .4, "add9": .4, "cluster": .2}, (1, 4),
    {3: .9, 4: .8, 8: .9, 9: .7, 1: .6, 5: .6, 7: .5}, False, .45, (60, 110), [4, 3],
    {2: 1.0, 1: .7, 3: .8, 5: .6, 7: .7, 12: .3}, .7, .7, {1: 1.0, 2: .8, .5: .6, 4: .5}, "cinematic", 0.0,
    ["intro", "theme_a", "build_up", "climax", "breakdown", "reprise", "outro"], ["strings", "brass", "choir", "percussion"],
    ["cinematic brass", "ghostly strings", "synthetic choir"], {"reverb_size": .85, "reverb_mix": .35, "delay_mix": .1, "width": .9},
    "long crescendi", ["ostinato build", "chromatic mediant shifts", "orchestral accretion"], "tutti with brass",
    ["chromatic_mediant", "pivot", "reverb_tail", "crescendo"]))

_add(StyleProfile(
    "gothic_ambient", "Cathedral spaces, organ/choir textures, minor modal harmony with plagal colour.",
    {"natural_minor": 1.0, "dorian": .7, "phrygian": .6, "harmonic_minor": .5},
    "modal", {"tertian": 1.0, "sus4": .5, "add9": .4, "seventh": .3}, (1, 4),
    {5: 1.0, 7: .6, 8: .8, 3: .6, 10: .6}, True, .35, (50, 80), [4, 3],
    {2: 1.0, 1: .7, 3: .7, 5: .6, 7: .4}, .75, .5, {2: 1.0, 1: .7, 4: .7}, "none", 0.0,
    ["intro", "theme_a", "interlude", "theme_b", "climax", "outro"], ["organ", "choir", "pad", "bells"],
    ["cathedral atmosphere", "synthetic choir", "haunting bells"], {"reverb_size": 1.0, "reverb_mix": .45, "delay_mix": .05, "width": .9},
    "slow swells", ["plagal shifts", "choir entries"], "organ + choir tutti", ["plagal", "common_tone", "reverb_tail"]))

_add(StyleProfile(
    "ethereal_darkwave", "Shimmering guitars-like textures, airy female-vocal-like leads, chorus/reverb haze.",
    {"natural_minor": 1.0, "dorian": .8, "lydian": .3, "mixolydian": .3},
    "functional", {"tertian": .9, "add9": .8, "sus2": .7, "seventh": .5}, (1, 2),
    {5: .8, 7: .8, 8: .7, 3: .6, 10: .7, 2: .5}, False, .25, (70, 110), [4, 3],
    {2: 1.0, 3: .8, 4: .5, 5: .6, 7: .5}, .7, .8, {1: 1.0, .5: .8, 2: .7}, "halftime", 0.0,
    ["intro", "theme_a", "theme_b", "interlude", "climax", "outro"], ["pad", "guitar_like", "lead", "drums"],
    ["synthetic guitar-like textures", "dark analog pad", "synthetic choir"], {"reverb_size": .9, "reverb_mix": .4, "delay_mix": .3, "width": 1.0},
    "dreamlike", ["textural shimmer", "delay feedback swells"], "wall of sound", ["delay_feedback", "reverb_tail", "pivot"]))

_add(StyleProfile(
    "darkwave", "Cold drum machines, minor progressions, melancholic leads and bass ostinati.",
    {"natural_minor": 1.0, "phrygian": .5, "dorian": .6},
    "functional", {"tertian": 1.0, "power": .4, "sus2": .3}, (1, 2),
    {5: .9, 7: .8, 8: .8, 10: .7, 3: .6}, False, .25, (100, 130), [4],
    {2: 1.0, 3: .8, 5: .7, 7: .6, 12: .4}, .6, 1.0, {.5: 1.0, 1: .8, .25: .5}, "four_floor", 0.0,
    ["intro", "theme_a", "theme_b", "breakdown", "theme_b", "outro"], ["bass", "pad", "lead", "drums"],
    ["dark synthwave lead", "dark analog bass"], {"reverb_size": .6, "reverb_mix": .25, "delay_mix": .2, "width": .7},
    "steady", ["bass ostinato variation", "lead counterline"], "chorus with doubled lead", ["drum_fill", "filter_sweep"]))

_add(StyleProfile(
    "cosmic_horror_ambient", "Unstable centres, octatonic/whole-tone clusters, microtonal-feeling beating, dread.",
    {"octatonic": 1.0, "locrian": .8, "whole_tone": .6, "phrygian": .6, "hungarian_minor": .5, "chromatic": .2},
    "cluster", {"cluster": 1.0, "quartal": .6, "tertian": .3, "sus2": .4}, (4, 16),
    {1: 1.0, 6: .9, 11: .8, 4: .5, 8: .5}, True, .85, (40, 70), [4, 5, 7],
    {1: 1.0, 6: .9, 11: .7, 13: .5, 3: .4}, .6, .25, {8: 1.0, 4: .8, 6: .6, 3: .3}, "none", 0.0,
    ["intro", "atmosphere", "development", "climax", "outro"], ["drone", "metallic", "granular", "sub"],
    ["cosmic horror textures", "metallic resonances", "granular soundscape"], {"reverb_size": 1.0, "reverb_mix": .5, "delay_mix": .25, "width": 1.0},
    "creeping crescendo", ["cluster thickening", "tritone pedal", "spectral darkening"], "dense cluster at max roughness",
    ["chromatic_voice_leading", "reverse_texture", "reverb_tail"]))

_add(StyleProfile(
    "dark_space_ambient", "Vast slow pads, sub drones, sparse bell-like events, wide stereo, little rhythm.",
    {"dorian": .8, "natural_minor": 1.0, "lydian": .4, "whole_tone": .4, "phrygian": .5},
    "static", {"sus2": 1.0, "add9": .8, "quartal": .7, "tertian": .5}, (4, 16),
    {0: .6, 2: .5, 5: .7, 7: .7, 10: .5, 3: .4}, True, .4, (50, 80), [4],
    {2: .8, 5: .9, 7: 1.0, 12: .6, 3: .5}, .5, .25, {8: 1.0, 4: .9, 6: .5, 2: .4}, "none", 0.0,
    ["intro", "atmosphere", "theme_a", "development", "outro"], ["pad", "sub", "bells", "granular"],
    ["evolving atmospheres", "dark spectral pads", "haunting bells"], {"reverb_size": 1.0, "reverb_mix": .5, "delay_mix": .35, "width": 1.0},
    "barely moving", ["slow spectral drift", "pitch-shifted layers"], "widest spectrum", ["timbral_morph", "delay_feedback", "pedal"]))

_add(StyleProfile(
    "experimental_electronic", "Polymeter, probabilistic sequences, non-functional harmony, noise as material.",
    {"chromatic": .4, "octatonic": .7, "whole_tone": .6, "phrygian": .5, "dorian": .5},
    "cluster", {"cluster": .7, "quartal": .8, "tertian": .4, "power": .5}, (1, 8),
    {1: .8, 6: .8, 3: .6, 4: .6, 10: .5}, True, .7, (70, 140), [4, 5, 7, 3],
    {1: .8, 6: .7, 11: .6, 3: .6, 4: .6, 7: .5}, .4, 1.2, {.25: 1.0, .125: .6, .5: .6, .375: .5}, "sequencer", .1,
    ["intro", "section_a", "section_b", "section_c", "outro"], ["sequence", "noise", "percussion", "pad"],
    ["industrial atmospheres", "metallic resonances"], {"reverb_size": .7, "reverb_mix": .3, "delay_mix": .3, "width": .9},
    "abrupt contrasts", ["probability changes", "polymetric phase"], "maximum density", ["reverse_texture", "rhythmic_density"]))

_add(StyleProfile(
    "drone_ambient", "One or two sustained centres, overtone emphasis, minute changes over long spans.",
    {"dorian": .6, "natural_minor": .7, "phrygian": .7, "major": .3},
    "drone", {"power": 1.0, "sus4": .6, "sus2": .6, "quartal": .5}, (8, 32),
    {0: 1.0, 7: .5, 5: .5}, True, .5, (40, 70), [4],
    {7: .8, 5: .8, 12: .8, 2: .5}, .5, .1, {16: 1.0, 8: .8, 4: .4}, "none", 0.0,
    ["intro", "drone_a", "drone_b", "outro"], ["drone", "sub", "pad"], ["ritual drones", "organic dark textures"],
    {"reverb_size": .95, "reverb_mix": .4, "delay_mix": .1, "width": .8}, "almost static", ["overtone shift", "filter breathing"],
    "fullest overtone spectrum", ["pedal", "timbral_morph"]))

_add(StyleProfile(
    "medieval_dark_ambient", "Archaic modes, drones with plainchant-like lines, hurdy-gurdy-like textures.",
    {"dorian": 1.0, "phrygian": .9, "natural_minor": .7, "mixolydian": .3},
    "modal", {"power": 1.0, "tertian": .5, "sus4": .6}, (2, 4),
    {0: .5, 5: .8, 7: .8, 10: .8, 2: .5}, True, .3, (50, 80), [4, 3, 6],
    {1: .7, 2: 1.0, 3: .8, 5: .6, 4: .3}, .85, .6, {2: 1.0, 1: .9, 4: .5, 3: .4}, "ritual", 0.0,
    ["intro", "chant", "theme_a", "procession", "outro"], ["drone", "chant", "flute", "percussion"],
    ["medieval flutes", "ritual drones", "synthetic choir"], {"reverb_size": .9, "reverb_mix": .4, "delay_mix": .05, "width": .7},
    "processional", ["chant answer", "drone fifth shift"], "procession tutti", ["pedal", "modal_shift", "common_tone"]))

_add(StyleProfile(
    "industrial_dark_ambient", "Machine drones, metallic resonance and slow mechanical pulses over a static centre.",
    {"locrian": .8, "phrygian": 1.0, "octatonic": .6, "natural_minor": .4, "chromatic": .2},
    "drone", {"power": .8, "cluster": .7, "quartal": .6, "sus2": .4, "tertian": .3}, (4, 8),
    {0: .8, 1: .9, 6: .7, 11: .6, 5: .3}, True, .65, (50, 90), [4],
    {1: 1.0, 6: .6, 2: .6, 3: .5, 11: .3}, .6, .35, {4: 1.0, 8: .8, 2: .6, 1: .3}, "ritual", 0.0,
    ["intro", "atmosphere", "development", "climax", "outro"], ["drone", "metallic", "noise", "pulse"],
    ["industrial atmospheres", "metallic resonances"], {"reverb_size": .85, "reverb_mix": .4, "delay_mix": .2, "width": .9},
    "slow mechanical accretion", ["layer accretion", "spectral darkening"], "dense metallic mass", ["pedal", "reverse_texture", "reverb_tail"]))

_add(StyleProfile(
    "true_black_metal", "Raw tremolo minor harmony: bare fifths, minor triads a third or semitone apart, long unbroken phrases.",
    {"natural_minor": 1.0, "phrygian": .9, "harmonic_minor": .5, "locrian": .4},
    "modal", {"tertian": 1.0, "power": .9, "sus2": .2}, (1, 2),
    {1: .8, 3: .9, 8: .9, 9: .5, 5: .6, 10: .6, 6: .4}, True, .4, (140, 210), [4, 3, 6],
    {1: 1.0, 2: 1.0, 3: .8, 5: .4, 7: .3}, .8, 1.0, {1: 1.0, 2: .9, .5: .5, 4: .5}, "march", 0.0,
    ["intro", "theme_a", "theme_b", "theme_a", "climax", "outro"], ["guitar", "bass", "drums", "pad"],
    ["cold tremolo", "distant pad"], {"reverb_size": .7, "reverb_mix": .3, "delay_mix": .05, "width": .8},
    "unbroken wall", ["minor third shifts", "register lift"], "highest tremolo register", ["chromatic_mediant", "direct"]))

_add(StyleProfile(
    "symphonic_black_metal", "Orchestral polyphony and choir over fast harmony: chromatic mediants, harmonic minor dominants, broad themes.",
    {"harmonic_minor": 1.0, "natural_minor": .9, "phrygian": .6, "phrygian_dominant": .4, "octatonic": .2},
    "functional", {"tertian": 1.0, "seventh": .3, "power": .4, "add9": .2}, (1, 2),
    {3: .9, 4: .6, 8: 1.0, 9: .7, 1: .7, 5: .8, 7: .8, 6: .4}, True, .4, (130, 200), [4, 3],
    {2: 1.0, 1: .9, 3: .8, 4: .4, 5: .6, 7: .5, 12: .2}, .7, 1.0, {1: 1.0, 2: 1.0, .5: .6, 4: .5}, "cinematic", 0.0,
    ["intro", "theme_a", "build_up", "theme_b", "climax", "outro"], ["strings", "brass", "choir", "guitar"],
    ["cinematic brass", "synthetic choir", "ghostly strings"], {"reverb_size": .8, "reverb_mix": .3, "delay_mix": .05, "width": .95},
    "terraced crescendi", ["orchestral accretion", "chromatic mediant shifts", "choir entries"], "tutti with choir and brass",
    ["chromatic_mediant", "crescendo", "pivot"]))

_add(StyleProfile(
    "atmospheric_black_metal", "Long hypnotic minor cycles, open voicings, slow harmonic rhythm under fast surface.",
    {"natural_minor": 1.0, "dorian": .6, "phrygian": .6},
    "ostinato", {"tertian": 1.0, "add9": .6, "sus2": .6, "power": .5}, (2, 4),
    {8: .9, 3: .8, 10: .8, 5: .7, 7: .6, 0: .2}, True, .35, (90, 160), [4, 3, 6],
    {2: 1.0, 1: .7, 3: .8, 5: .6, 7: .6}, .75, .7, {2: 1.0, 1: .8, 4: .7}, "halftime", 0.0,
    ["intro", "theme_a", "development", "climax", "outro"], ["guitar", "pad", "choir", "lead"],
    ["dark analog pad", "synthetic choir"], {"reverb_size": .9, "reverb_mix": .4, "delay_mix": .15, "width": .95},
    "long waves", ["textural accretion", "countermelody"], "widest register", ["common_tone", "pedal", "crescendo"]))

_add(StyleProfile(
    "death_doom_atmospheric", "Crawling chromatic riffs, tritone and semitone root motion, mournful slow counter-melodies.",
    {"phrygian": 1.0, "locrian": .7, "natural_minor": .9, "harmonic_minor": .6},
    "modal", {"tertian": .9, "power": 1.0, "add9": .3}, (1, 4),
    {1: 1.0, 6: .7, 11: .6, 8: .7, 3: .6, 5: .4}, True, .5, (45, 75), [4, 3, 6],
    {1: 1.0, 2: .9, 3: .8, 6: .3, 5: .4}, .8, .5, {2: 1.0, 4: .9, 1: .7, 3: .4}, "halftime", 0.0,
    ["intro", "theme_a", "theme_b", "interlude", "climax", "outro"], ["guitar", "bass", "strings", "organ"],
    ["ghostly strings", "cathedral atmosphere"], {"reverb_size": .85, "reverb_mix": .35, "delay_mix": .05, "width": .8},
    "crushing and slow", ["chromatic descent", "countermelody"], "lowest register with high lament", ["pedal", "chromatic_voice_leading"]))

ALIASES = {"berlin": "dark_berlin_school", "black_metal": "true_black_metal", "raw_black_metal": "true_black_metal",
           "symphonic_black": "symphonic_black_metal", "death_doom": "death_doom_atmospheric", "industrial": "industrial_dark_ambient",
           "dark_ambient_ritual": "ritual_ambient", "berlin_school": "dark_berlin_school", "synthwave": "dark_synthwave",
           "gothic": "gothic_ambient", "cosmic_horror": "cosmic_horror_ambient", "space_ambient": "dark_space_ambient",
           "drone": "drone_ambient", "medieval": "medieval_dark_ambient", "cinematic": "dark_cinematic"}

# user parameters 0..1 -> knobs
USER_PARAMS = ["darkness", "tension", "ritual_character", "melancholy", "horror", "mysticism", "ethereality", "epicness",
               "minimalism", "spectral_density", "rhythmic_complexity", "harmonic_complexity", "cinematic_development"]


def get_style(name: str) -> StyleProfile:
    key = ALIASES.get(name, name)
    if key not in STYLES:
        raise KeyError(f"unknown style '{name}'. Known: {sorted(STYLES)}")
    return STYLES[key]


def _mix_dict(a: dict, b: dict, w: float) -> dict:
    keys = set(a) | set(b)
    return {k: a.get(k, 0) * (1 - w) + b.get(k, 0) * w for k in keys}


def blend(styles: dict[str, float], params: dict[str, float] | None = None) -> StyleProfile:
    """Weighted blend of several profiles, then apply user expressive parameters."""
    items = [(get_style(k), float(v)) for k, v in styles.items() if v > 0]
    if not items:
        raise ValueError("at least one style weight > 0 required")
    total = sum(w for _, w in items)
    base = deepcopy(items[0][0])
    acc = items[0][1]
    for prof, w in items[1:]:
        frac = w / (acc + w)
        base.modes = _mix_dict(base.modes, prof.modes, frac)
        base.chord_kinds = _mix_dict(base.chord_kinds, prof.chord_kinds, frac)
        base.progression_moves = _mix_dict(base.progression_moves, prof.progression_moves, frac)
        base.melodic_intervals = _mix_dict(base.melodic_intervals, prof.melodic_intervals, frac)
        base.note_values = _mix_dict(base.note_values, prof.note_values, frac)
        base.space = _mix_dict(base.space, prof.space, frac)
        base.dissonance = base.dissonance * (1 - frac) + prof.dissonance * frac
        base.step_ratio = base.step_ratio * (1 - frac) + prof.step_ratio * frac
        base.rhythmic_density = base.rhythmic_density * (1 - frac) + prof.rhythmic_density * frac
        base.tempo = (round(base.tempo[0] * (1 - frac) + prof.tempo[0] * frac), round(base.tempo[1] * (1 - frac) + prof.tempo[1] * frac))
        base.harmonic_rhythm_bars = (base.harmonic_rhythm_bars[0] * (1 - frac) + prof.harmonic_rhythm_bars[0] * frac,
                                     base.harmonic_rhythm_bars[1] * (1 - frac) + prof.harmonic_rhythm_bars[1] * frac)
        if frac >= .5:
            base.harmonic_language, base.rhythm = prof.harmonic_language, prof.rhythm
        base.allow_parallel_fifths = base.allow_parallel_fifths or prof.allow_parallel_fifths
        base.textures = list(dict.fromkeys(base.textures + prof.textures))
        base.timbres = list(dict.fromkeys(base.timbres + prof.timbres))
        base.transitions = list(dict.fromkeys(base.transitions + prof.transitions))
        acc += w
    base.name = "+".join(f"{p.name}:{w/total:.2f}" for p, w in items) if len(items) > 1 else items[0][0].name
    return apply_params(base, params or {})


def apply_params(p: StyleProfile, params: dict[str, float]) -> StyleProfile:
    p = deepcopy(p)
    g = lambda k: max(0.0, min(1.0, float(params.get(k, 0.5))))
    if not params:
        return p
    dark, tension, horror, minimal = g("darkness"), g("tension"), g("horror"), g("minimalism")
    p.dissonance = max(0.0, min(1.0, p.dissonance + .3 * (tension - .5) + .35 * (horror - .5)))
    if dark > .6:
        for m, w in (("phrygian", .3), ("locrian", .2 * (dark - .6) * 5)):
            p.modes[m] = p.modes.get(m, 0) + w
        p.modes["major"] = p.modes.get("major", 0) * .3
    if horror > .6:
        for m in ("octatonic", "whole_tone", "locrian"):
            p.modes[m] = p.modes.get(m, 0) + .4 * (horror - .5)
        p.chord_kinds["cluster"] = p.chord_kinds.get("cluster", 0) + .6 * (horror - .5)
    if g("mysticism") > .6:
        for m in ("phrygian_dominant", "double_harmonic", "hungarian_minor"):
            p.modes[m] = p.modes.get(m, 0) + .3
    if g("ethereality") > .6:
        p.chord_kinds["add9"] = p.chord_kinds.get("add9", 0) + .5
        p.chord_kinds["sus2"] = p.chord_kinds.get("sus2", 0) + .4
        p.space["reverb_mix"] = min(.7, p.space.get("reverb_mix", .3) + .15)
    p.rhythmic_density *= (1.4 - .8 * minimal) * (0.8 + .4 * g("rhythmic_complexity"))
    hc = g("harmonic_complexity")
    p.chord_kinds["seventh"] = p.chord_kinds.get("seventh", 0) + .6 * (hc - .3)
    p.harmonic_rhythm_bars = (p.harmonic_rhythm_bars[0] * (1.5 - hc), p.harmonic_rhythm_bars[1] * (1.5 - hc))
    if g("epicness") > .6:
        p.climax += "; epic tutti with octave doublings"
    if g("melancholy") > .6:
        p.melodic_intervals[1] = p.melodic_intervals.get(1, 0) + .3
        p.melodic_intervals[2] = p.melodic_intervals.get(2, 0) + .2
    if g("ritual_character") > .6 and p.rhythm == "none":
        p.rhythm = "ritual"
    return p


def list_styles() -> list[dict]:
    return [{"name": s.name, "description": s.description, "tempo": s.tempo, "modes": sorted(s.modes, key=s.modes.get, reverse=True)[:4],
             "harmonic_language": s.harmonic_language} for s in STYLES.values()]
