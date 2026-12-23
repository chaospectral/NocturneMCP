"""Cubase Export Engine — hybrid, editability-first export package for Cubase 16 Pro.

No .cpr is fabricated. The package carries: SMF type 1 (full / per track / per block / generated vs original),
harmony (guide MIDI + maps + Scaler-ready blocks), arrangement maps, plugin descriptors and verified states,
automation (JSON/CSV + MIDI CC only for confirmed mappings), audio stems (when rendered), articulation tables,
timbre profiles, a DAWproject candidate for native interchange, checksums, a manifest, an offline import
assistant and verification reports. Incremental export never overwrites user material: changed objects are
written as new versions with a diff report.
"""
from __future__ import annotations

import csv
import hashlib
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from ..ir.model import Project, Track
from ..midi import smf
from ..verify.engine import Level, VerificationResult
from . import dawproject

MODES = ["EDITABLE_PRODUCTION", "COMPOSITION_ONLY", "SOUND_DESIGN", "MIXING_STEMS", "FULL_HYBRID", "SELECTED_TRACKS", "SELECTED_REGIONS",
         "INCREMENTAL_EXPORT", "NATIVE_INTERCHANGE"]
PACKAGE_SCHEMA = "rmim.cubase_export/1.0"

DIRS = ["01_MIDI/Individual_Tracks", "01_MIDI/Composition_Blocks", "01_MIDI/Original_Melodies", "01_MIDI/Generated_Parts",
        "02_Harmony/Scaler_MIDI", "03_Arrangement", "04_VST_Presets/HALion", "04_VST_Presets/Padshop", "04_VST_Presets/Falcon",
        "04_VST_Presets/Pigments", "04_VST_Presets/Omnisphere", "04_VST_Presets/Other_Plugins", "05_Automation", "06_Audio_Dry",
        "07_Audio_Wet", "08_Group_Stems", "09_FX_Returns", "10_Articulations", "11_Timbre_Profiles", "12_Reference",
        "13_Cubase_Import/Import_Assistant", "14_Reports"]


def safe(name: str) -> str:
    s = re.sub(r"[^\w\- .]", "_", name, flags=re.UNICODE).strip()
    return re.sub(r"\s+", "_", s)[:80] or "unnamed"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _vendor_dir(plugin_name: str) -> str:
    n = plugin_name.lower()
    for k, d in (("halion", "HALion"), ("padshop", "Padshop"), ("falcon", "Falcon"), ("pigments", "Pigments"), ("omnisphere", "Omnisphere")):
        if k in n:
            return d
    return "Other_Plugins"


def plan_export(prj: Project, mode: str = "EDITABLE_PRODUCTION", out_root: str | Path | None = None, tracks: Sequence[str] | None = None,
                regions: Sequence[str] | None = None, stems: dict | None = None) -> dict:
    mode = mode.upper()
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    inc = {"midi": mode in ("EDITABLE_PRODUCTION", "COMPOSITION_ONLY", "FULL_HYBRID", "SELECTED_TRACKS", "SELECTED_REGIONS", "INCREMENTAL_EXPORT", "NATIVE_INTERCHANGE"),
           "harmony": mode in ("EDITABLE_PRODUCTION", "COMPOSITION_ONLY", "FULL_HYBRID", "SELECTED_REGIONS", "INCREMENTAL_EXPORT"),
           "arrangement": mode != "SOUND_DESIGN",
           "presets": mode in ("EDITABLE_PRODUCTION", "SOUND_DESIGN", "FULL_HYBRID", "SELECTED_TRACKS", "INCREMENTAL_EXPORT"),
           "automation": mode in ("EDITABLE_PRODUCTION", "MIXING_STEMS", "FULL_HYBRID", "SELECTED_TRACKS", "INCREMENTAL_EXPORT"),
           "audio": mode in ("EDITABLE_PRODUCTION", "MIXING_STEMS", "FULL_HYBRID", "SOUND_DESIGN") and bool(stems),
           "timbre": mode in ("EDITABLE_PRODUCTION", "SOUND_DESIGN", "FULL_HYBRID"),
           "dawproject": mode in ("EDITABLE_PRODUCTION", "FULL_HYBRID", "NATIVE_INTERCHANGE", "COMPOSITION_ONLY")}
    sel_tracks = [t for t in prj.tracks if not tracks or t.id in tracks or t.name in tracks]
    return {"mode": mode, "includes": inc, "tracks": [t.name for t in sel_tracks], "regions": list(regions or []),
            "stems_supplied": sorted((stems or {}).keys()), "out_root": str(out_root) if out_root else None,
            "warnings": [] if stems or not inc.get("audio") else ["no rendered stems supplied: audio folders will be empty (render first)"]}


def export(prj: Project, out_root: str | Path, mode: str = "EDITABLE_PRODUCTION", *, tracks: Sequence[str] | None = None,
           regions: Sequence[str] | None = None, stems: dict[str, dict] | None = None, timbre_profiles: dict[str, dict] | None = None,
           reference_mix: str | None = None, articulation_maps: dict[str, dict] | None = None, previous_manifest: str | Path | None = None,
           overwrite: bool = False, live_capture: dict | None = None) -> dict:
    """stems: {"<track id or name>": {"dry": path, "wet": path, ...}, "__group__<name>": {...}, "__fx__<name>": {...}}"""
    mode=mode.upper()
    if mode=="EDITABLE_PRODUCTION" and (tracks or regions):
        raise ValueError("Use SELECTED_TRACKS or SELECTED_REGIONS for a partial export")
    from ..production import digest
    source_id=digest(prj.model_dump(mode="json"))
    plan = plan_export(prj, mode, out_root, tracks, regions, stems)
    inc = plan["includes"]
    unknown = [r for r in regions or [] if not any(r in (b.name, b.id) for b in prj.blocks)]
    if unknown:
        raise ValueError(f"no such region(s): {unknown}. Known: {[b.name for b in prj.blocks]}")
    root = Path(out_root) / f"{safe(prj.title)}_Cubase_Export"
    if root.exists() and not overwrite:  # an incremental export is a new folder too: finished packages are never touched
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        root = root.with_name(root.name + f"_{stamp}")
    for d in DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    # RMIM standing rules (all projects): muted chords track, MIDI split at Arranger parts, explicit Chord Track scales
    from ..compose import cubase_rules
    prj = prj.model_copy(deep=True)
    rules = cubase_rules.apply_all(prj) if (prj.harmony and prj.blocks) else None
    sel = [t for t in prj.tracks if not tracks or t.id in tracks or t.name in tracks]
    if rules and tracks and not any(t.role == cubase_rules.CHORDS_ROLE for t in sel):
        sel += [t for t in prj.tracks if t.role == cubase_rules.CHORDS_ROLE]
    window = None
    if regions:
        blks = [b for b in prj.blocks if b.name in regions or b.id in regions]
        window = (min(b.start for b in blks), max(b.end for b in blks))
    files: list[dict] = []
    report: dict[str, list] = {"transferred_fully": [], "transferred_partially": [], "restored_automatically": [],
                               "manual_restore_required": [], "unsupported": [], "not_verified": []}

    used: set[str] = set()

    def uniq(path: Path) -> Path:
        """Equal names (two sections called 'Theme') must not overwrite each other: Theme.mid, Theme_2.mid."""
        p, i = path, 2
        while str(p).lower() in used:
            p, i = path.with_name(f"{path.stem}_{i}{path.suffix}"), i + 1
        used.add(str(p).lower())
        return p

    def reg(path: Path, kind: str, **meta):
        files.append({"path": str(path.relative_to(root)).replace("\\", "/"), "kind": kind, "sha256": sha256(path),
                      "bytes": path.stat().st_size, **meta})

    # ---------------------------------------------------------------- MIDI
    midi_info = {}
    midi_files: dict[str, str] = {}
    if inc["midi"]:
        r = smf.export_project(prj, root / "01_MIDI" / "Full_Project.mid", tracks=sel, window=window)
        reg(root / "01_MIDI" / "Full_Project.mid", "smf_full", notes=r["notes_per_track"])
        midi_info["full"] = r
        if r["tempo_ramp_max_error_ms"]:
            report["transferred_partially"].append(f"tempo ramps approximated by steps (max error {r['tempo_ramp_max_error_ms']} ms)")
        for t in sel:
            if t.kind != "midi" or not t.clips:
                continue
            p = uniq(root / "01_MIDI" / "Individual_Tracks" / f"{t.order:02d}_{safe(t.name)}.mid")
            midi_files[t.id] = str(p.relative_to(root)).replace("\\", "/")
            rr = smf.export_project(prj, p, tracks=[t], include_harmony_guide=True, window=window)
            reg(p, "smf_track", track_id=t.id, notes=rr["notes_per_track"].get(t.name, 0))
            gen = [c for c in t.clips if c.source == "generated"]
            orig = [c for c in t.clips if c.source in ("recorded", "imported", "user")]
            for sub, clips in (("Generated_Parts", gen), ("Original_Melodies", orig)):
                if clips:
                    tt = t.model_copy(update={"clips": clips})
                    pp = uniq(root / "01_MIDI" / sub / f"{safe(t.name)}.mid")
                    smf.export_project(prj, pp, tracks=[tt], window=window)
                    reg(pp, f"smf_{sub.lower()}", track_id=t.id)
        for b in prj.blocks:
            if regions and b.name not in regions and b.id not in regions:
                continue
            p = uniq(root / "01_MIDI" / "Composition_Blocks" / f"{safe(b.name)}.mid")
            smf.export_project(prj, p, tracks=sel, window=(b.start, b.end))
            reg(p, "smf_block", block_id=b.id)
        report["transferred_fully"].append("MIDI notes, velocities, channels, CC, pitch bend, program changes (SMF type 1, PPQ 960)")
        report["transferred_fully"].append("tempo, time signatures, markers inside SMF conductor track")
    # ---------------------------------------------------------------- harmony
    if inc["harmony"]:
        hg = next((t for t in prj.tracks if t.role == "harmony_guide"), None)
        if hg:
            p = root / "02_Harmony" / "Harmony_Guide.mid"
            smf.export_project(prj, p, tracks=[hg], window=window)
            reg(p, "harmony_guide")
        chords = [h.model_dump() for h in prj.harmony if not window or window[0] <= h.start < window[1]]
        for c in chords:
            from ..theory.core import CHORD_TEMPLATES
            c["pitch_classes"] = sorted({(c["root_pc"] + i) % 12 for i in CHORD_TEMPLATES.get(c["quality"], (0,))})
            c["bar_beat"] = prj.tempo_map.beat_to_bar(c["start"])
        _wjson(root / "02_Harmony" / "Chord_Progressions.json", {"schema": "rmim.chords/1.0", "chords": chords,
                                                                 "note": "Cubase Chord Track is NOT created automatically; see README_CUBASE_IMPORT.md"})
        reg(root / "02_Harmony" / "Chord_Progressions.json", "chords")
        _wjson(root / "02_Harmony" / "Scale_Map.json", {"scales": [s.model_dump() for s in prj.scales]})
        reg(root / "02_Harmony" / "Scale_Map.json", "scales")
        _wjson(root / "02_Harmony" / "Modulations.json", {"modulations": [m.model_dump() for m in prj.modulations]})
        reg(root / "02_Harmony" / "Modulations.json", "modulations")
        # Scaler-ready: one chord block per section as plain MIDI (one chord per bar-slot, root-position voicings)
        if hg:
            for b in prj.blocks:
                p = uniq(root / "02_Harmony" / "Scaler_MIDI" / f"{safe(b.name)}_chords.mid")
                smf.export_project(prj, p, tracks=[hg], window=(b.start, b.end), include_harmony_guide=True)
                reg(p, "scaler_block", block_id=b.id)
        report["transferred_fully"].append("harmony as MIDI guide + JSON maps (chords, scales, modulations)")
        if rules:
            p = root / "02_Harmony" / "Chords_to_Cubase.mid"
            smf.export_project(prj, p, tracks=[hg], window=window, include_harmony_guide=True)
            reg(p, "chords_to_cubase")
            _wjson(root / "02_Harmony" / "Cubase_Chord_Track_Scales.json",
                   {"schema": "rmim.cubase_scales/1.0", "automatic_scales": False, "scales": rules["scale_plan"],
                    "note": "Chord Track inspector: Automatic Scales OFF, then set each scale event (root + Cubase scale name) at the given bars"})
            reg(root / "02_Harmony" / "Cubase_Chord_Track_Scales.json", "cubase_scales")
            (root / "13_Cubase_Import").mkdir(parents=True, exist_ok=True)
            (root / "13_Cubase_Import" / "Cubase_Steps.md").write_text(cubase_rules.cubase_steps_md(prj), encoding="utf-8")
            reg(root / "13_Cubase_Import" / "Cubase_Steps.md", "cubase_steps")
            report["manual_restore_required"].append(f"press Mute on '{cubase_rules.CHORDS_TRACK_NAME}' after the MIDI import: MIDI files cannot store mute")
            loose = [x for x in rules["scale_plan"] if x["note"]]
            if loose:
                report["manual_restore_required"].append(f"{len(loose)} scale event(s) without an exact Cubase scale: see Cubase_Steps.md")
            report["manual_restore_required"].append("Cubase Chord Track: Create Chord Events from the muted 'CHORDS to Cubase (muted)' track "
                                                      "(Include Bass Notes + Tensions), then Automatic Scales OFF and scales from "
                                                      "Cubase_Chord_Track_Scales.json — see 13_Cubase_Import/Cubase_Steps.md")
        else:
            report["manual_restore_required"].append("Cubase Chord Track: drag Harmony_Guide.mid onto the Chord Track ('Create Chord Symbols') — no verified automatic path")
    # ---------------------------------------------------------------- arrangement
    if inc["arrangement"]:
        secs = []
        for b in prj.blocks:
            secs.append({"id": b.id, "name": b.name, "function": b.function, "start_beat": b.start, "end_beat": b.end,
                         "start_bar": prj.tempo_map.beat_to_bar(b.start)[0], "end_bar": prj.tempo_map.beat_to_bar(b.end)[0],
                         "start_s": round(prj.tempo_map.beats_to_seconds(b.start), 6), "end_s": round(prj.tempo_map.beats_to_seconds(b.end), 6),
                         "tonal_center": b.tonal_center, "mode": b.mode, "intensity": b.intensity, "links": b.links})
        arr = cubase_rules.arranger_plan(prj) if rules else {"parts": [], "split_midi_at_bars": []}
        for sec, part in zip(secs, arr["parts"]):
            sec["arranger_event_name"] = part["event_name"]
        _wjson(root / "03_Arrangement" / "Sections.json", {"sections": secs, "arranger_track": "create events from this list (manual or Import Assistant checklist)",
                                                          "arranger_chain": "Arranger Chain 1 = all parts in order",
                                                          "split_midi_at_bars": arr["split_midi_at_bars"],
                                                          "midi_already_split_at_parts": bool(rules)})
        reg(root / "03_Arrangement" / "Sections.json", "sections")
        with open(root / "03_Arrangement" / "Markers.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["#", "Name", "Start (bars.beats)", "End", "Start (s)", "End (s)", "Start (beats)", "End (beats)"])
            for i, m in enumerate(prj.markers, 1):
                b0, o0 = prj.tempo_map.beat_to_bar(m.beat)
                e = m.end_beat if m.end_beat is not None else m.beat
                b1, o1 = prj.tempo_map.beat_to_bar(e)
                w.writerow([i, m.name, f"{b0}.{int(o0) + 1}", f"{b1}.{int(o1) + 1}", round(prj.tempo_map.beats_to_seconds(m.beat), 4),
                            round(prj.tempo_map.beats_to_seconds(e), 4), m.beat, e])
        reg(root / "03_Arrangement" / "Markers.csv", "markers")
        trans = [{"from": l.get("from"), "to": b.id, "block": b.name} for b in prj.blocks for l in b.links if l.get("type") == "transition" and "from" in l]
        _wjson(root / "03_Arrangement" / "Transitions.json", {"transitions": trans, "modulations": [m.model_dump() for m in prj.modulations]})
        reg(root / "03_Arrangement" / "Transitions.json", "transitions")
        ts = [{"order": t.order, "id": t.id, "name": t.name, "role": t.role, "kind": t.kind, "color": t.color, "parent_id": t.parent_id,
               "mute": t.mute, "volume_db": t.volume_db, "pan": t.pan, "midi_channel": t.midi_channel, "sends": [s.model_dump() for s in t.sends],
               "instrument": t.instrument.name if t.instrument else None, "reaper_guid": t.reaper_guid} for t in sorted(sel, key=lambda x: x.order)]
        _wjson(root / "03_Arrangement" / "Track_Structure.json", {"tracks": ts})
        reg(root / "03_Arrangement" / "Track_Structure.json", "track_structure")
        report["manual_restore_required"].append("Arranger Track events: from Sections.json (no verified automatic creation in Cubase)")
        if rules:
            report["restored_automatically"].append(f"MIDI events split at Arranger parts (bars {', '.join(map(str, arr['split_midi_at_bars'])) or '—'}) "
                                                    "before export; chords track included (mute it by hand)")
        report["transferred_partially"].append("track colours/order/folders: in Track_Structure.json and DAWproject; routing/sends need manual re-creation")
    # ---------------------------------------------------------------- plugins / presets
    deps = []
    if inc["presets"]:
        for t in sel:
            for pl in ([t.instrument] if t.instrument else []) + list(t.fx):
                d = root / "04_VST_Presets" / _vendor_dir(pl.name)
                desc = pl.model_dump()
                desc["track"] = t.name
                desc["state_note"] = ("state_chunk_b64 is a REAPER FX state chunk, NOT a VST3 preset; load in REAPER only"
                                      if pl.state_chunk_b64 else None)
                p = uniq(d / f"{safe(t.name)}__{safe(pl.name)}.json")
                _wjson(p, desc)
                reg(p, "plugin_descriptor", track_id=t.id)
                if pl.vstpreset_file and Path(pl.vstpreset_file).exists():
                    dst = uniq(d / Path(pl.vstpreset_file).name)
                    shutil.copy2(pl.vstpreset_file, dst)
                    reg(dst, "vstpreset", track_id=t.id)
                    report["transferred_fully"].append(f"{t.name}: {pl.name} preset as .vstpreset")
                else:
                    report["transferred_partially"].append(f"{t.name}: {pl.name} — parameters listed, no verified .vstpreset (MIDI + audio render are the fallback)")
                deps.append({"track": t.name, "plugin": pl.name, "vendor": pl.vendor, "format": pl.format, "version": pl.version,
                             "vst3_class_id": pl.vst3_class_id, "ident": pl.ident, "required_libraries": pl.required_libraries})
    _wjson(root / "13_Cubase_Import" / "Dependencies.json", {"plugins": deps})
    reg(root / "13_Cubase_Import" / "Dependencies.json", "dependencies")
    # ---------------------------------------------------------------- automation
    if inc["automation"]:
        lanes = []
        cc_tracks = []
        for t in sel:
            for lane in t.automation:
                rows = [{"beat": p.beat, "seconds": round(prj.tempo_map.beats_to_seconds(p.beat), 6),
                         "bar_beat": prj.tempo_map.beat_to_bar(p.beat), "value_normalized": p.value, "display": p.display, "shape": p.shape}
                        for p in lane.points]
                lanes.append({"track_id": t.id, "track": t.name, "lane_id": lane.id, "target": lane.target, "plugin_id": lane.plugin_id,
                              "param_name": lane.param_name, "param_index": lane.param_index, "param_stable_id": lane.param_stable_id,
                              "units": lane.units, "purpose": lane.purpose, "midi_cc": lane.midi_cc, "points": rows,
                              "restore_order": len(lanes) + 1, "bound": lane.target != "plugin_param" or lane.param_index is not None})
                if lane.midi_cc is not None:
                    cc_tracks.append((t, lane))
        _wjson(root / "05_Automation" / "Envelopes.json", {"schema": "rmim.automation/1.0", "lanes": lanes,
                                                          "note": "Not directly importable as Cubase automation; use the Import Assistant checklist"})
        reg(root / "05_Automation" / "Envelopes.json", "automation_json")
        with open(root / "05_Automation" / "Envelopes.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["track", "lane_id", "target", "param_name", "param_index", "beat", "seconds", "bar", "beat_in_bar", "value", "shape"])
            for L in lanes:
                for r in L["points"]:
                    w.writerow([L["track"], L["lane_id"], L["target"], L["param_name"], L["param_index"], r["beat"], r["seconds"],
                                r["bar_beat"][0], r["bar_beat"][1], r["value_normalized"], r["shape"]])
        reg(root / "05_Automation" / "Envelopes.csv", "automation_csv")
        if cc_tracks:
            from ..ir.model import CCEv, Clip
            tmp = []
            for t, lane in cc_tracks:
                cl = Clip(start=0, length=prj.length_beats(), cc=[CCEv(time=p.beat, controller=lane.midi_cc, value=int(round(p.value * 127)))
                                                                 for p in lane.points])
                tmp.append(t.model_copy(update={"clips": [cl], "name": f"{t.name} CC{lane.midi_cc}"}))
            smf.export_project(prj, root / "05_Automation" / "MIDI_CC.mid", tracks=tmp)
            reg(root / "05_Automation" / "MIDI_CC.mid", "automation_cc")
            report["transferred_fully"].append("automation with confirmed CC mapping as MIDI CC")
        unbound = [L for L in lanes if not L["bound"]]
        if unbound:
            report["manual_restore_required"].append(f"{len(unbound)} semantic automation lanes not yet bound to real plugin parameters")
        report["manual_restore_required"].append("plugin/volume automation: JSON/CSV only — re-draw or use Import Assistant guidance")
    # ---------------------------------------------------------------- audio
    if stems:
        folder = {"dry": "06_Audio_Dry", "wet": "07_Audio_Wet", "group": "08_Group_Stems", "fx": "09_FX_Returns", "instrument": "06_Audio_Dry"}
        for key, kinds in stems.items():
            for kind, src in kinds.items():
                srcp = Path(src)
                if not srcp.exists():
                    report["not_verified"].append(f"stem missing on disk: {src}")
                    continue
                dst = uniq(root / folder.get(kind, "07_Audio_Wet") / f"{safe(key)}__{kind}{srcp.suffix}")
                shutil.copy2(srcp, dst)
                reg(dst, f"stem_{kind}", source_key=key)
        report["transferred_fully"].append("audio stems (copied bit-exact; no normalisation)")
        report["unsupported"].append("importing Wet + Group + FX Return stems together double-sums effects: import one set")
    if reference_mix and Path(reference_mix).exists():
        dst = root / "12_Reference" / "Original_Mix.wav"
        shutil.copy2(reference_mix, dst)
        reg(dst, "reference_mix")
    # ---------------------------------------------------------------- articulations & timbre
    if articulation_maps:
        for name, amap in articulation_maps.items():
            p = root / "10_Articulations" / f"{safe(name)}.json"
            _wjson(p, amap)
            reg(p, "articulation_map")
            pc = root / "10_Articulations" / f"{safe(name)}_ExpressionMap_table.csv"
            with open(pc, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Articulation", "Type", "Status", "Data1", "Data2", "Channel", "Group"])
                for a in amap.get("articulations", []):
                    w.writerow([a.get("name"), a.get("type"), a.get("status"), a.get("data1"), a.get("data2"), a.get("channel"), a.get("group", 1)])
            reg(pc, "expression_map_table")
        report["manual_restore_required"].append("Cubase Expression Maps: build from *_ExpressionMap_table.csv (no verified .expressionmap writer)")
    if timbre_profiles and inc["timbre"]:
        for name, prof in timbre_profiles.items():
            p = root / "11_Timbre_Profiles" / f"{safe(name)}.json"
            _wjson(p, prof)
            reg(p, "timbre_profile")
    # ---------------------------------------------------------------- DAWproject
    if inc["dawproject"]:
        p = root / "13_Cubase_Import" / f"{safe(prj.title)}.dawproject"
        sub = prj.model_copy(update={"tracks": sel})
        r = dawproject.write(sub, p)
        reg(p, "dawproject", xsd_valid=r["validation"].get("valid"))
        report["not_verified"].append("DAWproject import into Cubase 16 (XSD-valid; run the Cubase import test to confirm)")
    # ---------------------------------------------------------------- track mapping, assistant, docs
    mapping = [{"order": t.order, "rmim_id": t.id, "name": t.name, "role": t.role, "reaper_guid": t.reaper_guid,
                "midi_file": midi_files.get(t.id), "midi_channel": t.midi_channel, "mute": t.mute,
                "instrument": t.instrument.name if t.instrument else None} for t in sorted(sel, key=lambda x: x.order)]
    _wjson(root / "13_Cubase_Import" / "Track_Mapping.json", {"tracks": mapping})
    reg(root / "13_Cubase_Import" / "Track_Mapping.json", "track_mapping")
    if mode=="EDITABLE_PRODUCTION":
        dest=root/"13_Cubase_Import"/"Editable_Production.json"
        current=bool(live_capture and live_capture.get("ir_hash")==source_id)
        rows=[]
        for t in sel:
            row=t.model_dump(mode="json",exclude={"clips"})
            for lane in row["automation"]:
                for pt in lane["points"]:
                    pt["seconds"]=prj.tempo_map.beats_to_seconds(pt["beat"])
                    pt["bar_beat"]=prj.tempo_map.beat_to_bar(pt["beat"])
            rows.append(row)
        _wjson(dest,{"schema":"rmim.editable/1","CUBASE_LOCK":True,"native_restore_verified":False,
            "tracks":rows,"live_capture":live_capture if current else None,
            "capture_status":"IR_MATCH_RECHECK_DAW" if current else "ABSENT_OR_STALE",
            "manual":["Check MIDI FX vs audio FX, libraries, sends and sidechains",
                      "Restore plugin states and host automation manually if necessary",
                      "Compare actual REAPER MIDI and Cubase playback before signoff",
                      "Separate live guitar and vocal recordings in Cubase. No mastering in REAPER"]})
        reg(dest,"editable_production")
        report["manual_restore_required"].append("Editable_Production.json: verify live routing, FX order, automation and playback. Not a native Cubase file.")
        if not current:report["not_verified"].append("Missing or stale live FX capture. Run production_capture.")
    assistant_src = Path(__file__).with_name("import_assistant.py")
    shutil.copy2(assistant_src, root / "13_Cubase_Import" / "Import_Assistant" / "import_assistant.py")
    (root / "13_Cubase_Import" / "Import_Assistant" / "run_import_assistant.ps1").write_text(
        "$ErrorActionPreference = 'Stop'\n$here = Split-Path -Parent $MyInvocation.MyCommand.Path\n"
        "python \"$here\\import_assistant.py\" \"$here\\..\\..\" @args\n", encoding="utf-8")
    (root / "README_CUBASE_IMPORT.md").write_text(_readme(prj, mode, report), encoding="utf-8")
    # ---------------------------------------------------------------- incremental diff
    diff = None
    if previous_manifest and Path(previous_manifest).exists():
        diff = incremental_diff(json.loads(Path(previous_manifest).read_text(encoding="utf-8")), prj)
        _wjson(root / "14_Reports" / "Incremental_Diff.json", diff)
    manifest = {"schema": PACKAGE_SCHEMA, "ir_schema": prj.schema_version, "project_id": prj.id, "project_title": prj.title,
                "project_version": prj.version, "mode": mode, "window": window, "track_ids": [t.id for t in sel], "rules_applied": bool(rules), "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "target": "Cubase Pro 16", "ppq": smf.PPQ, "tempo_map": prj.tempo_map.model_dump(),
                "object_hashes": object_hashes(prj), "files": files, "report": report, "incremental_diff": diff}
    _wjson(root / "project_manifest.json", manifest)
    ver = verify_package(root, prj)
    _wjson(root / "14_Reports" / "Compatibility.json", {"report": report, "verification": ver})
    (root / "14_Reports" / "Verification.html").write_text(_html(prj, ver, report), encoding="utf-8")
    (root / "14_Reports" / "Import_Report.md").write_text(_import_report_md(report), encoding="utf-8")
    return {"root": str(root), "mode": mode, "files": len(files), "verification": ver, "report": report, "plan": plan}


def _wjson(path: Path, obj: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=str), encoding="utf-8")


def object_hashes(prj: Project) -> dict:
    out = {}
    for t in prj.tracks:
        out[t.id] = {"name": t.name, "clips": {c.id: c.content_hash() for c in t.clips},
                     "automation": {a.id: a.content_hash() for a in t.automation},
                     "instrument": hashlib.sha256(json.dumps(t.instrument.model_dump() if t.instrument else None, sort_keys=True, default=str).encode()).hexdigest()[:16]}
    out["__harmony__"] = hashlib.sha256(json.dumps([h.model_dump() for h in prj.harmony], sort_keys=True).encode()).hexdigest()[:16]
    out["__blocks__"] = {b.id: hashlib.sha256(json.dumps([b.start, b.end, b.mode, b.tonal_center], default=str).encode()).hexdigest()[:16] for b in prj.blocks}
    return out


def incremental_diff(prev_manifest: dict, prj: Project) -> dict:
    old, new = prev_manifest.get("object_hashes", {}), object_hashes(prj)
    changed, added, removed = [], [], []
    for tid, info in new.items():
        if tid.startswith("__"):
            if old.get(tid) != info:
                changed.append({"object": tid})
            continue
        if tid not in old:
            added.append({"track": info["name"], "id": tid})
            continue
        for kind in ("clips", "automation"):
            for oid, h in info[kind].items():
                if old[tid][kind].get(oid) != h:
                    changed.append({"track": info["name"], "kind": kind, "id": oid})
        if old[tid].get("instrument") != info["instrument"]:
            changed.append({"track": info["name"], "kind": "instrument"})
    for tid in old:
        if not tid.startswith("__") and tid not in new:
            removed.append({"id": tid, "track": old[tid].get("name")})
    return {"from_version": prev_manifest.get("project_version"), "to_version": prj.version, "changed": changed, "added": added,
            "removed": removed, "policy": "the export is written into a new folder; earlier packages and Cubase material are never overwritten"}


def verify_package(root: Path, prj: Project) -> dict:
    vr = VerificationResult("cubase_export")
    man = json.loads((root / "project_manifest.json").read_text(encoding="utf-8"))
    bad = [f["path"] for f in man["files"] if not (root / f["path"]).exists() or sha256(root / f["path"]) != f["sha256"]]
    vr.add_check("files_present_and_checksums", not bad, {"bad": bad[:10], "count": len(man["files"])})
    from ..compose import cubase_rules
    from ..midi.channels import out_channel
    from ..reaper.sync import _dedupe_overlaps
    if man.get("rules_applied"):  # the package holds the project after the standing rules: compare with the same state
        prj = prj.model_copy(deep=True)
        cubase_rules.apply_all(prj)
    window = tuple(man["window"]) if man.get("window") else None
    ids = man.get("track_ids")
    sel = [t for t in prj.tracks if t.kind == "midi" and (ids is None or t.id in ids or t.role == cubase_rules.CHORDS_ROLE)]

    def planned(t, win):
        return _dedupe_overlaps(smf.window_notes(t.clips, win, out_channel(t)))
    full = root / "01_MIDI" / "Full_Project.mid"
    if full.exists():
        tm = smf.window_tempo_map(prj.tempo_map, window) if window else prj.tempo_map
        markers = [m for m in prj.markers if not window or window[0] <= m.beat < window[1]]
        back = smf.read_smf(full)
        tempo_ok = abs(back["tempo"][0]["bpm"] - tm.stepped()[0].bpm) < .01 if back["tempo"] else False
        vr.add_check("tempo_map", tempo_ok, back["tempo"][:4])
        ts = back["time_signatures"][0] if back["time_signatures"] else None
        vr.add_check("time_signature", bool(ts and ts["num"] == tm.time_sigs[0].num and ts["den"] == tm.time_sigs[0].den), ts)
        mk = [m["text"] for m in back["markers"] if m["type"] == "marker" and not m["text"].endswith(" END")]
        vr.add_check("markers", sorted(mk) == sorted(m.name[:60] for m in markers), {"found": len(mk), "expected": len(markers)})
        by_name: dict[str, list[dict]] = {}
        for x in back["tracks"][1:]:
            by_name.setdefault(x["name"], []).append(x)
        for t in sel:
            want = planned(t, window)
            if not want:
                continue
            same = by_name.get(t.name[:60], [])
            got = next((x for x in same if smf.compare_notes(want, x["notes"], tol_beats=1.01 / smf.PPQ)["exact"]), same[0] if same else None)
            if got is None:
                vr.add_check(f"midi_roundtrip:{t.name}", False, "track is missing in Full_Project.mid")
                continue
            same.remove(got)  # tracks with equal names: each file track is counted once
            cmp_ = smf.compare_notes(want, got["notes"], tol_beats=1.01 / smf.PPQ)
            vr.add_check(f"midi_roundtrip:{t.name}", cmp_["exact"], {k: cmp_[k] for k in ("planned", "actual", "matched")})
            vr.add_check(f"no_hanging_notes:{t.name}", got["hanging_notes"] == 0, got["hanging_notes"])
    wrong = []
    for f in man["files"]:
        blk = next((b for b in prj.blocks if b.id == f.get("block_id")), None)
        if f["kind"] not in ("smf_block", "scaler_block") or blk is None or not (root / f["path"]).exists():
            continue
        who = sel if f["kind"] == "smf_block" else [t for t in prj.tracks if t.role == cubase_rules.CHORDS_ROLE][:1]
        want = [n for t in who for n in planned(t, (blk.start, blk.end))]
        have = [n for x in smf.read_smf(root / f["path"])["tracks"] for n in x["notes"]]
        if not smf.compare_notes(want, have, tol_beats=1.01 / smf.PPQ)["exact"]:
            wrong.append(f["path"])
    vr.add_check("section_files", not wrong, {"wrong": wrong[:10]})
    dp = list((root / "13_Cubase_Import").glob("*.dawproject"))
    for p in dp:
        import zipfile
        with zipfile.ZipFile(p) as z:
            v = dawproject.validate(z.read("project.xml"))
        vr.add_check("dawproject_xsd", bool(v.get("valid")), v)
    for f in man["files"]:
        if f["kind"].startswith("stem_"):
            try:
                import soundfile as sf
                info = sf.info(str(root / f["path"]))
                vr.add_check(f"stem_readable:{f['path']}", info.frames > 0, {"seconds": info.duration, "sr": info.samplerate})
            except Exception as e:  # noqa: BLE001
                vr.add_check(f"stem_readable:{f['path']}", False, str(e))
    vr.finish(Level.EXPORT_VERIFIED)
    vr.notes.append("CUBASE_IMPORT_VERIFIED requires a real import test inside Cubase (not performed by this check)")
    return vr.as_dict()


def _readme(prj: Project, mode: str, report: dict) -> str:
    return f"""# {prj.title} — RMIM export for Cubase Pro 16 ({mode})

Generated by REAPER Music Intelligence MCP. Nothing in this folder is a fake .cpr. Everything here is plain,
editable data. Steps in order:

1. Create a new empty Cubase project with the same sample rate (48 kHz recommended).
2. **Tempo, meter and markers:** File > Import > MIDI File… > `01_MIDI/Full_Project.mid`
   (in Preferences > MIDI > MIDI File, enable *Import Markers* and tempo import; choose *Import to: Instrument Tracks*
   if you want instruments created, or *MIDI Tracks*).
   Alternative: File > Import > DAWproject… > `13_Cubase_Import/*.dawproject` (instrument tracks, colours, notes, markers).
   DAWproject import has NOT been verified on your Cubase yet — compare with the MIDI import once.
3. **Chord Track (RMIM rule):** the track *CHORDS to Cubase (muted)* arrives with the MIDI import
   (also `02_Harmony/Chords_to_Cubase.mid`). MIDI files cannot store mute: press **M** on it, otherwise it plays along. Select its events and use *Project > Chord Track > Create Chord Events*
   with Include Bass Notes and Include Tensions. Then turn **Automatic Scales OFF** and set the scale events from
   `02_Harmony/Cubase_Chord_Track_Scales.json`. Scaler blocks per section are in `02_Harmony/Scaler_MIDI/`.
4. **Arranger Track (RMIM rule):** create events from `03_Arrangement/Sections.json` (`arranger_event_name`, bars),
   add them to Arranger Chain 1. MIDI events are already cut at the part boundaries; if you edit, re-split at
   `split_midi_at_bars`. Step-by-step: `13_Cubase_Import/Cubase_Steps.md`.
5. **Instruments:** see `13_Cubase_Import/Dependencies.json` and `04_VST_Presets/`. Load the listed plugin and the
   `.vstpreset` when present; otherwise use the parameter list and the audio render.
6. **Audio:** stems in 06–09 all start at project start (bar 1). Import ONE of: wet stems, or dry stems + group stems + FX returns.
7. **Automation:** `05_Automation/Envelopes.csv` lists every point (bars, seconds, normalized values).

Run `13_Cubase_Import/Import_Assistant/run_import_assistant.ps1` to check integrity, plugins and libraries and to get
a personalised restore checklist.

Manual steps: {len(report['manual_restore_required'])} — see 14_Reports/Import_Report.md.
"""


def _import_report_md(report: dict) -> str:
    titles = {"transferred_fully": "Перенесено полностью", "transferred_partially": "Перенесено частично",
              "restored_automatically": "Восстановлено автоматически", "manual_restore_required": "Требует ручного восстановления",
              "unsupported": "Не поддерживается", "not_verified": "Не проверено"}
    out = ["# Import Report\n"]
    for k, t in titles.items():
        out.append(f"## {t}\n")
        out += [f"- {x}" for x in report.get(k, [])] or ["- —"]
        out.append("")
    return "\n".join(out)


def _html(prj: Project, ver: dict, report: dict) -> str:
    rows = "".join(f"<tr class='{'ok' if c['passed'] else 'bad'}'><td>{html.escape(c['check'])}</td><td>{'✔' if c['passed'] else '✘'}</td>"
                   f"<td><code>{html.escape(json.dumps(c['evidence'], default=str)[:300])}</code></td></tr>" for c in ver["checks"])
    rep = "".join(f"<h3>{html.escape(k)}</h3><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in v) or '<li>—</li>'}</ul>" for k, v in report.items())
    return f"""<!DOCTYPE html><html lang="ru"><meta charset="utf-8"><title>{html.escape(prj.title)} — verification</title>
<style>body{{font:14px/1.5 system-ui;margin:2rem;max-width:1100px}}table{{border-collapse:collapse;width:100%}}td{{border-bottom:1px solid #ddd;padding:4px 8px;vertical-align:top}}
.ok td:nth-child(2){{color:#1a7f37}}.bad td:nth-child(2){{color:#c62828}}code{{font-size:12px}}</style>
<h1>{html.escape(prj.title)}</h1><p>Level: <b>{ver['level']}</b> — {ver['passed']}/{ver['total']} checks passed.</p>
<table>{rows}</table><h2>Transfer report</h2>{rep}</html>"""
