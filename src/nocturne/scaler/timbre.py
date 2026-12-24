"""Timbre-aware decisions. Two sources, never mixed up: a MEASURED Nocturne TimbreProfile (from a real render), or an ASSUMED
genre profile of a typical sound of that kind. Assumed values are marked as such in every result."""
from __future__ import annotations

from ..compose.counterpoint import TimbreHint, spectral_overlap

# typical sound *kinds*; numbers are working assumptions, not measurements of any product
KINDS: dict[str, dict] = {
    "slow_pad": dict(attack_s=1.8, release_s=4.0, spectral_centroid_hz=900, spectral_density=.7, band_low_hz=120, band_high_hz=5000, register=(45, 74), max_voices=5),
    "dark_pad": dict(attack_s=1.2, release_s=3.0, spectral_centroid_hz=600, spectral_density=.6, band_low_hz=90, band_high_hz=3000, register=(43, 72), max_voices=5),
    "choir": dict(attack_s=.35, release_s=1.5, spectral_centroid_hz=1100, spectral_density=.55, band_low_hz=130, band_high_hz=6000, register=(43, 79), max_voices=4),
    "strings": dict(attack_s=.2, release_s=.8, spectral_centroid_hz=1800, spectral_density=.5, band_low_hz=130, band_high_hz=9000, register=(43, 88), max_voices=4),
    "brass": dict(attack_s=.12, release_s=.4, spectral_centroid_hz=1600, spectral_density=.6, band_low_hz=90, band_high_hz=8000, register=(36, 74), max_voices=4),
    "organ": dict(attack_s=.02, release_s=.3, spectral_centroid_hz=1300, spectral_density=.6, band_low_hz=65, band_high_hz=7000, register=(36, 84), max_voices=6),
    "drone": dict(attack_s=3.0, release_s=6.0, spectral_centroid_hz=250, spectral_density=.5, band_low_hz=40, band_high_hz=1200, register=(26, 48), max_voices=2),
    "sequence": dict(attack_s=.005, release_s=.15, spectral_centroid_hz=1400, spectral_density=.3, band_low_hz=100, band_high_hz=6000, register=(43, 76), max_voices=1),
    "bass": dict(attack_s=.01, release_s=.3, spectral_centroid_hz=300, spectral_density=.35, band_low_hz=40, band_high_hz=1500, register=(28, 48), max_voices=1),
    "lead": dict(attack_s=.03, release_s=.6, spectral_centroid_hz=2200, spectral_density=.35, band_low_hz=250, band_high_hz=9000, register=(60, 86), max_voices=1),
    "flute": dict(attack_s=.08, release_s=.4, spectral_centroid_hz=1700, spectral_density=.25, band_low_hz=260, band_high_hz=8000, register=(60, 89), max_voices=1),
    "bells": dict(attack_s=.003, release_s=4.0, spectral_centroid_hz=3200, spectral_density=.3, band_low_hz=300, band_high_hz=12000, register=(65, 96), max_voices=2),
    "granular": dict(attack_s=.8, release_s=5.0, spectral_centroid_hz=2000, spectral_density=.8, band_low_hz=150, band_high_hz=11000, register=(48, 84), max_voices=2),
}
INSTRUMENTS = {"halion_7": ["choir", "strings", "organ", "slow_pad", "bass"], "padshop": ["granular", "slow_pad", "dark_pad"], "falcon_3": ["dark_pad", "sequence", "granular", "bass", "lead"],
               "omnisphere_3": ["slow_pad", "choir", "drone", "lead", "bells"], "pigments_7": ["sequence", "dark_pad", "lead", "bass"], "soundbox": ["granular", "bells", "drone"],
               "rapid": ["sequence", "slow_pad", "lead", "bass"]}
ROLE_KIND = {"harmony": "slow_pad", "pad_voices": "dark_pad", "choir_upper": "choir", "choir_lower": "choir", "drone": "drone", "bass": "bass", "melody": "lead", "counterpoint1": "strings",
             "counterpoint2": "strings", "sequence1": "sequence", "sequence2": "sequence", "arpeggio": "sequence", "ostinato": "sequence", "transition": "granular"}
STYLE_KIND = {"dungeon_synth": {"melody": "flute", "harmony": "strings", "counterpoint1": "strings"}, "symphonic_black_metal": {"harmony": "brass", "counterpoint1": "strings", "melody": "strings"},
              "gothic_ambient": {"harmony": "organ"}}


def resolve(role: str, name: str | None, style: str, measured: dict | None = None) -> dict:
    """`name` = 'choir', 'padshop', 'falcon_3:sequence' ... ; `measured` = a real Nocturne TimbreProfile dict."""
    if measured and measured.get("attack_s") is not None:
        base = dict(KINDS[ROLE_KIND.get(role, "slow_pad")])
        base.update({k: v for k, v in measured.items() if v is not None})
        return {**base, "kind": measured.get("name", "measured"), "source": "measured", "instrument": name}
    kind = STYLE_KIND.get(style, {}).get(role) or ROLE_KIND.get(role, "slow_pad")
    instr = None
    if name:
        key = name.lower().replace(" ", "_").replace("-", "_")
        head, _, tail = key.partition(":")
        if head in KINDS:
            kind = head
        elif head in INSTRUMENTS:
            instr = head
            opts = INSTRUMENTS[head]
            kind = tail if tail in KINDS else kind if kind in opts else opts[0]
        else:
            return {**KINDS[kind], "kind": kind, "source": "assumed_genre_profile", "instrument": name, "warning": f"'{name}' is unknown; a typical {kind} is assumed"}
    return {**KINDS[kind], "kind": kind, "source": "assumed_genre_profile", "instrument": instr}


def hint(p: dict) -> TimbreHint:
    return TimbreHint.from_any(p)


def min_note_beats(p: dict, bpm: float) -> float:
    """Shortest note that lets the attack speak."""
    return round(max(.25, p["attack_s"] * bpm / 60 * 1.2) * 4) / 4


def compatibility(role: str, notes, p: dict, bpm: float) -> dict:
    """0..1 with reasons: are the notes long enough, inside the register, not too many at once?"""
    if not notes:
        return {"score": 1.0, "reasons": []}
    need = min_note_beats(p, bpm)
    short = sum(n.duration < need * .7 for n in notes) / len(notes)
    lo, hi = p["register"]
    out = sum(not lo - 2 <= n.pitch <= hi + 2 for n in notes) / len(notes)
    poly = max(sum(m.start <= n.start + 1e-6 < m.end for m in notes) for n in notes[:200])
    over = max(0, poly - p["max_voices"])
    why = []
    if short > .15:
        why.append(f"{short:.0%} of the notes are shorter than the {p['kind']} needs to speak ({need:g} beats)")
    if out > .1:
        why.append(f"{out:.0%} of the notes lie outside the usual register {lo}-{hi}")
    if over:
        why.append(f"{poly} voices at once on a sound that is clear with {p['max_voices']}")
    return {"score": round(max(0.0, 1 - .6 * short - .5 * out - .08 * over), 3), "reasons": why, "source": p["source"]}


def masking(a: dict, b: dict) -> float:
    return round(spectral_overlap(hint(a), hint(b)), 3)
