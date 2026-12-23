"""Project State Manager: push the MPIR into REAPER, bind stable ids, read real state back and verify."""
from __future__ import annotations

import math
from typing import Any

from ..ir.model import Project, Track
from ..midi.channels import out_channel, planned_notes
from ..midi.smf import compare_notes
from ..verify.engine import Level, VerificationResult
from .bridge import Bridge


def fader_to_gain(norm: float) -> float:
    """RMIM fader_normalized (0..1) -> linear gain. 1.0 = 0 dB, 0.5 = -12 dB, 0 = -inf."""
    norm = max(0.0, min(1.0, norm))
    if norm <= 0:
        return 0.0
    db = 48.0 * math.log10(norm) if norm < 1 else 0.0  # 0.5 -> -14.4 dB, .85 -> -3.4 dB
    return 10 ** (db / 20)


def build_push_args(prj: Project, tracks: list[Track] | None = None, new_tab: bool = True, instruments: dict[str, str] | None = None,
                    region_prefix: str = "") -> dict:
    instruments = instruments or {}
    tm = prj.tempo_map
    tempo = {"points": [{"qn": p.beat, "bpm": p.bpm, "linear": p.ramp} for p in tm.points],
             "sigs": [{"qn": tm.bar_to_beat(s.bar), "num": s.num, "den": s.den} for s in tm.time_sigs]}
    out_tracks = []
    for t in (tracks if tracks is not None else sorted(prj.tracks, key=lambda x: x.order)):
        if t.kind != "midi":
            continue
        instrument = None if t.role == "harmony_guide" else (instruments.get(t.role) or instruments.get(t.id))
        fixed = out_channel(t, instrument)

        def ch(e):
            return e.channel if fixed is None else fixed
        clips = [{"id": c.id, "name": c.name, "start_qn": c.start, "length_qn": c.length,
                  "notes": [[n.pitch, round(n.start, 6), round(n.duration, 6), n.velocity, ch(n)] for n in c.notes],
                  "cc": [[x.time, x.controller, x.value, ch(x)] for x in c.cc],
                  "pb": [[x.time, x.value, ch(x)] for x in c.pitch_bend],
                  "pc": [[x.time, x.program, ch(x)] for x in c.programs],
                  "at": [[x.time, x.value, -1 if x.pitch is None else x.pitch, ch(x)] for x in c.aftertouch]} for c in t.clips]
        envs = []
        for lane in t.automation:
            if lane.target == "volume" and lane.points:
                envs.append({"target": "volume", "value_is_gain": True,
                             "points": [[p.beat, fader_to_gain(p.value), p.shape, p.tension] for p in lane.points]})
        out_tracks.append({"rmim_id": t.id, "name": t.name, "color": t.color, "mute": bool(t.mute),
                           "instrument": instrument,
                           "clips": clips, "envelopes": envs})
    regions = [{"name": f"{region_prefix}{m.name}", "start_qn": m.beat, "end_qn": m.end_beat} for m in prj.markers]
    return {"new_tab": new_tab, "tempo": tempo, "tracks": out_tracks, "regions": regions, "region_prefix": region_prefix or None}


def push_project(bridge: Bridge, prj: Project, *, new_tab: bool = True, instruments: dict[str, str] | None = None,
                 verify: bool = True, region_prefix: str = "", overwrite_edited: bool = False, expected_rpp: str | None = None) -> dict:
    """new_tab=False updates the tracks of an earlier push in the active tab (matched by rmim_id) instead of adding copies."""
    args = build_push_args(prj, None, new_tab, instruments, region_prefix)
    args.update(overwrite_edited=overwrite_edited, expect_project_path=expected_rpp or None)
    res = bridge.lua("push_arrangement", timeout_s=120, **args)
    # bind stable ids
    by_id = {t.id: t for t in prj.tracks}
    for tinfo in res.get("tracks", []):
        t = by_id.get(tinfo.get("rmim_id"))
        if t is None:
            continue
        t.reaper_guid = tinfo["guid"]
        ins = tinfo.get("instrument")
        if ins and ins.get("guid") and t.instrument is None:
            from ..ir.model import PluginRef
            t.instrument = PluginRef(name=ins.get("name", ""), format="VST3", reaper_fx_guid=ins["guid"])
        for cinfo in tinfo.get("clips", []):
            for c in t.clips:
                if c.id == cinfo.get("id"):
                    c.reaper_item_guid = cinfo.get("item_guid")
    prj.record("reaper_push", f"pushed {len(res.get('tracks', []))} tracks to REAPER", [t.id for t in prj.tracks])
    report: dict[str, Any] = {"pushed": res}
    if verify:
        report["verification"] = verify_project_midi(bridge, prj).as_dict()
    return report


def verify_project_midi(bridge: Bridge, prj: Project) -> VerificationResult:
    vr = VerificationResult("verify_project_midi")
    for t in prj.tracks:
        if not t.reaper_guid or t.kind != "midi":
            continue
        try:
            back = bridge.lua("read_track_notes", track=t.reaper_guid)
        except Exception as e:  # noqa: BLE001 - e.g. another tab is active: report the track, check the others
            vr.add_check(f"midi:{t.name}", False, str(e))
            continue
        ids = {c.id for c in t.clips}

        def written_by_rmim(n):
            clip = n[5] if len(n) > 5 else None
            return clip in ids or str(clip or "").startswith("clip_")
        rows = back.get("notes") or []
        actual = [{"pitch": n[0], "start": n[1], "duration": n[2], "velocity": n[3], "channel": n[4]} for n in rows if written_by_rmim(n)]
        cmp_ = compare_notes(_dedupe_overlaps(planned_notes(t)), actual, tol_beats=2 / 960)
        cmp_["other_notes_on_track"] = len(rows) - len(actual)  # the user's own items: allowed, only reported
        vr.add_check(f"midi:{t.name}", cmp_["exact"], cmp_)
    vr.finish(Level.MIDI_VERIFIED)
    return vr


def _dedupe_overlaps(notes: list[dict]) -> list[dict]:
    """REAPER trims overlapping same-pitch notes on the same channel; model that before comparing."""
    out = []
    by_key: dict[tuple, list[dict]] = {}
    for n in sorted(notes, key=lambda n: (n["pitch"], n["channel"], n["start"])):
        by_key.setdefault((n["pitch"], n["channel"]), []).append(dict(n))
    for lst in by_key.values():
        for a, b in zip(lst, lst[1:]):
            if a["start"] + a["duration"] > b["start"] + 1e-9:
                a["duration"] = round(b["start"] - a["start"], 6)
        out += [n for n in lst if n["duration"] > 1e-6]
    return out


def read_state(bridge: Bridge) -> dict:
    """Real project state (tracks with GUIDs, FX, markers, tempo) — the source of truth before any change."""
    return bridge.lua("project_info")
