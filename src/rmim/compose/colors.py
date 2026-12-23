"""RMIM colour scheme for REAPER (standing rule since 0.3.0): tracks, items, mixer and arranger parts.

* Tracks get a colour by role (from the IR role, or guessed from the track name). REAPER shows the track colour in the
  mixer strips too, so the mixer is coloured by the same call.
* Items keep the hue of their track; the lightness changes per arranger part (A base, B lighter, C darker, ...),
  so parts stay readable inside every lane.
* Arranger parts (regions) get their own colours from SECTION_PALETTE; a repeated part name reuses its colour.
"""
from __future__ import annotations

import colorsys
import re

# dark-friendly, distinguishable on REAPER's default v7 theme
ROLE_PALETTE: dict[str, str] = {
    "guitar": "#3E6E9E", "pad": "#6A4C93", "drone": "#4B3B6B", "lead": "#B5473A", "counter": "#C0703A",
    "bass": "#2F5D50", "drums": "#A8862D", "rhythm": "#A8862D", "perc": "#9C7A2F", "arp": "#2E7D7A",
    "sequence": "#2E7D7A", "choir": "#7D5BA6", "bells": "#9C8F5B", "vocal": "#B0507A", "fx_return": "#40707A",
    "bus": "#5A5F66", "reference": "#3A3A3A", "harmony_guide": "#6E6E6E", "chords": "#6E6E6E", "other": "#5C6470",
}
NAME_RULES: list[tuple[str, str]] = [  # first match wins: FX returns before instruments ("FX05 Long Snare Hall")
    (r"^fx\d*\b|\breturn\b", "fx_return"), (r"chord|harmony", "chords"), (r"\bref\b|reference", "reference"), (r"vocal|vox|voice", "vocal"),
    (r"choir", "choir"), (r"gtr|guitar", "guitar"), (r"\bbass\b|\bbass ", "bass"), (r"drum|kick|snare|groove agent|perc", "drums"),
    (r"\blead\b|lead ", "lead"), (r"counter", "counter"), (r"pad", "pad"), (r"drone", "drone"), (r"arp|seq", "arp"),
    (r"bell", "bells"), (r"reverb|delay|hall", "fx_return"), (r"bus|group|sum", "bus"),
]
SECTION_PALETTE = ["#4F6D8F", "#7A5C8C", "#8C5A4F", "#5D7F5A", "#8A7A45", "#4F7F86", "#8C4F6A", "#6B6F45"]
ITEM_SHADES = [1.00, 1.22, 0.84, 1.12, 0.92, 1.30, 0.76, 1.06]  # lightness factor per part index


def role_for(name: str, role: str | None = None) -> str:
    if role and role in ROLE_PALETTE:
        return role
    n = (name or "").lower()
    for pat, r in NAME_RULES:
        if re.search(pat, n):
            return r
    return role if role in ROLE_PALETTE else "other"


def track_color(name: str, role: str | None = None) -> str:
    return ROLE_PALETTE[role_for(name, role)]


def shade(hex_color: str, factor: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    ll = max(0.08, min(0.82, ll * factor))
    r, g, b = colorsys.hls_to_rgb(hh, ll, ss)
    return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))


def section_colors(names: list[str]) -> list[str]:
    """One colour per part; a part name met again (e.g. a repeated Chorus) keeps its first colour."""
    seen: dict[str, str] = {}
    out = []
    for n in names:
        key = re.sub(r"^[A-Z]{1,2}\s+", "", n).strip().lower()
        if key not in seen:
            seen[key] = SECTION_PALETTE[len(seen) % len(SECTION_PALETTE)]
        out.append(seen[key])
    return out


def item_shades(n_parts: int) -> list[float]:
    return [ITEM_SHADES[i % len(ITEM_SHADES)] for i in range(n_parts)]


def plan_for_tracks(tracks: list[dict]) -> list[dict]:
    """tracks: [{guid|rmim_id, name, role?}] -> [{..., color}] (role from IR wins over the name guess)."""
    return [{**t, "color": track_color(t.get("name", ""), t.get("role"))} for t in tracks]
