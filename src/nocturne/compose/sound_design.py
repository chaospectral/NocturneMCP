"""Kinds of timbre as measurable targets: how well a measured sound fits one, and which parameters to move next.

The loop runs in steps with Cubase: test MIDI, exported audio, measurement, evaluation, a few parameters, again. A sound is never declared
"created" because parameters changed: only measured profiles count.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

TIMBRE_TYPES: dict[str, dict] = {
    "dark spectral pad": {"keywords": ["pad", "dark", "spectral", "atmos"], "avoid": ["bright", "pluck", "lead"],
                          "targets": {"spectral_centroid_hz": (200, 1200), "attack_s": (.4, 4), "release_s": (2, 15), "pitched": True}},
    "dark analog pad": {"keywords": ["pad", "analog", "warm", "dark"], "avoid": ["bright"],
                        "targets": {"spectral_centroid_hz": (300, 1500), "attack_s": (.2, 2.5), "release_s": (1, 8), "pitched": True}},
    "evolving atmosphere": {"keywords": ["evolv", "atmos", "motion", "drift", "texture"], "avoid": ["pluck"],
                            "targets": {"attack_s": (.5, 6), "release_s": (3, 20), "noise_flatness": (0, .3)}},
    "ritual drone": {"keywords": ["drone", "ritual", "dark", "low"], "avoid": ["lead", "pluck"],
                     "targets": {"spectral_centroid_hz": (80, 700), "attack_s": (.3, 6), "release_s": (2, 20)}},
    "granular soundscape": {"keywords": ["grain", "granular", "scape", "texture"], "avoid": [],
                            "targets": {"noise_flatness": (.02, .6), "attack_s": (.3, 6)}},
    "cosmic horror textures": {"keywords": ["horror", "dark", "tension", "dissonan", "eerie"], "avoid": ["happy"],
                               "targets": {"noise_flatness": (.02, .7), "release_s": (2, 20)}},
    "cathedral atmosphere": {"keywords": ["cathedral", "choir", "organ", "church", "hall"], "avoid": [],
                             "targets": {"release_s": (3, 20), "pitched": True}},
    "dark berlin school sequence": {"keywords": ["seq", "pluck", "analog", "bass"], "avoid": ["pad"],
                                    "targets": {"attack_s": (0, .02), "release_s": (0, 1.0), "short_notes_speak": True}},
    "dark analog bass": {"keywords": ["bass", "analog", "dark", "sub"], "avoid": ["pad"],
                         "targets": {"spectral_centroid_hz": (60, 500), "attack_s": (0, .05), "pitched": True}},
    "dungeon synth lead": {"keywords": ["lead", "flute", "brass", "strings"], "avoid": ["pad"],
                           "targets": {"attack_s": (0, .3), "pitched": True}},
    "medieval flute": {"keywords": ["flute", "recorder", "pipe", "wood"], "avoid": [],
                       "targets": {"spectral_centroid_hz": (500, 3000), "attack_s": (.02, .3), "pitched": True}},
    "synthetic choir": {"keywords": ["choir", "voice", "vox", "aah", "ooh"], "avoid": [],
                        "targets": {"attack_s": (.1, 2), "release_s": (.5, 8), "pitched": True}},
    "ghostly strings": {"keywords": ["string", "ghost", "dark", "ensemble"], "avoid": ["pizz"],
                        "targets": {"attack_s": (.2, 2), "release_s": (.5, 8), "pitched": True}},
    "haunting bells": {"keywords": ["bell", "chime", "glock", "metal"], "avoid": [],
                       "targets": {"attack_s": (0, .03), "release_s": (1.5, 15), "pitched": True}},
    "metallic resonances": {"keywords": ["metal", "resonan", "bow", "gong"], "avoid": [],
                            "targets": {"noise_flatness": (0, .4), "release_s": (2, 20)}},
    "cinematic brass": {"keywords": ["brass", "horn", "trombone", "epic"], "avoid": [],
                        "targets": {"spectral_centroid_hz": (300, 2500), "attack_s": (.03, .5), "pitched": True}},
    "dark synthwave lead": {"keywords": ["lead", "saw", "synth", "retro"], "avoid": ["pad"],
                            "targets": {"spectral_centroid_hz": (800, 4000), "attack_s": (0, .05), "pitched": True}},
    "synthetic guitar-like textures": {"keywords": ["guitar", "pluck", "chorus", "shimmer"], "avoid": [],
                                       "targets": {"attack_s": (0, .05), "release_s": (.5, 6), "pitched": True}},
    "industrial atmospheres": {"keywords": ["industrial", "noise", "metal", "machine"], "avoid": [],
                               "targets": {"noise_flatness": (.05, .8)}},
    "organic dark textures": {"keywords": ["organic", "texture", "wood", "breath"], "avoid": [],
                              "targets": {"noise_flatness": (.02, .6), "attack_s": (.1, 4)}},
}


@dataclass
class TimbreSpec:
    role: str
    kind: str
    description: str = ""
    targets: dict = field(default_factory=dict)
    keywords: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)

    @staticmethod
    def from_kind(kind: str, role: str = "pad", description: str = "", overrides: dict | None = None) -> "TimbreSpec":
        base = TIMBRE_TYPES.get(kind.lower())
        if not base:
            raise KeyError(f"unknown timbre kind '{kind}'. Known: {sorted(TIMBRE_TYPES)}")
        return TimbreSpec(role, kind, description, {**base["targets"], **(overrides or {})}, base["keywords"], base["avoid"])

    def as_dict(self) -> dict:
        return asdict(self)


def evaluate(profile: dict, spec: TimbreSpec) -> dict:
    """Score 0..1 per target; distance in log domain for Hz/seconds; booleans exact."""
    detail = {}
    total = 0.0
    for k, tgt in spec.targets.items():
        v = profile.get(k)
        if isinstance(tgt, bool):
            ok = v is tgt
            s = 1.0 if ok else 0.0
        elif v is None:
            s = .3 if k == "release_s" and profile.get("release_exceeds_capture") and tgt[1] > 5 else 0.0
        else:
            lo, hi = tgt
            if lo <= v <= hi:
                s = 1.0
            else:
                ref = lo if v < lo else hi
                if ref > 0 and v > 0:
                    s = max(0.0, 1 - abs(math.log2(v / ref)) / 2)
                else:
                    s = max(0.0, 1 - abs(v - ref) / (abs(hi - lo) + 1e-6))
        detail[k] = {"value": v, "target": tgt, "score": round(s, 3)}
        total += s
    score = total / max(1, len(spec.targets))
    if profile.get("silent"):
        score = 0.0
    return {"score": round(score, 3), "detail": detail}


def propose_moves(spec: TimbreSpec, semantic_map: dict[str, list[dict]], profile: dict) -> list[dict]:
    """Translate measured deviations into parameter moves on parameters the plugin actually exposes."""
    moves = []
    def first(sem):
        c = semantic_map.get(sem) or []
        return c[0] if c else None
    t = spec.targets
    cent = profile.get("spectral_centroid_hz")
    if "spectral_centroid_hz" in t and cent is not None:
        lo, hi = t["spectral_centroid_hz"]
        p = first("filter_cutoff")
        if p and (cent > hi or cent < lo):
            moves.append({"semantic": "filter_cutoff", "why": f"centroid {cent} Hz outside {lo}-{hi}",
                          "values": [{"index": p["index"], "normalized": .35 if cent > hi else .7}]})
    att = profile.get("attack_s")
    if "attack_s" in t and att is not None:
        lo, hi = t["attack_s"]
        p = first("amp_attack")
        if p and not lo <= att <= hi:
            moves.append({"semantic": "amp_attack", "why": f"attack {att}s outside {lo}-{hi}",
                          "values": [{"index": p["index"], "normalized": .55 if att < lo else .1}]})
    if "release_s" in t:
        rel = profile.get("release_s")
        lo, hi = t["release_s"]
        p = first("amp_release")
        if p and rel is not None and not lo <= rel <= hi:
            moves.append({"semantic": "amp_release", "why": f"release {rel}s outside {lo}-{hi}",
                          "values": [{"index": p["index"], "normalized": .65 if rel < lo else .25}]})
    p = first("reverb_mix")
    if p and spec.kind in ("dark spectral pad", "evolving atmosphere", "cathedral atmosphere", "ritual drone"):
        moves.append({"semantic": "reverb_mix", "why": "spatial depth for atmospheric role", "values": [{"index": p["index"], "normalized": .45}]})
    return moves
