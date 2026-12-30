"""Plug-ins, faders and automation of the project that is open in Cubase, through the bridge (cubase_live_worker.py). Every change is read back."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Literal, Optional

from .plugins import intelligence as pi
from .registry import op
from .verify.engine import Level, VerificationResult

LOOK = "a plug-in can keep a sound apart from its parameters: look at its window and listen before calling it done"


def _label(s: str) -> str:
    name = re.sub(r"[^\w .-]+", "_", s).strip(" .")
    if not name:
        raise ValueError("give a label")
    return name


class CubaseOps:
    # ================================================================== plugin.*
    @op("plugin", "Plug-ins installed in Cubase, from its own list: name, vendor, category, uid. query searches name, vendor and category (acustica also finds the vendor name Acqua); kind = instrument | effect. track: any track with "
        "such a slot (default: the selected one). Reads only.", needs_cubase=True, high_level=True)
    def plugin_scan(self, query: str = "", kind: Optional[Literal["instrument", "effect"]] = None, track: Optional[str] = None, limit: int = 100) -> dict:
        r = self._live({"action": "find_plugins", "query": query, "kind": kind, "track": track, "limit": max(1, min(limit, 1000))}, 60)
        items = [pi.describe_plugin(x) for x in r["items"]]
        return {"count": len(items), "limit_reached": len(items) >= limit, "plugins": items}

    @op("plugin", "Instrument, inserts, fader, pan and mute of tracks in the open Cubase project. Slot 0 = instrument, 1.. = inserts. Selects the tracks one after another, changes nothing.",
        needs_cubase=True, high_level=True)
    def plugin_slots(self, tracks: Optional[list[str]] = None) -> dict:
        r = self._live({"action": "slots", "tracks": tracks}, 60 + 15 * len(tracks or range(32)))
        return {"tracks": r["tracks"]}

    @op("plugin", "Load a plug-in into a slot of a track in the open Cubase project, by its exact name from plugin_scan. An occupied slot is left alone unless replace=true (its settings are lost then). "
        "Without confirm only what would be done. The project is not saved.", mutates_cubase=True)
    def plugin_load(self, track: str, name: str, slot: int = 1, vendor: Optional[str] = None, replace: bool = False, confirm: bool = False) -> dict:
        plan = {"track": track, "slot": slot, "plugin": name, "replaces_a_loaded_one": replace}
        if not confirm:
            return {"status": "PLAN_ONLY", "plan": plan, "next": "after the user's yes call again with confirm=true"}
        r = self._live({"action": "load_plugin", "track": track, "slot": slot, "name": name, "vendor": vendor, "replace": replace}, 120)
        a, z = (re.sub(r"\W", "", (x or "").lower()) for x in (r["asked"], r["plugin"]))
        ok = bool(z) and (a in z or z in a)
        return {"status": "STATE_VERIFIED" if ok else "NOT_VERIFIED", **{k: r[k] for k in ("track", "slot", "asked", "before", "plugin")},
                "note": "loaded" if ok else "the slot does not show this name: look at the track in Cubase"}

    @op("plugin", "Real parameters of a loaded plug-in in Cubase: index, name, normalized value, what is displayed. slot 0 = instrument, 1.. = inserts; text filters names. Some plug-ins "
        "(Acustica Audio) show them only after their window was opened once.", needs_cubase=True)
    def plugin_get_parameters(self, track: str, slot: int = 0, text: Optional[str] = None, limit: int = 1024) -> dict:
        r = self._live({"action": "params", "track": track, "slot": slot, "filter": text, "limit": max(1, min(limit, 8192))}, 180)
        r.pop("ok")
        if not r["params"]:
            r["note"] = "no parameters found: open the window of the plug-in once in Cubase, then repeat" if not text else "no parameter name contains this text"
        return r

    @op("plugin", "Capability profile from a real scan in Cubase: which parameters look like cutoff, attack, release, macro..., .vstpreset files on disk, known limits of the plug-in.",
        needs_cubase=True, high_level=True)
    def plugin_scan_capabilities(self, track: str, slot: int = 0) -> dict:
        scan = self.plugin_get_parameters(track, slot, limit=8192)
        name = scan["plugin"] or ""
        files = pi.find_vstpresets(name, extra_dirs=self.cfg.preset_dirs)
        prof = {**pi.capability_profile(name, scan, files), "track": track, "slot": slot, "vstpreset_examples": files[:20]}
        (self.cfg.ws / "presets" / f"capability_{_label(name or 'plugin')}.json").write_text(json.dumps(prof, indent=1, ensure_ascii=False), encoding="utf-8")
        return prof

    @op("plugin", "Set parameters of a plug-in in Cubase and read them back. values = [{index, normalized 0..1}] or [{index, display: '250 Hz'}]; index from plugin_get_parameters. plugin = its expected name, "
        "a guard against the wrong slot. The values before are saved under undo_label (plugin_restore_state). Without confirm only the plan.", mutates_cubase=True)
    def plugin_set_parameters(self, track: str, values: list[dict], slot: int = 0, plugin: Optional[str] = None, confirm: bool = False) -> dict:
        for v in values:
            if "index" not in v or ("normalized" in v) == ("display" in v) or ("normalized" in v and not 0 <= float(v["normalized"]) <= 1):
                raise ValueError("each value needs index and either normalized (0..1) or display")
        if not values or len({v["index"] for v in values}) != len(values):
            raise ValueError("give each parameter once")
        if not confirm:
            return {"status": "PLAN_ONLY", "track": track, "slot": slot, "values": values, "next": "after the user's yes call again with confirm=true"}
        r = self._live({"action": "set_params", "track": track, "slot": slot, "plugin": plugin, "values": values}, 120 + len(values))
        base = label = f"undo_{time.strftime('%Y%m%d_%H%M%S')}"
        k = 2
        while self._state_file(label).exists():  # two changes within a second
            label, k = f"{base}_{k}", k + 1
        self._state_write(label, r["track"], r["slot"], r["plugin"], [{"index": x["index"], "name": x["name"], "normalized": x["before"], "display": x["before_display"]} for x in r["results"]])
        vr = VerificationResult("plugin_set_parameters")
        for x in r["results"]:
            vr.add_check(f"{x['name']} ({x['index']})", x["applied"], x)
        return {"plugin": r["plugin"], "results": r["results"], "others_moved": r["others_moved"], "undo_label": label, "verification": vr.finish(Level.STATE_VERIFIED).as_dict(), "note": LOOK}

    def _state_file(self, label: str) -> Path:
        return self.cfg.ws / "presets" / f"{_label(label)}.nocturnestate.json"

    def _state_write(self, label: str, track: str, slot: int, plugin: str, params: list[dict]) -> Path:
        f = self._state_file(label)
        f.write_text(json.dumps({"label": label, "track": track, "slot": slot, "plugin": plugin, "params": params, "kind": "parameter_snapshot"}, ensure_ascii=False, indent=1), encoding="utf-8")
        return f

    @op("plugin", "List .vstpreset files on disk for a plug-in, ranked by the words of a timbre kind when one is given. Loading one is a click in the header of the plug-in window.")
    def plugin_list_presets(self, plugin_name: str, kind: Optional[str] = None, limit: int = 30) -> dict:
        from .compose.sound_design import TimbreSpec
        files = pi.find_vstpresets(plugin_name, extra_dirs=self.cfg.preset_dirs)
        rows = [{"name": Path(f).stem, "path": f} for f in files]
        if kind:
            spec = TimbreSpec.from_kind(kind)
            rows = sorted(({**r, "score": pi.score_preset_name(r["name"], spec.keywords, spec.avoid)} for r in rows), key=lambda r: -r["score"])
        return {"found": len(files), "presets": rows[:limit], "note": "factory content inside .vstsound or the plug-in's own browser is not visible here"}

    @op("plugin", "Save the parameter values of a plug-in in Cubase under a label. This is a list of parameters, not a VST3 preset: samples and internal settings are not in it.", needs_cubase=True)
    def plugin_save_state(self, track: str, label: str, slot: int = 0) -> dict:
        scan = self.plugin_get_parameters(track, slot, limit=8192)
        if not scan["params"]:
            raise ValueError(scan["note"])
        f = self._state_file(label)
        if f.exists():
            raise ValueError(f"a state '{label}' exists already: take another label")
        self._state_write(label, track, slot, scan["plugin"], scan["params"])
        if self.project:
            self.memory.remember(self.project.id, "timbre_choice", label, {"plugin": scan["plugin"], "track": track, "slot": slot, "file": str(f)})
        return {"saved": str(f), "plugin": scan["plugin"], "params": len(scan["params"]), "complete": scan["complete"]}

    @op("plugin", "Put back parameter values saved by plugin_save_state or by plugin_set_parameters (undo_label), read back afterwards. Only values that differ are set. Without confirm only the list.",
        mutates_cubase=True)
    def plugin_restore_state(self, label: str, track: Optional[str] = None, slot: Optional[int] = None, confirm: bool = False) -> dict:
        d = json.loads(self._state_file(label).read_text(encoding="utf-8"))
        track, slot = track or d["track"], d["slot"] if slot is None else slot
        scan = self.plugin_get_parameters(track, slot, limit=8192)
        if scan["plugin"] != d["plugin"]:
            raise ValueError(f"this state belongs to '{d['plugin']}', the slot holds '{scan['plugin']}'")
        now = {p["index"]: p["normalized"] for p in scan["params"]}
        diff = [{"index": p["index"], "normalized": p["normalized"]} for p in d["params"] if p["normalized"] is not None and abs((now.get(p["index"]) or 0) - p["normalized"]) > .002]
        if not diff:
            return {"status": "STATE_VERIFIED", "changed": 0, "note": "every value is already the saved one"}
        if not confirm:
            return {"status": "PLAN_ONLY", "to_change": len(diff), "values": diff[:40], "next": "after the user's yes call again with confirm=true"}
        return self.plugin_set_parameters(track, diff, slot, d["plugin"], confirm=True)

    # ================================================================== mixer
    @op("mixing", "Move faders in the open Cubase project and read them back: moves = [{track, db}] (level) or [{track, by_db}] (change). Not while it plays. Without confirm only the plan. "
        "A fader with volume automation is moved back by Cubase on playback.", mutates_cubase=True)
    def mixing_apply(self, moves: list[dict], confirm: bool = False) -> dict:
        for m in moves:
            if not m.get("track") or (m.get("db") is None) == (m.get("by_db") is None):
                raise ValueError("each move needs track and either db or by_db")
        if not moves:
            raise ValueError("no moves")
        if not confirm:
            return {"status": "PLAN_ONLY", "moves": moves, "next": "after the user's yes call again with confirm=true"}
        r = self._live({"action": "faders", "moves": moves}, 60 + 15 * len(moves))
        return {"status": "STATE_VERIFIED" if all(x["applied"] for x in r["results"]) else "PARTIALLY_VERIFIED", "results": r["results"], "undo": [{"track": x["track"], "db": x["before_db"]} for x in r["results"]
                                                                                                                                        if x["applied"] and x["before_db"] is not None]}

    @op("cubase", "Note down instruments, inserts and faders of the open Cubase project in the project memory; cubase_export_project puts them into its package.", needs_cubase=True)
    def cubase_capture_mixer(self, tracks: Optional[list[str]] = None) -> dict:
        from .production import digest
        p = self._p()
        rows = self.plugin_slots(tracks)["tracks"]
        self.memory.remember(p.id, "production", "mixer", {"tracks": rows, "ir_hash": digest(p.model_dump(mode="json")), "at": time.strftime("%Y-%m-%d %H:%M:%S")})
        return {"tracks": len(rows), "problems": [r for r in rows if r.get("problem")], "not_captured": "sends, groups, side chains, strip modules, automation, settings inside the plug-ins (plugin_save_state)"}

    # ================================================================== automation
    @op("automation", "Bind a planned lane (e.g. filter_cutoff) to a parameter that the plug-in in Cubase really has. cubase_track and slot: where the plug-in is.", needs_cubase=True)
    def automation_bind(self, track: str, lane_id: str, cubase_track: Optional[str] = None, slot: int = 0) -> dict:
        t = self._p().track(track)
        lane = next((x for x in t.automation if x.id == lane_id), None)
        if lane is None:
            raise KeyError(f"no lane '{lane_id}' on '{t.name}'. Lanes: {[x.id for x in t.automation]}")
        scan = self.plugin_get_parameters(cubase_track or t.name, slot, limit=8192)
        found = pi.resolve(scan["params"], lane.param_name or "")
        if not found:
            return {"bound": False, "reason": f"'{scan['plugin']}' shows no parameter like '{lane.param_name}'", "candidates": []}
        lane.param_index, lane.plugin_id = found[0]["index"], f"{scan['plugin']} (slot {slot})"
        self._save()
        return {"bound": True, "plugin": scan["plugin"], "param": found[0], "alternatives": found[1:]}

    @op("automation", "The planned automation of a track as a table to draw in Cubase: lane, bar, beat, value in percent, shape of the curve. Nocturne does not write automation into Cubase.")
    def automation_steps(self, track: str) -> dict:
        p = self._p()
        t, tm = p.track(track), p.tempo_map
        shapes = {"square": "Jump", "linear": "Ramp"}
        lanes = [{"lane": x.id, "target": x.param_name or x.target, "bound_to": x.plugin_id, "purpose": x.purpose,
                  "points": [{"bar": tm.beat_to_bar(q.beat)[0], "beat": round(tm.beat_to_bar(q.beat)[1] + 1, 3), "percent": round(q.value * 100, 1), "curve": shapes.get(q.shape, "Bezier")} for q in x.points]}
                 for x in t.automation]
        return {"status": "MANUAL_ACTION_REQUIRED", "track": t.name, "lanes": lanes,
                "how": "show the lane under the track (Show/Hide Automation), choose the parameter, draw the points with the Draw tool; few points with curves are easier to keep than many. Then play it back and look at the lane"}

    # ================================================================== verification
    @op("verification", "Compare all notes of the current project with the project OPEN in Cubase (Cubase writes its own MIDI file, nothing is changed). Muted tracks are not readable.", needs_cubase=True, high_level=True)
    def verify_midi(self, project_path: Optional[str] = None) -> dict:
        from . import cubase_refine as cr
        cpr = project_path or cr.State(self.cfg.ws, self._p()).cpr
        if not cpr:
            raise ValueError("give project_path, the .cpr file of the project that is open in Cubase")
        f = self.cfg.check_path(cpr, must_exist=True)
        job = self._live_job("read", str(f))
        r = self._live(job, 60)
        out = self.cubase_compare_projects(job["out"])
        muted = {t["name"] for t in r["tracks"] if t["mute"]}
        for n, v in out["tracks"].items():
            if n in muted and isinstance(v, str):
                out["tracks"][n] = "muted in Cubase, not readable"
        return {**out, "file": job["out"]}

    @op("cubase", "What Nocturne can and cannot do with Cubase 16 (each with its proof).", high_level=True)
    def cubase_scan_capabilities(self) -> dict:
        from .export.cubase import MODES
        caps: dict[str, Any] = {
            "open project, notes and controllers": "read and written through the bridge, compared note by note (cubase_live_open, cubase_live_apply)",
            "Melodic Pattern Sequencer": "notes entered step by step and proved (cubase_pattern_*); track, steps, scale and placing by hand",
            "plug-ins": "list, load, parameters with read-back (plugin_*); Acustica Audio only after its window was opened once",
            "faders": "moved and read back (mixing_apply)",
            "audio": "exported by the user (File > Export > Audio Mixdown, Multiple); measured here (sound_test_measure, mixing_check_stems)",
            "automation": "planned (automation_steps) and drawn by mouse, or written into a track archive (cubase_archive_write) that is imported by hand",
            "Chord Track, Arranger Track": "no interface: steps for the user",
            ".cpr": "neither read nor written (no documented format)", "Expression Maps": "tables and clean MIDI; no writer for .expressionmap",
            "DAWproject 1.0": "valid against its schema; the import into Cubase is not proved on this machine"}
        return {"capabilities": caps, "export_modes": MODES}
