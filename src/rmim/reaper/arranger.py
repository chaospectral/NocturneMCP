"""REAPER analog of the Cubase Arranger Track (standing rule since 0.3.0).

Parts = coloured regions named like the Cubase Arranger events ("A Intro", ...), listed in project ext state
RMIM_ARR; the play order is "Arranger Chain 1" = an SWS Region Playlist (written into the .rpp and verified by a
save/reload round trip). Part edits (duplicate/move/delete/reorder) move all content of the part in REAPER.
"""
from __future__ import annotations

from typing import Any

from ..compose import colors
from ..compose.cubase_rules import _letter
from ..ir.model import Project

CHAIN_NAME = "Arranger Chain 1"
REGION_PLAYLIST_ACTION_HINT = "Region Playlist"


def parts_from_ir(prj: Project) -> list[dict[str, Any]]:
    blocks = sorted(prj.blocks, key=lambda b: b.start)
    names = [f"{_letter(i)} {b.name}" for i, b in enumerate(blocks)]
    cols = colors.section_colors(names)
    return [{"name": n, "start_qn": b.start, "end_qn": b.end, "color": c} for n, b, c in zip(names, blocks, cols)]


def track_color_plan(reaper_tracks: list[dict], prj: Project | None = None) -> list[dict[str, str]]:
    """REAPER tracks (project_info) -> [{track: guid, color}] using the IR role when the track is bound to the IR."""
    roles = {t.id: t.role for t in prj.tracks} if prj else {}
    out = []
    for t in reaper_tracks:
        role = roles.get(t.get("rmim_id") or "")
        out.append({"track": t["guid"], "color": colors.track_color(t.get("name", ""), role)})
    return out


def setup(bridge, prj: Project | None = None, parts: list[dict] | None = None, chain: list[dict] | None = None,
          colorize: bool = True, sws_playlist: bool = True) -> dict[str, Any]:
    if parts is None:
        if prj is None or not prj.blocks:
            raise ValueError("no parts: give parts=[{name,start_qn,end_qn}] or a project with composition blocks")
        parts = parts_from_ir(prj)
    else:
        cols = colors.section_colors([p["name"] for p in parts])
        parts = [{**p, "color": p.get("color") or c} for p, c in zip(parts, cols)]
    res: dict[str, Any] = {"arranger": bridge.lua("arranger_set", parts=parts, chain=chain or [], chain_name=CHAIN_NAME)}
    if colorize:
        res["colors"] = colorize_project(bridge, prj)
    res["sws_playlist"] = write_playlist(bridge) if sws_playlist else {"skipped": True}
    return res


def same_parts(bridge, prj: Project) -> bool:
    """The active project already has exactly the parts of this IR (same names and borders)."""
    try:
        have = bridge.lua("arranger_list").get("parts") or []
    except Exception:  # noqa: BLE001 - no arranger in this project yet
        return False
    tm = prj.tempo_map

    def key(name, a, b):
        return name, round(a, 3), round(b, 3)
    want = [key(p["name"], tm.beats_to_seconds(p["start_qn"]), tm.beats_to_seconds(p["end_qn"])) for p in parts_from_ir(prj)]
    return want == [key(p["name"], p["start"], p["end"]) for p in have]


def colorize_project(bridge, prj: Project | None = None, items: bool = True, only: list[str] | None = None,
                     only_items: list[str] | None = None) -> dict[str, Any]:
    """`only` / `only_items`: track GUIDs whose track colour / items may be changed (default: the whole project)."""
    info = bridge.lua("project_info")
    plan = [p for p in track_color_plan(info.get("tracks", []), prj) if only is None or p["track"] in only]
    n_parts = len(bridge.lua("arranger_list").get("parts", []))
    r = bridge.lua("colorize", tracks=plan, items=items, item_tracks=only_items,
                   item_shades=colors.item_shades(max(n_parts, 1)))
    ok = not r.get("mismatches")
    return {"tracks": len(plan), "items": r.get("items", 0), "verified": ok, "mismatches": r.get("mismatches", []),
            "mixer": "track colours are shown on mixer strips; full strip tint depends on Preferences > Appearance "
                     "'Tint track panel backgrounds' (global REAPER option, not changed by RMIM)"}


def write_playlist(bridge) -> dict[str, Any]:
    info = bridge.lua("project_info")
    if not info.get("current_path"):
        return {"written": False, "pending": "project not saved yet: chain kept in project ext state; call "
                                            "arranger_write_sws_playlist after saving"}
    sws = bridge.lua("sws_info", patterns=[REGION_PLAYLIST_ACTION_HINT], limit=60)
    if not sws.get("sws"):
        return {"written": False, "error": "SWS not installed"}
    w = bridge.lua("sws_region_playlist", name=CHAIN_NAME, timeout_s=120)
    import time
    r: dict[str, Any] = dict(w)
    for _ in range(0 if w.get("verified") else 3):  # the reload + save run deferred in REAPER after the write call
        time.sleep(0 if getattr(bridge, "fake", False) else 1.0)
        r = bridge.lua("sws_region_playlist", name=CHAIN_NAME, stage="verify", timeout_s=120)
        if r.get("verified"):
            break
    return {"written": bool(w.get("written")), **r, "sws_version": sws.get("version")}
