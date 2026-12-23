"""RMIM service, part 2: arrangement, transitions, MIDI performance, plugins, sound design, audio, reference,
Scaler, automation, mixing/mastering, Cubase export, verification, memory, transactions and workflows."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Literal, Optional

from .ir.model import AutomationLane, AutoPoint, Clip, NoteEv, PluginRef, Track
from .registry import op
from .service import NoteList, RMIMService, _notes
from .theory.core import Note, Scale, TimedChord, notes_from, parse_chord, pc as to_pc
from .verify.engine import Level, VerificationResult, verify_envelope, verify_param_change


from .production import Production
from .scaler.ops import ScalerOps

class RMIMServiceExt(ScalerOps, Production, RMIMService):
    # ================================================================== arrangement.*
    @op("arrangement", "Create a full arrangement (form A/B/C/D…, intensity curve, instrument entries/exits, transitions) — alias of composition_generate with an explicit section plan.",
        high_level=True)
    def arrangement_create(self, sections: list[dict], title: str = "RMIM Arrangement", style: str = "dark_ambient", root: str = "D",
                           mode: Optional[str] = None, tempo: Optional[float] = None, seed: int = 1, roles: Optional[list[str]] = None) -> dict:
        return self.composition_generate(title=title, style=style, root=root, mode=mode, tempo=tempo, sections=sections, seed=seed, roles=roles)

    @op("arrangement", "Dramaturgy analysis: intensity curve, entries/exits, climax position, contrast, verbatim repetition.")
    def arrangement_analyze(self) -> dict:
        from .compose.arrangement import arrangement_analysis
        return arrangement_analysis(self._p())

    @op("arrangement", "Develop one section (new seed / intensity / mode), keeping user-edited parts.")
    def arrangement_develop_section(self, block: str, seed: int = 3, intensity: Optional[float] = None, mode: Optional[str] = None) -> dict:
        return self.composition_develop_block(block, seed, intensity, mode)

    @op("arrangement", "Show orchestration per section (which roles play, registers, densities) and role thresholds.")
    def arrangement_orchestrate(self) -> dict:
        from .compose.arrangement import ROLE_THRESHOLDS, arrangement_analysis
        return {"thresholds": ROLE_THRESHOLDS, "sections": arrangement_analysis(self._p())["sections"]}

    @op("arrangement", "Compare stored arrangement/harmony variants of the project.")
    def arrangement_compare_variants(self, family: Optional[str] = None) -> dict:
        p = self._p()
        return {"variants": self.memory.list_variants(p.id, family)}

    @op("arrangement", "Concrete improvement suggestions for the arrangement.")
    def arrangement_suggest_improvements(self) -> dict:
        from .compose.arrangement import arrangement_analysis
        a = arrangement_analysis(self._p())
        return {"suggestions": a["suggestions"] or ["no structural problems detected; consider timbral contrast between adjacent sections"]}

    # ================================================================== transition.*
    @op("transition", "Analyse two adjacent sections (keys, common tones, density, entering/leaving instruments).")
    def transition_analyze(self, from_block: str, to_block: str) -> dict:
        from .compose.arrangement import analyze_transition
        return analyze_transition(self._p(), from_block, to_block)

    @op("transition", "Several transition options with logic, duration, contrast, harmony changes, parts, automation and emotional effect.",
        high_level=True)
    def transition_suggest(self, from_block: str, to_block: str) -> dict:
        from .compose.arrangement import suggest_transitions
        return suggest_transitions(self._p(), from_block, to_block)

    @op("transition", "Realise a transition option in the IR (clips/automation). Audition it in REAPER with project_push_to_reaper before keeping.",
        high_level=True)
    def transition_generate(self, from_block: str, to_block: str, kind: str, bars: int = 2) -> dict:
        from .compose.arrangement import generate_transition
        r = generate_transition(self._p(), from_block, to_block, kind, bars)
        self._save()
        return r

    @op("transition", "Transition by modulation between the sections' scales (pivot / common tone / modal / chromatic / mediant).")
    def transition_generate_modulation(self, from_block: str, to_block: str, strategy: str = "pivot_chord", bars: int = 2) -> dict:
        return self.transition_generate(from_block, to_block, strategy, bars)

    @op("transition", "Transition automation only (filter sweep / reverb tail / volume cross-fade).")
    def transition_generate_automation(self, from_block: str, to_block: str, kind: Literal["filter_sweep", "reverb_tail", "timbral_morph"] = "filter_sweep",
                                       bars: int = 2) -> dict:
        return self.transition_generate(from_block, to_block, kind, bars)

    # ================================================================== midi.*
    @op("midi", "List MIDI input/output devices as REAPER sees them.", needs_reaper=True)
    def midi_list_devices(self) -> dict:
        code = ("local r={inputs={},outputs={}} for i=0,reaper.GetNumMIDIInputs()-1 do local ok,n=reaper.GetMIDIInputName(i,'') "
                "if ok then r.inputs[#r.inputs+1]={index=i,name=n} end end for i=0,reaper.GetNumMIDIOutputs()-1 do "
                "local ok,n=reaper.GetMIDIOutputName(i,'') if ok then r.outputs[#r.outputs+1]={index=i,name=n} end end return r")
        return self._b().send("run_script", {"code": code}).get("data", {}).get("return_value")

    def _ensure_jsfx(self) -> dict:
        """Install RMIM_ScaleMapper.jsfx into REAPER's Effects/RMIM folder (via the bridge, idempotent)."""
        src = Path(self.cfg.home) / "jsfx" / "RMIM_ScaleMapper.jsfx"
        txt = src.read_text(encoding="utf-8")
        code = ("local p=reaper.GetResourcePath()..'/Effects/RMIM' reaper.RecursiveCreateDirectory(p,0) "
                "local f=io.open(p..'/RMIM_ScaleMapper.jsfx','wb') f:write(args.src) f:close() return p")
        return self._b().send("run_script", {"code": code, "args": {"src": txt}}).get("data", {})

    @op("midi", "Prepare MIDI recording on a track: input device, arm, monitoring, chromatic only, no JSFX.",
        mutates_reaper=True)
    def midi_prepare_input(self, track_guid: str, device_index: int = 62, channel: int = 0, map_mode: Literal["chromatic", "lock_nearest", "lock_down",
                           "lock_up", "lock_block", "white_keys"] = "chromatic", root: str = "D", mode: str = "phrygian", input_quantize: str = "off") -> dict:
        from .theory.core import mode_intervals
        if map_mode!="chromatic" or input_quantize!="off":
            return {"blocked":True,"reason":"No JSFX in DMPS. Record chromatic, then map or quantize the notes.",
                    "use_instead":["midi_map_to_mode","midi_quantize"]}
        mask = sum(1 << i for i in mode_intervals(mode))
        mm = ["chromatic", "lock_nearest", "lock_down", "lock_up", "lock_block", "white_keys"].index(map_mode)
        qg = ["off", "1/4", "1/8", "1/16", "1/32", "1/8T", "1/16T"].index(input_quantize)
        code = f"""
local tr=nil for i=0,reaper.CountTracks(0)-1 do local t=reaper.GetTrack(0,i) if reaper.GetTrackGUID(t)==args.g then tr=t end end
if not tr then error('NO_TRACK') end
reaper.SetMediaTrackInfo_Value(tr,'I_RECINPUT',4096+({device_index}<<5)+{channel + 1 if channel >= 0 else 0})
reaper.SetMediaTrackInfo_Value(tr,'I_RECMODE',0) reaper.SetMediaTrackInfo_Value(tr,'I_RECMON',1) reaper.SetMediaTrackInfo_Value(tr,'I_RECARM',1)
return {{recinput=reaper.GetMediaTrackInfo_Value(tr,'I_RECINPUT')}}"""
        res = self._b().send("run_script", {"code": code, "args": {"g": track_guid}}).get("data", {}).get("return_value")
        return {"prepared": res, "note": "Chromatic input, no JSFX."}

    @op("midi", "Start recording (transport record). Stop with midi_stop_recording.", mutates_reaper=True, name="midi_record")
    def midi_record(self) -> dict:
        return self._b().send("record", {}).get("data", {})

    @op("midi", "Stop recording and read back what was recorded on the track.", mutates_reaper=True)
    def midi_stop_recording(self, track_guid: str) -> dict:
        self._b().send("stop", {})
        back = self._b().lua("read_track_notes", track=track_guid)
        return {"notes": len(back.get("notes", [])), "items": back.get("items")}

    @op("midi", "Live scale lock: blocked (it needs a JSFX). Record chromatic, then use midi_map_to_mode.", mutates_reaper=True)
    def midi_enable_scale_lock(self, track_guid: str, root: str, mode: str, strategy: Literal["lock_nearest", "lock_down", "lock_up", "lock_block"] = "lock_nearest",
                               device_index: int = 62) -> dict:
        return self.midi_prepare_input(track_guid, device_index, 0, strategy, root, mode)

    @op("midi", "Live White Keys Mode: blocked (it needs a JSFX). Record chromatic, then use midi_map_to_mode(map_mode='white_keys').", mutates_reaper=True)
    def midi_enable_white_keys_mode(self, track_guid: str, root: str, mode: str, device_index: int = 62) -> dict:
        return self.midi_prepare_input(track_guid, device_index, 0, "white_keys", root, mode)

    @op("midi", "Live input quantization: blocked (it needs a JSFX). Record, then use midi_quantize.", mutates_reaper=True)
    def midi_enable_input_quantization(self, track_guid: str, grid: str = "1/16", device_index: int = 62) -> dict:
        return self.midi_prepare_input(track_guid, device_index, 0, "chromatic", "C", "chromatic", grid)

    @op("midi", "Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize); on a REAPER track if track_guid is given.",
        high_level=True)
    def midi_quantize(self, notes: Optional[NoteList] = None, track_guid: Optional[str] = None, grid: str = "1/16", strength: float = 1.0,
                      swing: float = 0.0, quantize_ends: bool = False, duration_grid: Optional[str] = None, window: float = 1.0,
                      groove: Optional[list[float]] = None) -> dict:
        from .midi.performance import quantize
        if track_guid:
            back = self._b().lua("read_track_notes", track=track_guid)
            notes = [{"pitch": n[0], "start": n[1], "duration": n[2], "velocity": n[3], "channel": n[4]} for n in back["notes"]]
        q = quantize(notes or [], grid, strength, swing, quantize_ends, duration_grid, window, groove)
        out = {"notes": _notes(q)}
        if track_guid:
            start = min(n.start for n in q) if q else 0
            end = max(n.end for n in q) if q else 0
            cid = f"quantized_{int(time.time())}"
            self._b().lua("insert_clip", track=track_guid, start_qn=start, length_qn=end - start,
                          notes=[[n.pitch, n.start - start, n.duration, n.velocity, n.channel] for n in q], name="quantized take", rmim_clip_id=cid)
            out["written_to_reaper"] = {"new_item": cid, "note": "original take kept; the quantized version is a new item (non-destructive)"}
        return out

    @op("midi", "Analyse MIDI (notes or .mid file): modes, phrases, motifs, chords.")
    def midi_analyze(self, notes: Optional[NoteList] = None, midi_path: Optional[str] = None, track_index: int = 1) -> dict:
        from .midi.smf import read_smf
        if midi_path:
            d = read_smf(self.cfg.check_path(midi_path, must_exist=True))
            notes = d["tracks"][min(track_index, len(d["tracks"]) - 1)]["notes"]
        return {"melodic": self.composition_analyze(notes), "harmonic": self.harmony_analyze(notes) if notes else None}

    @op("midi", "Edit notes: transpose, diatonic shift, velocity scale/offset, length scale, legato.")
    def midi_edit(self, notes: NoteList, transpose: int = 0, diatonic_steps: int = 0, root: Optional[str] = None, mode: Optional[str] = None,
                  velocity_scale: float = 1.0, velocity_add: int = 0, length_scale: float = 1.0, legato: bool = False, humanize: float = 0.0, seed: int = 0) -> dict:
        from .midi.performance import edit_notes, humanize as hum
        sc = Scale(to_pc(root), mode) if root and mode else None
        ns = edit_notes(notes, transpose=transpose, velocity_scale=velocity_scale, velocity_add=velocity_add, length_scale=length_scale,
                        legato=legato, scale=sc, diatonic_steps=diatonic_steps)
        if humanize:
            ns = hum(ns, .01 * humanize, 6 * humanize, seed)
        return {"notes": _notes(ns)}

    @op("midi", "Map notes into a mode (white-keys mapping / scale lock) offline, after recording.")
    def midi_map_to_mode(self, notes: NoteList, root: str, mode: str, map_mode: str = "white_keys", anchor: int = 60) -> dict:
        from .midi.performance import ScaleMapper
        m = ScaleMapper(to_pc(root), mode, map_mode, anchor)
        out = []
        for n in notes_from(notes):
            p = m.map_note(n.pitch)
            if p is not None:
                out.append(Note(p, n.start, n.duration, n.velocity, n.channel))
        return {"notes": _notes(out), "dropped": len(notes) - len(out)}

    @op("midi", "Export the current project (or selected tracks) as SMF type 1.")
    def midi_export(self, filename: str = "", tracks: Optional[list[str]] = None) -> dict:
        from .midi.smf import export_project
        p = self._p()
        sel = [t for t in p.tracks if not tracks or t.id in tracks or t.name in tracks]
        path = self.cfg.ws / "exports" / (filename or f"{p.title}.mid")
        return export_project(p, path, tracks=sel)

    # ================================================================== plugin.*
    @op("plugin", "Inventory of installed plugins as REAPER reports them (format, vendor, ident, adapter).", needs_reaper=True, high_level=True)
    def plugin_scan(self, instruments_only: bool = False, query: str = "") -> dict:
        from .plugins.intelligence import parse_installed
        code = "local r={} local i=0 while true do local ok,n,id=reaper.EnumInstalledFX(i) if not ok then break end r[#r+1]=n..' || '..id i=i+1 end return r"
        lst = self._b().send("run_script", {"code": code}).get("data", {}).get("return_value") or []
        items = [parse_installed(x) for x in lst]
        if instruments_only:
            items = [x for x in items if x.get("instrument")]
        if query:
            items = [x for x in items if query.lower() in x.get("raw", "").lower()]
        return {"count": len(items), "plugins": items}

    @op("plugin", "Load a plugin on a track (by name as in REAPER's FX browser) and return its GUID.", mutates_reaper=True)
    def plugin_load(self, track_guid: str, name: str, input_fx: bool = False) -> dict:
        import re
        if re.search(r"(?i)^(?:JS:|JSFX:)|\bCockos\b|\bRea(?:EQ|Verb|Comp|Gate|Delay|Pitch|Tune|Fir|Xcomp|Surround|Stream|Insert|Samplomatic|Synth|ControlMIDI)",name.strip()):
            raise ValueError("DMPS forbids JSFX and Cockos FX")
        self._require_vst3(name)
        return self._b().lua("fx_add", track=track_guid, name=name, input_fx=input_fx)

    def _require_vst3(self,name):
        matches=[p for p in self.plugin_scan()['plugins'] if p.get('format')=='VST3'
                 and name==p['raw'].partition(' || ')[0] and 'cockos' not in p['raw'].lower()]
        if len(matches)!=1:
            raise ValueError('Select one exact VST3 or VST3i display name from plugin_scan')

    @op("plugin", "Real parameter scan (names, normalized + display values, steps/toggles, VST3 param idents) of a loaded plugin.", needs_reaper=True)
    def plugin_get_parameters(self, track_guid: str, fx_guid: str, first: int = 0, limit: Optional[int] = None) -> dict:
        if first < 0 or (limit is not None and limit < 1):
            raise ValueError("Invalid parameter range")
        page = lambda pos, size: self._b().lua("fx_params", track=track_guid, fx=fx_guid, first=pos, limit=size)
        result = page(first, min(512, limit or 512))
        total = result["count"]
        end = min(total, first + limit) if limit else total
        if total > 131072:
            raise ValueError("Unexpected parameter count")
        rows = []
        chunk = result
        while first + len(rows) < end:
            pos = first + len(rows)
            if rows:
                chunk = page(pos, min(512, end-pos))
            block = chunk.get("params") or []
            if (chunk["count"] != total or chunk.get("preset") != result.get("preset")
                    or not block or pos+len(block)>end
                    or any(p["index"]!=pos+i for i,p in enumerate(block))):
                raise ValueError("Parameter page missing or plugin changed during scan")
            rows.extend(block)
        return dict(result, params=rows, complete=first==0 and len(rows)==total,
                    normalized_suspect=self._flat_display(rows))

    @staticmethod
    def _flat_display(rows):
        named = [p for p in rows if p['index'] < 256 and p.get('display') and not p['name'].startswith(('#','MIDI CC'))]
        return (len(named)>=16 and len({p['display'] for p in named})>=6
                and all(p['normalized']==0 for p in named))

    def _guard_scan(self,scan):
        if scan.get('normalized_suspect'):
            raise ValueError("Conflicting display and zero normalized values. Read-only parameters. Check the instrument UI.")


    @op("plugin", "Capability profile from real scans: semantic parameter map, presets (REAPER programs + .vstpreset files), adapter limits.",
        needs_reaper=True, high_level=True)
    def plugin_scan_capabilities(self, track_guid: str, fx_guid: str, plugin_name: str = "") -> dict:
        from .plugins.intelligence import capability_profile, find_vstpresets
        scan = self.plugin_get_parameters(track_guid, fx_guid)
        pres = self._b().lua("fx_presets", track=track_guid, fx=fx_guid)
        name = plugin_name or (scan.get("fx_name") or "")
        vst = find_vstpresets(name.split(":")[-1].split("(")[0].strip(), extra_dirs=[d for d in self.cfg.library_roots if Path(d).exists()][:0])
        prof = capability_profile(name, scan, pres, vst)
        prof["vstpreset_examples"] = vst[:20]
        if self.project:
            self.memory.remember(self.project.id, "note", f"capability:{name}", {k: prof[k] for k in prof if k != "semantic_map"})
        (self.cfg.ws / "presets").mkdir(exist_ok=True)
        (self.cfg.ws / "presets" / f"capability_{''.join(c for c in name if c.isalnum())}.json").write_text(json.dumps(prof, indent=1), encoding="utf-8")
        return prof

    @op("plugin", "Set parameters (normalized) and verify by reading them back (STATE_VERIFIED).", mutates_reaper=True)
    def plugin_set_parameters(self, track_guid: str, fx_guid: str, values: list[dict]) -> dict:
        self._guard_scan(self.plugin_get_parameters(track_guid,fx_guid))
        r = self._b().lua("fx_set_params", track=track_guid, fx=fx_guid, values=values)
        vr = VerificationResult("plugin_set_parameters")
        for x in r.get("results", []):
            vr.add_check(f"param {x['index']}", bool(x.get("applied")), x)
        vr.finish(Level.STATE_VERIFIED)
        return {"results": r.get("results"), "verification": vr.as_dict()}

    @op("plugin", "List presets: REAPER-enumerable programs and .vstpreset files found on disk.", needs_reaper=True)
    def plugin_list_presets(self, track_guid: str, fx_guid: str, plugin_name: str, enumerate_programs: bool = False) -> dict:
        from .plugins.intelligence import find_vstpresets
        pres = self._b().lua("fx_presets", track=track_guid, fx=fx_guid, enumerate=enumerate_programs)
        files = find_vstpresets(plugin_name)
        return {"reaper_programs": pres, "vstpreset_files": files[:500], "vstpreset_count": len(files)}

    @op("plugin", "Load a preset by REAPER name/index or by .vstpreset file path; reads back the active preset name.", mutates_reaper=True)
    def plugin_load_preset(self, track_guid: str, fx_guid: str, name_or_path: Optional[str] = None, index: Optional[int] = None) -> dict:
        r = self._b().lua("fx_load_preset", track=track_guid, fx=fx_guid, name=name_or_path, index=index)
        return {"result": r, "verified": bool(r.get("ok"))}

    @op("plugin", "Save the plugin state (REAPER FX chunk, clearly labelled as NOT a VST3 preset) + parameter snapshot into project memory.",
        needs_reaper=True)
    def plugin_save_state(self, track_guid: str, fx_guid: str, label: str) -> dict:
        st = self._b().lua("fx_state", track=track_guid, fx=fx_guid, include_chunk=True)
        params = self.plugin_get_parameters(track_guid, fx_guid)
        snap = {"normalized_suspect": params.get("normalized_suspect",False), "label": label, "fx_ident": st.get("fx_ident"), "fx_type": st.get("fx_type"),
                "params": [{"index": p["index"], "normalized": p["normalized"], "name": p["name"], "display":p.get("display")} for p in params.get("params", [])],
                "preset": params.get("preset"), "chunk_len": st.get("chunk_len"), "kind": "reaper_track_chunk_and_param_snapshot"}
        path = self.cfg.ws / "presets" / f"{label}.rmimstate.json"
        path.write_text(json.dumps({**snap, "track_chunk": st.get("chunk")}), encoding="utf-8")
        if self.project:
            self.memory.remember(self.project.id, "timbre_choice", label, {k: v for k, v in snap.items() if k != "params"} | {"file": str(path)})
        return {"saved": str(path), "params": len(snap["params"]), "note": "restore with plugin_restore_state (parameter snapshot)"}

    @op("plugin", "Restore a saved parameter snapshot and verify every value.", mutates_reaper=True)
    def plugin_restore_state(self, track_guid: str, fx_guid: str, label: str) -> dict:
        path = self.cfg.ws / "presets" / f"{label}.rmimstate.json"
        snap = json.loads(path.read_text(encoding="utf-8"))
        self._guard_scan(snap)
        if self._flat_display(snap["params"]) or (len(snap["params"])>=4096 and not any(p.get("display") for p in snap["params"])):
            raise ValueError("Unsafe legacy state. Recapture first.")
        return self.plugin_set_parameters(track_guid, fx_guid, [{"index": p["index"], "normalized": p["normalized"]} for p in snap["params"]])

    # ================================================================== sound_design.*
    @op("sound_design", "Create a timbre plan (spec with measurable targets) for a role and timbre type.", high_level=True)
    def sound_design_create_plan(self, role: str, kind: str, description: str = "", mode: Literal["PRESET_FIRST", "CUSTOM_SYNTHESIS"] = "PRESET_FIRST",
                                 overrides: Optional[dict] = None) -> dict:
        from .compose.sound_design import TIMBRE_TYPES, TimbreSpec
        spec = TimbreSpec.from_kind(kind, role, description, overrides)
        return {"spec": spec.as_dict(), "mode": mode, "available_kinds": sorted(TIMBRE_TYPES),
                "steps": ["find presets", "load each", "render test MIDI", "analyze", "compare", "choose", "refine"] if mode == "PRESET_FIRST"
                else ["load init", "scan params", "resolve semantics", "apply small groups", "render", "analyze", "keep/revert", "save", "reload check"]}

    @op("sound_design", "Find candidate presets by keywords from the timbre spec among .vstpreset files / REAPER programs.")
    def sound_design_find_presets(self, plugin_name: str, kind: str, limit: int = 10) -> dict:
        from .compose.sound_design import TimbreSpec
        from .plugins.intelligence import find_vstpresets, score_preset_name
        spec = TimbreSpec.from_kind(kind)
        files = find_vstpresets(plugin_name)
        ranked = sorted(files, key=lambda f: -score_preset_name(Path(f).stem, spec.keywords, spec.avoid))
        return {"candidates": [{"name": Path(f).stem, "path": f, "score": score_preset_name(Path(f).stem, spec.keywords, spec.avoid)} for f in ranked[:limit]],
                "searched": len(files)}

    def _render_profile(self, track_guid: str, label: str, plan: dict) -> dict:
        from .audio.timbre import profile_from_render
        out_dir = str(self.cfg.ws / "renders")
        pattern = f"{label}_{int(time.time())}"
        length = plan["length_s"] * plan["tempo_bpm"] / 60
        r = self._b().lua("render_tracks", timeout_s=600, tracks=[track_guid], start_qn=0, end_qn=length, tail_s=1, dir=out_dir, pattern=pattern,
                          srate=self.cfg.render_sample_rate)
        files = [f["path"] for f in r.get("files", []) if f.get("bytes")]
        if not files:
            raise RuntimeError(f"render produced no file: {r}")
        return profile_from_render(files[0], plan, label)

    @op("sound_design", "Render a timbre test on a track (instrument already loaded) and build a TimbreProfile from the real audio.",
        mutates_reaper=True, high_level=True)
    def sound_design_analyze_timbre(self, track_guid: str, role: str, label: str, pitch_range: Optional[list[int]] = None, gap_s: float = 4.0) -> dict:
        from .audio.timbre import test_plan
        ctx = self._b().lua("project_info")
        bpm = ctx["tempo_markers"][0]["bpm"] if ctx.get("tempo_markers") else ctx.get("base_bpm", 120)
        plan = test_plan(tuple(pitch_range) if pitch_range else (36, 84), tempo_bpm=bpm, gap_s=gap_s, long_s=2.5)
        length = plan["length_s"] * bpm / 60
        cid = f"timbre_test_{label}"
        self._b().lua("insert_clip", track=track_guid, start_qn=0, length_qn=length,
                      notes=[[n["pitch"], n["start"], n["duration"], n["velocity"], 0] for n in plan["notes"]], name="RMIM timbre test",
                      rmim_clip_id=cid, replace_rmim_clip=True)
        try:
            prof = self._render_profile(track_guid, label, plan)
        finally:
            self._b().lua("delete_clips", track=track_guid, clip_ids=[cid])
        prof["role"] = role
        prof["constraints"] = __import__("rmim.audio.timbre", fromlist=["constraints"]).constraints(prof, bpm)
        if self.project:
            self.memory.remember(self.project.id, "timbre_profile", role, prof, reason=f"measured from {prof.get('source_render')}")
        return prof

    @op("sound_design", "PRESET_FIRST audition: load each candidate preset, render, profile, score against the spec, pick the best.",
        mutates_reaper=True, high_level=True)
    def sound_design_audition_presets(self, track_guid: str, fx_guid: str, kind: str, candidates: list[dict], role: str = "pad",
                                      max_candidates: int = 4) -> dict:
        from .audio.timbre import test_plan
        from .compose.sound_design import TimbreSpec, preset_first
        spec = TimbreSpec.from_kind(kind, role)
        ctx = self._b().lua("project_info")
        bpm = ctx["tempo_markers"][0]["bpm"] if ctx.get("tempo_markers") else ctx.get("base_bpm", 120)
        plan = test_plan((40, 80), bpm, gap_s=3.0, long_s=2.0)
        length = plan["length_s"] * bpm / 60
        self._b().lua("insert_clip", track=track_guid, start_qn=0, length_qn=length, notes=[[n["pitch"], n["start"], n["duration"], n["velocity"], 0]
                                                                                              for n in plan["notes"]], rmim_clip_id="audition", replace_rmim_clip=True)

        def audition(c):
            r = self._b().lua("fx_load_preset", track=track_guid, fx=fx_guid, name=c.get("path") or c.get("name"), index=c.get("index"))
            if not r.get("ok"):
                raise RuntimeError(f"preset did not load: {r}")
            return self._render_profile(track_guid, f"audition_{len(c.get('name', ''))}", plan)

        res = preset_first(spec, candidates, audition, max_candidates)
        self._b().lua("delete_clips", track=track_guid, clip_ids=["audition"])
        if self.project and res.get("best"):
            self.memory.remember(self.project.id, "timbre_choice", role, {"preset": res["best"]["candidate"], "score": res["best"]["evaluation"]["score"]})
            for r in res["results"][1:]:
                self.memory.remember(self.project.id, "rejected", f"preset:{r['candidate'].get('name')}", r["evaluation"], supersede=False)
        return res

    @op("sound_design", "CUSTOM_SYNTHESIS: iterative parameter refinement in small groups with render/analyze/keep-or-revert.",
        mutates_reaper=True, high_level=True)
    def sound_design_refine_patch(self, track_guid: str, fx_guid: str, kind: str, role: str = "pad", max_iterations: int = 4) -> dict:
        from .audio.timbre import test_plan
        from .compose.sound_design import TimbreSpec, custom_synthesis, propose_moves
        from .plugins.intelligence import resolve_all
        spec = TimbreSpec.from_kind(kind, role)
        scan = self.plugin_get_parameters(track_guid, fx_guid)
        self._guard_scan(scan)
        sem = resolve_all(scan.get("params", []))
        ctx = self._b().lua("project_info")
        bpm = ctx["tempo_markers"][0]["bpm"] if ctx.get("tempo_markers") else ctx.get("base_bpm", 120)
        plan = test_plan((40, 80), bpm, gap_s=3.0, long_s=2.0)
        length = plan["length_s"] * bpm / 60
        self._b().lua("insert_clip", track=track_guid, start_qn=0, length_qn=length, notes=[[n["pitch"], n["start"], n["duration"], n["velocity"], 0]
                                                                                              for n in plan["notes"]], rmim_clip_id="refine", replace_rmim_clip=True)
        render = lambda: self._render_profile(track_guid, "refine", plan)
        first = render()
        moves = propose_moves(spec, sem, first)
        res = custom_synthesis(spec, scan.get("params", []), moves,
                               apply=lambda vals: self._b().lua("fx_set_params", track=track_guid, fx=fx_guid, values=vals),
                               render_profile=render,
                               revert=lambda vals: self._b().lua("fx_set_params", track=track_guid, fx=fx_guid, values=[v for v in vals if v["normalized"] is not None]),
                               max_iterations=max_iterations)
        self._b().lua("delete_clips", track=track_guid, clip_ids=["refine"])
        res["unresolved_semantics"] = [k for k, v in sem.items() if not v]
        return res

    @op("sound_design", "Create a patch (PRESET_FIRST or CUSTOM_SYNTHESIS) — dispatches to audition/refine.", mutates_reaper=True)
    def sound_design_create_patch(self, track_guid: str, fx_guid: str, kind: str, role: str = "pad",
                                  mode: Literal["PRESET_FIRST", "CUSTOM_SYNTHESIS"] = "PRESET_FIRST", candidates: Optional[list[dict]] = None) -> dict:
        if mode == "PRESET_FIRST":
            if not candidates:
                raise ValueError("PRESET_FIRST needs candidates (sound_design_find_presets / plugin_list_presets)")
            return self.sound_design_audition_presets(track_guid, fx_guid, kind, candidates, role)
        return self.sound_design_refine_patch(track_guid, fx_guid, kind, role)

    @op("sound_design", "Save the current patch state (parameter snapshot + REAPER chunk) and verify that it reloads.", mutates_reaper=True)
    def sound_design_save_patch(self, track_guid: str, fx_guid: str, label: str) -> dict:
        saved = self.plugin_save_state(track_guid, fx_guid, label)
        check = self.plugin_restore_state(track_guid, fx_guid, label)
        return {"saved": saved, "reload_verification": check["verification"]}

    # ================================================================== audio.*
    @op("audio", "Render tracks (stems of selected tracks, or master) to WAV 32-bit float; render settings and selection are restored.",
        mutates_reaper=True, high_level=True)
    def audio_render(self, track_guids: Optional[list[str]] = None, start_beat: float = 0.0, end_beat: Optional[float] = None, tail_s: float = 2.0,
                     master: bool = False, label: str = "render", sample_rate: Optional[int] = None) -> dict:
        r = self._b().lua("render_tracks", timeout_s=900, tracks=track_guids or [], start_qn=start_beat, end_qn=end_beat, tail_s=tail_s,
                          dir=str(self.cfg.ws / "renders"), pattern=f"{label}_{int(time.time())}_$track" if not master else f"{label}_{int(time.time())}",
                          srate=sample_rate or self.cfg.render_sample_rate, master=master)
        vr = VerificationResult("audio_render")
        for f in r.get("files", []):
            vr.add_check(f"file {Path(f['path']).name}", f.get("bytes", 0) > 1000, f)
        vr.finish(Level.STATE_VERIFIED)
        r["verification"] = vr.as_dict()
        return r

    @op("audio", "Full measurement of an audio file (loudness, true peak, dynamics, spectrum, MFCC, chroma, HPSS, onsets, stereo, clipping, DC).",
        high_level=True)
    def audio_analyze(self, path: str, pitch: bool = False) -> dict:
        from .audio.analysis import analyze_file
        return analyze_file(self.cfg.check_path(path, must_exist=True), pitch=pitch)

    @op("audio", "Compare two renders (before/after or A/B): loudness, peak, spectrum bands, MFCC timbre distance, correlation.")
    def audio_compare(self, path_a: str, path_b: str) -> dict:
        from .audio.analysis import analyze_file, compare
        a, b = analyze_file(self.cfg.check_path(path_a, True)), analyze_file(self.cfg.check_path(path_b, True))
        return {"delta": compare(a, b), "a": {k: a[k] for k in ("integrated_lufs", "true_peak_dbtp")}, "b": {k: b[k] for k in ("integrated_lufs", "true_peak_dbtp")}}

    @op("audio", "Spectral analysis only (centroid, roll-off, flatness, flux, bands, MFCC, chroma).")
    def audio_analyze_spectrum(self, path: str) -> dict:
        from .audio.analysis import load, spectral_features
        x, sr = load(self.cfg.check_path(path, True))
        return spectral_features(x, sr)

    @op("audio", "Dynamics: LUFS-I/short-term/momentary, LRA, RMS, peak, true peak, crest, dynamic range.")
    def audio_analyze_dynamics(self, path: str) -> dict:
        from .audio.analysis import analyze_file
        a = analyze_file(self.cfg.check_path(path, True), spectral=False)
        return {k: a.get(k) for k in ("integrated_lufs", "short_term_max_lufs", "momentary_max_lufs", "lra_lu", "rms_dbfs", "peak_dbfs",
                                      "true_peak_dbtp", "crest_factor_db", "dynamic_range_db", "clipped_samples")}

    @op("audio", "Stereo: correlation, balance, side/mid, mono compatibility.")
    def audio_analyze_stereo(self, path: str) -> dict:
        from .audio.analysis import load, stereo
        x, _ = load(self.cfg.check_path(path, True))
        return stereo(x)

    @op("audio", "Spectral masking between two renders (per band overlap and dominance).")
    def audio_detect_masking(self, path_a: str, path_b: str) -> dict:
        from .audio.analysis import load, masking
        a, sr = load(self.cfg.check_path(path_a, True))
        b, sr2 = load(self.cfg.check_path(path_b, True))
        if sr != sr2:
            raise ValueError("sample rates differ")
        return masking(a, b, sr)

    # ================================================================== reference.*
    @op("reference", "Import a local reference file (audio/MIDI/RPP) into the workspace (links/streams: only with permitted local copies).")
    def reference_import(self, path: str) -> dict:
        import shutil
        src = self.cfg.check_path(path, must_exist=True)
        dst = self.cfg.ws / "references" / src.name
        if src != dst:
            shutil.copy2(src, dst)
        return {"imported": str(dst), "note": "URLs are not downloaded by RMIM; save a local file you are permitted to use"}

    @op("reference", "Analyse a reference: tempo, key/mode hypotheses, sections, dynamics, spectrum, space, tension (all with confidence).",
        high_level=True)
    def reference_analyze(self, path: str, max_seconds: float = 600) -> dict:
        p = self.cfg.check_path(path, must_exist=True)
        if p.suffix.lower() in (".mid", ".midi"):
            return self.midi_analyze(midi_path=str(p))
        from .audio.reference import analyze_reference
        r = analyze_reference(p, max_seconds)
        if self.project:
            self.memory.remember(self.project.id, "audio_analysis", f"reference:{p.name}", {k: r[k] for k in ("tempo", "structure", "loudness")})
        return r

    @op("reference", "Structure only: section boundaries and form labels with confidence.")
    def reference_analyze_structure(self, path: str) -> dict:
        return self.reference_analyze(path)["structure"]

    @op("reference", "Build a ReferenceStyleProfile from one or more references (principles only, never notes).", high_level=True)
    def reference_extract_style_profile(self, paths: list[str]) -> dict:
        from .audio.reference import analyze_reference, style_profile_from_reference
        return style_profile_from_reference([analyze_reference(self.cfg.check_path(p, True)) for p in paths])

    @op("reference", "Compare a project render with a reference (loudness, spectrum, stereo, dynamics).")
    def reference_compare_project(self, project_render: str, reference_path: str) -> dict:
        return self.audio_compare(reference_path, project_render)

    @op("reference", "Turn a ReferenceStyleProfile into a composition plan (style blend, tempo, modes, section plan).")
    def reference_generate_composition_plan(self, style_profile: dict, bars: int = 64) -> dict:
        blend = style_profile.get("suggested_rmim_style_blend", {"dark_ambient": 1.0})
        tempo = style_profile.get("rhythmic_language", {}).get("tempo_bpm") or 70
        nsec = int(style_profile.get("structural_profile", {}).get("mean_sections") or 4)
        nsec = max(3, min(7, nsec))
        fns = ["intro", "theme_a", "development", "climax", "theme_b", "reprise", "outro"][:nsec - 1] + ["outro"]
        per = max(4, bars // nsec)
        return {"style_blend": blend, "tempo": round(tempo), "modes": style_profile.get("harmonic_language", {}).get("preferred_modes"),
                "sections": [{"name": f.replace("_", " ").title(), "function": f, "bars": per} for f in fns],
                "next": "composition_generate(style_blend=..., sections=..., tempo=...)"}

    # ================================================================== scaler.*
    @op("scaler", "What RMIM can verifiably do with Scaler on this machine.")
    def scaler_scan_capabilities(self) -> dict:
        from .plugins.intelligence import ADAPTERS
        out = {"adapter": ADAPTERS["Scaler 3"], "installed": None}
        if self.bridge is not None:
            try:
                out["installed"] = self.plugin_scan(query="Scaler")["plugins"]
            except Exception as e:  # noqa: BLE001
                out["installed_error"] = str(e)
        return out

    def _scaler_name(self) -> str:
        """Exact VST3 display name of Scaler 3: a bare 'Scaler 3' may load the VST2 build."""
        names = [p["raw"].partition(" || ")[0] for p in self.plugin_scan(query="Scaler 3")["plugins"] if p.get("format") == "VST3"]
        if not names:
            raise ValueError("Scaler 3 VST3 is not installed (VST3 only)")
        return names[0]

    @op("scaler", "Create a Scaler track with MIDI routing: source track -> Scaler (MIDI send) and Scaler MIDI out -> target instrument track.",
        mutates_reaper=True)
    def scaler_configure_routing(self, source_track_guid: str, target_track_guid: str) -> dict:
        name = self._scaler_name()
        code = """
local function T(g) for i=0,reaper.CountTracks(0)-1 do local t=reaper.GetTrack(0,i) if reaper.GetTrackGUID(t)==g then return t,i end end error('NO_TRACK '..g) end
local src,si=T(args.src) local dst=T(args.dst)
reaper.InsertTrackAtIndex(si+1,true) local sc=reaper.GetTrack(0,si+1)
reaper.GetSetMediaTrackInfo_String(sc,'P_NAME','Scaler 3 (RMIM)',true)
local fx=reaper.TrackFX_AddByName(sc,args.name,false,-1000) if fx<0 then reaper.DeleteTrack(sc) error('SCALER_NOT_FOUND') end
local s1=reaper.CreateTrackSend(src,sc) reaper.SetTrackSendInfo_Value(src,0,s1,'I_SRCCHAN',-1) reaper.SetTrackSendInfo_Value(src,0,s1,'I_MIDIFLAGS',0)
local s2=reaper.CreateTrackSend(sc,dst) reaper.SetTrackSendInfo_Value(sc,0,s2,'I_SRCCHAN',-1) reaper.SetTrackSendInfo_Value(sc,0,s2,'I_MIDIFLAGS',0)
return {scaler_track=reaper.GetTrackGUID(sc), fx_guid=reaper.TrackFX_GetFXGUID(sc,fx), sends={s1,s2}}"""
        r = self._b().send("run_script", {"code": code, "args": {"src": source_track_guid, "dst": target_track_guid, "name": name}}).get("data", {}).get("return_value")
        return {"routing": r, "note": "Scaler must have its MIDI output enabled in its own settings ('MIDI Out' / DAW MIDI) — not reachable by API"}

    @op("scaler", "Prepare harmony for Scaler: per-section chord MIDI (and melody) exported as plain MIDI blocks.")
    def scaler_import_harmony(self) -> dict:
        from .midi.smf import export_project
        p = self._p()
        hg = next((t for t in p.tracks if t.role == "harmony_guide"), None)
        out = []
        for b in p.blocks:
            path = self.cfg.ws / "exports" / "scaler" / f"{p.title}_{b.name}_chords.mid"
            if hg:
                export_project(p, path, tracks=[hg], window=(b.start, b.end))
                out.append(str(path))
        return {"files": out, "how": "drag a file into Scaler's detect area, or route the Harmony Guide track into Scaler via scaler_configure_routing"}

    @op("scaler", "Capture MIDI produced by Scaler: read the recorded/rendered MIDI on the target track and store it as an editable IR clip.",
        needs_reaper=True)
    def scaler_capture_midi(self, target_track_guid: str, block: Optional[str] = None) -> dict:
        back = self._b().lua("read_track_notes", track=target_track_guid)
        notes = back.get("notes", [])
        if self.project and notes:
            t0 = min(n[1] for n in notes)
            tr = next((t for t in self.project.tracks if t.reaper_guid == target_track_guid), None)
            if tr:
                tr.clips.append(Clip(name="Scaler capture", start=t0, length=max(n[1] + n[2] for n in notes) - t0, source="recorded",
                                     notes=[NoteEv(pitch=n[0], start=n[1] - t0, duration=n[2], velocity=n[3], channel=n[4]) for n in notes],
                                     block_id=self.project.block(block).id if block else None, locked=True))
                self._save()
        return {"captured_notes": len(notes), "note": "record Scaler's MIDI output on the target track first (REAPER: record input = Scaler track MIDI)"}

    @op("scaler", "Save Scaler's state (REAPER FX chunk + params) to project memory.", needs_reaper=True)
    def scaler_save_state(self, track_guid: str, fx_guid: str, label: str = "scaler_state") -> dict:
        return self.plugin_save_state(track_guid, fx_guid, label)

    # ================================================================== automation.*
    @op("automation", "Create an automation lane in the IR (volume, pan, plugin param) with musical curve shapes (linear, s-curve, exponential, LFO, tempo-synced, slow evolution).",
        high_level=True)
    def automation_create(self, track: str, target: Literal["volume", "pan", "plugin_param", "send", "width"], start_beat: float, end_beat: float,
                          shape: Literal["linear", "s_curve", "exponential", "step", "lfo", "slow_evolution"] = "linear", start_value: float = .3,
                          end_value: float = .8, cycles: float = 4.0, param_name: Optional[str] = None, param_index: Optional[int] = None,
                          resolution_beats: float = 1.0, seed: int = 0) -> dict:
        import math, random
        p = self._p()
        t = p.track(track)
        pts = []
        n = max(2, int((end_beat - start_beat) / resolution_beats) + 1)
        rng = random.Random(seed)
        for i in range(n):
            x = i / (n - 1)
            if shape == "linear":
                v = start_value + (end_value - start_value) * x
            elif shape == "s_curve":
                v = start_value + (end_value - start_value) * (3 * x * x - 2 * x ** 3)
            elif shape == "exponential":
                v = start_value + (end_value - start_value) * (x ** 2.5)
            elif shape == "step":
                v = start_value + (end_value - start_value) * (math.floor(x * 4) / 4)
            elif shape == "lfo":
                v = (start_value + end_value) / 2 + (end_value - start_value) / 2 * math.sin(2 * math.pi * cycles * x)
            else:
                v = start_value + (end_value - start_value) * x + .05 * math.sin(2 * math.pi * x * 1.7 + rng.random()) * (1 - abs(2 * x - 1))
            pts.append(AutoPoint(beat=round(start_beat + x * (end_beat - start_beat), 4), value=round(max(0, min(1, v)), 4),
                                 shape="square" if shape == "step" else "linear"))
        lane = AutomationLane(target=target, param_name=param_name, param_index=param_index, points=pts, purpose=f"{shape} {start_beat}-{end_beat}",
                              units="fader_normalized" if target == "volume" else "normalized")
        t.automation.append(lane)
        p.record("automation_create", lane.purpose, [lane.id])
        self._save()
        return {"lane": lane.id, "points": len(pts)}

    @op("automation", "Bind a semantic lane (e.g. filter_cutoff) to a real plugin parameter found by scan (never invented).", needs_reaper=True)
    def automation_bind(self, track: str, lane_id: str, fx_guid: str) -> dict:
        from .plugins.intelligence import resolve
        p = self._p()
        t = p.track(track)
        lane = next(l for l in t.automation if l.id == lane_id)
        scan = self.plugin_get_parameters(t.reaper_guid, fx_guid)
        self._guard_scan(scan)
        cands = resolve(scan.get("params", []), lane.param_name or "")
        if not cands:
            return {"bound": False, "reason": f"plugin exposes no parameter matching '{lane.param_name}'", "candidates": []}
        lane.param_index = cands[0]["index"]
        lane.plugin_id = fx_guid
        self._save()
        return {"bound": True, "param": cands[0], "alternatives": cands[1:]}

    @op("automation", "Write a lane to REAPER (volume/pan/bound plugin param) and verify the real envelope points.", mutates_reaper=True)
    def automation_apply(self, track: str, lane_id: str) -> dict:
        from .reaper.sync import fader_to_gain
        p = self._p()
        t = p.track(track)
        lane = next(l for l in t.automation if l.id == lane_id)
        if lane.target == "plugin_param" and lane.param_index is None:
            raise ValueError("lane not bound to a real parameter: run automation_bind")
        pts = [[x.beat, fader_to_gain(x.value) if lane.target == "volume" else x.value, x.shape, x.tension] for x in lane.points]
        args = {"track": t.reaper_guid, "target": "fx" if lane.target == "plugin_param" else lane.target, "points": pts, "clear": True,
                "clear_from_qn": lane.points[0].beat, "clear_to_qn": lane.points[-1].beat, "value_is_gain": lane.target == "volume"}
        if lane.target == "plugin_param":
            args |= {"fx": lane.plugin_id, "param": lane.param_index}
        r = self._b().lua("write_envelope", **args)
        planned = [(x[0], x[1]) for x in pts] if lane.target != "volume" else []
        ok, ev = verify_envelope(planned, r.get("points", [])) if planned else (len(r.get("points", [])) >= len(pts), {"points": len(r.get("points", []))})
        vr = VerificationResult("automation_apply")
        vr.add_check("envelope_points", ok, ev)
        vr.finish(Level.STATE_VERIFIED)
        return {"envelope": r.get("envelope"), "verification": vr.as_dict()}

    @op("automation", "Read real envelopes of a REAPER track.", needs_reaper=True)
    def automation_analyze(self, track_guid: str) -> dict:
        return self._b().lua("read_envelopes", track=track_guid)

    @op("automation", "Transition automation between two blocks (filter/reverb/volume).")
    def automation_generate_transition(self, from_block: str, to_block: str, kind: Literal["filter_sweep", "reverb_tail", "timbral_morph"] = "filter_sweep") -> dict:
        return self.transition_generate(from_block, to_block, kind)

    @op("automation", "Slow evolving modulation across a block for a track (macro/filter/width).")
    def automation_generate_evolution(self, track: str, block: str, target: Literal["plugin_param", "volume", "pan"] = "plugin_param",
                                      param_name: str = "filter_cutoff", depth: float = .3, seed: int = 0) -> dict:
        b = self._p().block(block)
        return self.automation_create(track, target, b.start, b.end, "slow_evolution", .5 - depth / 2, .5 + depth / 2, param_name=param_name,
                                      resolution_beats=max(1.0, (b.end - b.start) / 32), seed=seed)

    @op("automation", "Verify IR lanes against REAPER envelopes for a track.", needs_reaper=True)
    def automation_verify(self, track: str) -> dict:
        t = self._p().track(track)
        real = self._b().lua("read_envelopes", track=t.reaper_guid)
        return {"ir_lanes": [{"id": l.id, "target": l.target, "points": len(l.points)} for l in t.automation],
                "reaper_envelopes": [{"name": e["name"], "points": len(e["points"])} for e in real.get("envelopes", [])]}

    # ================================================================== mixing / mastering
    @op("mixing", "Analyse rendered stems: loudness per role, spectrum, stereo, pairwise masking.", high_level=True)
    def mixing_analyze(self, stems: dict[str, dict]) -> dict:
        from .audio.mixing import analyze_stems
        for d in stems.values():
            self.cfg.check_path(d["path"], must_exist=True)
        return analyze_stems(stems)

    @op("mixing", "Mix plan: gain staging by role, EQ cuts where masking is measured, phase checks (style-aware, no generic presets).")
    def mixing_create_plan(self, analysis: dict, style: str = "dark_ambient", lead: Optional[str] = None) -> dict:
        from .audio.mixing import mix_plan
        return mix_plan(analysis, style, lead)

    @op("mixing", "Apply gain moves of a mix plan to REAPER tracks (track volume) and verify by reading back.", mutates_reaper=True)
    def mixing_apply(self, moves: list[dict], track_map: dict[str, str]) -> dict:
        out = []
        for m in moves:
            if m.get("action") != "gain" or m["stem"] not in track_map:
                out.append({"move": m, "applied": False, "reason": "only gain moves are auto-applied; EQ moves need an EQ plugin decision"})
                continue
            g = track_map[m["stem"]]
            code = ("for i=0,reaper.CountTracks(0)-1 do local t=reaper.GetTrack(0,i) if reaper.GetTrackGUID(t)==args.g then "
                    "local v=reaper.GetMediaTrackInfo_Value(t,'D_VOL') reaper.SetMediaTrackInfo_Value(t,'D_VOL',v*10^(args.db/20)) "
                    "return {before=v, after=reaper.GetMediaTrackInfo_Value(t,'D_VOL')} end end error('NO_TRACK')")
            r = self._b().send("run_script", {"code": code, "args": {"g": g, "db": m["db"]}}).get("data", {}).get("return_value")
            out.append({"move": m, "applied": True, "readback": r})
        return {"results": out}

    @op("mixing", "Compare two mix renders (before/after).")
    def mixing_compare(self, before: str, after: str) -> dict:
        return self.audio_compare(before, after)

    @op("mastering", "Master analysis: loudness, LRA, true peak, tonal balance, stereo, clipping.", high_level=True)
    def mastering_analyze(self, path: str) -> dict:
        a = self.audio_analyze(path)
        return {k: a.get(k) for k in ("integrated_lufs", "lra_lu", "true_peak_dbtp", "crest_factor_db", "clipped_samples", "stereo", "dc_offset")} | \
               {"tonal_balance_db": a.get("spectral", {}).get("band_energy_db")}

    @op("mastering", "Disabled by DMPS. Mastering belongs in Cubase.")
    def mastering_create_preview(self, path: str, style: str = "dark_ambient", target_lufs: Optional[float] = None, ceiling_dbtp: Optional[float] = None) -> dict:
        return {"blocked": True, "reason": "DMPS: mastering in Cubase only"}

    # ================================================================== cubase.*
    @op("cubase", "What the Cubase export can and cannot transfer (formats, verified status).", high_level=True)
    def cubase_scan_capabilities(self) -> dict:
        return {"formats": {"SMF type 1": "VERIFIED (round-trip read in RMIM; import into Cubase is standard)",
                            "DAWproject 1.0": "XSD-valid output; Cubase 14.0.20+ imports DAWproject — Cubase-side import NOT yet verified on this machine",
                            "WAV 32-bit float stems": "VERIFIED render from REAPER",
                            ".cpr": "NOT read or generated (no documented format)",
                            "Refining a Cubase project": "cubase_open_project (.mid or .dawproject from Cubase) -> edit -> cubase_export_changes; cubase_update_project merges later Cubase edits. Audio, automation and plugin settings stay in Cubase", "Cubase Track Archive (XML)": "not used (deprecated)",
                            "Expression Maps": "table + instructions (no verified .expressionmap writer)",
                            "VST3 presets": "copied when a real .vstpreset exists; REAPER chunks are labelled as such",
                            "Chord Track / Arranger Track": "manual (Harmony_Guide.mid -> Create Chord Symbols; Sections.json)"},
                "modes": __import__("rmim.export.cubase", fromlist=["MODES"]).MODES}

    @op("cubase", "Plan an export (what goes into the package for a mode).")
    def cubase_plan_export(self, mode: str = "EDITABLE_PRODUCTION", tracks: Optional[list[str]] = None, regions: Optional[list[str]] = None) -> dict:
        from .export.cubase import plan_export
        return plan_export(self._p(), mode, self.cfg.ws / "exports", tracks, regions)

    @op("cubase", "Export the project for Cubase 16 Pro (default EDITABLE_PRODUCTION) and verify the package (EXPORT_VERIFIED).", high_level=True)
    def cubase_export_project(self, mode: str = "EDITABLE_PRODUCTION", tracks: Optional[list[str]] = None, regions: Optional[list[str]] = None,
                              stems: Optional[dict[str, dict]] = None, reference_mix: Optional[str] = None, previous_manifest: Optional[str] = None) -> dict:
        from .export.cubase import export
        p = self._p()
        timbres = {f["key"]: f["value"] for f in self.memory.recall(p.id, "timbre_profile")}
        live = self.memory.recall(p.id,"production","live")
        r = export(p, self.cfg.ws / "exports", mode, live_capture=live[-1]["value"] if live else None, tracks=tracks, regions=regions, stems=stems, timbre_profiles=timbres, reference_mix=reference_mix,
                   previous_manifest=previous_manifest)
        self.memory.remember(p.id, "export", f"cubase:{mode}:{p.version}", {"root": r["root"], "level": r["verification"]["level"]}, supersede=False)
        return {"root": r["root"], "files": r["files"], "CUBASE_LOCK": True, "native_restore_verified": False, "verification": {k: r["verification"][k] for k in ("level", "passed", "total")},
                "report": r["report"]}

    @op("cubase", "Export only MIDI (COMPOSITION_ONLY).")
    def cubase_export_midi(self) -> dict:
        return self.cubase_export_project("COMPOSITION_ONLY")

    @op("cubase", "Export harmony (guide MIDI, chord/scale/modulation maps, Scaler blocks).")
    def cubase_export_harmony(self) -> dict:
        return self.cubase_export_project("COMPOSITION_ONLY")

    @op("cubase", "Export arrangement maps (sections, markers, transitions, track structure).")
    def cubase_export_arrangement(self) -> dict:
        return self.cubase_export_project("COMPOSITION_ONLY")

    @op("cubase", "Tempo map as SMF conductor + JSON (ramps approximated with measured error).")
    def cubase_export_tempo_map(self) -> dict:
        from .midi.smf import export_project
        p = self._p()
        path = self.cfg.ws / "exports" / f"{p.title}_tempo.mid"
        r = export_project(p, path, tracks=[])
        return {"midi": str(path), "tempo_map": p.tempo_map.model_dump(), "ramp_error_ms": r["tempo_ramp_max_error_ms"]}

    @op("cubase", "Export plugin descriptors/presets and timbre profiles (SOUND_DESIGN).")
    def cubase_export_presets(self) -> dict:
        return self.cubase_export_project("SOUND_DESIGN")

    @op("cubase", "Export automation (JSON/CSV, CC only for confirmed mappings).")
    def cubase_export_automation(self) -> dict:
        return self.cubase_export_project("MIXING_STEMS")

    @op("cubase", "Export articulation tables for Expression Maps.")
    def cubase_export_articulations(self, maps: dict[str, dict]) -> dict:
        from .export.cubase import export
        r = export(self._p(), self.cfg.ws / "exports", "SOUND_DESIGN", articulation_maps=maps)
        return {"root": r["root"], "verification": r["verification"]["level"]}

    @op("cubase", "Render and export stems (dry/wet/group/FX) — pass rendered files, or let RMIM render per track first.", mutates_reaper=True)
    def cubase_export_stems(self, render: bool = True, kinds: Optional[list[str]] = None) -> dict:
        p = self._p()
        stems = {}
        if render:
            for t in p.tracks:
                if not t.reaper_guid or not t.clips:
                    continue
                r = self.audio_render([t.reaper_guid], 0.0, p.length_beats(), 4.0, label=t.name.replace(" ", "_"))
                f = [x["path"] for x in r.get("files", []) if x.get("bytes")]
                if f:
                    stems[t.name] = {"wet": f[0]}
        return self.cubase_export_project("MIXING_STEMS", stems=stems)

    @op("cubase", "SELECTED_TRACKS export.")
    def cubase_export_selected_tracks(self, tracks: list[str]) -> dict:
        return self.cubase_export_project("SELECTED_TRACKS", tracks=tracks)

    @op("cubase", "SELECTED_REGIONS export (blocks by name).")
    def cubase_export_selected_regions(self, regions: list[str]) -> dict:
        return self.cubase_export_project("SELECTED_REGIONS", regions=regions)

    @op("cubase", "INCREMENTAL export against a previous manifest: only changed objects, new versions, diff report; never overwrites Cubase edits.")
    def cubase_export_incremental(self, previous_manifest: str) -> dict:
        return self.cubase_export_project("INCREMENTAL_EXPORT", previous_manifest=previous_manifest)

    @op("cubase", "Run the Import Assistant checks (integrity, plugins, libraries) on an export folder.")
    def cubase_check_dependencies(self, export_root: str) -> dict:
        from .export import import_assistant
        rc = import_assistant.main([export_root])
        rep = Path(export_root) / "14_Reports" / "Import_Assistant_Report.md"
        return {"exit_code": rc, "report": rep.read_text(encoding="utf-8") if rep.exists() else None}

    @op("cubase", "Prepare import (= dependency check + checklist).")
    def cubase_prepare_import(self, export_root: str) -> dict:
        return self.cubase_check_dependencies(export_root)

    @op("cubase", "Restore in Cubase: returns the ordered checklist; fully automatic restoration is not available (no verified Cubase API path).")
    def cubase_restore_project(self, export_root: str) -> dict:
        r = self.cubase_check_dependencies(export_root)
        r["automation_status"] = "MANUAL_REQUIRED: follow the checklist (NeoCP MIDI Remote bridge could automate parts in a future adapter)"
        return r

    @op("cubase", "Re-verify an export package (checksums, MIDI round-trip, tempo/meter/markers, DAWproject XSD, stems).")
    def cubase_verify_export(self, export_root: str) -> dict:
        from .export.cubase import verify_package
        return verify_package(Path(export_root), self._p())

    @op("cubase", "Compare a MIDI file exported back from Cubase with the RMIM project (note-exact per track name).")
    def cubase_compare_projects(self, cubase_midi_path: str) -> dict:
        from .midi.channels import planned_notes
        from .midi.smf import compare_notes, read_smf
        from .reaper.sync import _dedupe_overlaps
        d = read_smf(self.cfg.check_path(cubase_midi_path, True))
        by = {t["name"]: t for t in d["tracks"]}
        out = {}
        for t in self._p().tracks:
            if t.name not in by:
                out[t.name] = "missing in Cubase file"
                continue
            out[t.name] = compare_notes(_dedupe_overlaps(planned_notes(t)), by[t.name]["notes"], tol_beats=4 / 960)
        ok = all(isinstance(v, dict) and v["exact"] for v in out.values())
        return {"tracks": out, "level": Level.CUBASE_IMPORT_VERIFIED.value if ok else Level.PARTIALLY_VERIFIED.value}

    # ---- refining a project that lives in Cubase (see cubase_refine.py)
    def _backup_ir(self, why: str) -> str:
        p = self._p()
        f = self.cfg.ws / "backups" / f"{p.id}_v{p.version}_{why}_{time.strftime('%Y%m%d-%H%M%S')}.json"
        f.write_text(p.to_json(), encoding="utf-8")
        return str(f)

    @op("cubase", "Open a Cubase project for refinement: reads a MIDI file or DAWproject exported from Cubase (.cpr cannot be read), makes an RMIM "
        "project of it (tracks, tempo, sections from markers, detected scales and chords) and remembers the original. Sections can be given: "
        "[{name, bar, bars}]. Then edit with midi_read_track / midi_write_track or any generator, and return the result with cubase_export_changes.",
        high_level=True)
    def cubase_open_project(self, path: str, title: Optional[str] = None, style: str = "dark_ambient", sections: Optional[list[dict]] = None) -> dict:
        from . import cubase_refine as cr
        f = self.cfg.check_path(path, must_exist=True)
        src = cr.read_source(f)
        p, found = cr.build_project(src, title or f.stem, style, sections)
        self.project = p
        st = cr.State(self.cfg.ws, p)
        st.source, st.tempo = cr.source_info(f, src), p.tempo_map.model_copy(deep=True)
        st.tracks = {t.id: t.model_copy(deep=True) for t in p.tracks}
        st.save()
        p.record("cubase_open_project", f"{f.name}: {len(p.tracks)} tracks", [t.id for t in p.tracks])
        self.memory.remember(p.id, "concept", "concept", p.concept)
        self.memory.remember(p.id, "note", "cubase_source", st.source)
        self._save()
        return {"project_id": p.id, "summary": self._summary(p), **found, "not_imported": src["not_imported"], "warnings": src["warnings"],
                "older_revisions_ignored": src["superseded"], "note": "scales, chords and track roles are estimates: check them with the user"}

    @op("cubase", "Take over edits made in Cubase: reads a new export (.mid or .dawproject) of the current project and merges it track by track. "
        "A track changed on both sides is a conflict: on_conflict=report keeps RMIM's version and lists it, cubase takes Cubase's, rmim keeps RMIM's.",
        high_level=True)
    def cubase_update_project(self, path: str, on_conflict: Literal["report", "cubase", "rmim"] = "report") -> dict:
        from . import cubase_refine as cr
        f = self.cfg.check_path(path, must_exist=True)
        p, src = self._p(), cr.read_source(f)
        backup = self._backup_ir("before_cubase_update")
        st = cr.State(self.cfg.ws, p)
        out = cr.merge(p, src, st, on_conflict)
        st.source = cr.source_info(f, src)
        st.save()
        p.record("cubase_update_project", f.name, [x["track"] for x in out["updated_from_cubase"]])
        self._save()
        return {**out, "not_imported": src["not_imported"], "warnings": src["warnings"], "older_revisions_ignored": src["superseded"], "backup": backup}

    @op("cubase", "What differs from the last file received from Cubase: changed and new tracks with bar numbers.")
    def cubase_list_changes(self) -> dict:
        from . import cubase_refine as cr
        st = cr.State(self.cfg.ws, self._p())
        if not st.known:
            raise ValueError("this project has no Cubase original: use cubase_open_project or cubase_update_project first")
        return cr.changes(self._p(), st)

    @op("cubase", "Hand the refined project back to Cubase: a MIDI file with only the changed and new tracks (named 'Lead (RMIM 1)', no tempo or markers), "
        "to be imported into the open project next to the originals, plus step-by-step instructions. Nothing in Cubase is overwritten.", high_level=True)
    def cubase_export_changes(self, tracks: Optional[list[str]] = None) -> dict:
        from . import cubase_refine as cr
        p = self._p()
        st = cr.State(self.cfg.ws, p)
        if not st.known:
            raise ValueError("this project has no Cubase original: use cubase_open_project or cubase_update_project, or cubase_export_project for a full export")
        r = cr.write_changes(p, st, self.cfg.ws / "exports", tracks)
        st.save()
        self.memory.remember(p.id, "export", f"cubase:changes:{r['revision']}", {"root": r["root"], "verified": r["file_verified"]}, supersede=False)
        r["level"] = (Level.EXPORT_VERIFIED if r["file_verified"] else Level.PARTIALLY_VERIFIED).value
        r["note"] = "the import into Cubase is a manual step and is not verified"
        return r

    @op("cubase", "Put a track back to the version last received from Cubase.")
    def cubase_revert_track(self, track: str) -> dict:
        from . import cubase_refine as cr
        p = self._p()
        t, st = p.track(track), cr.State(self.cfg.ws, p)
        if t.id not in st.tracks:
            raise ValueError(f"'{t.name}' has no Cubase original")
        backup = self._backup_ir("before_revert")
        o = st.tracks[t.id].model_copy(deep=True)
        t.clips, t.midi_channel = o.clips, o.midi_channel
        p.record("cubase_revert_track", t.name, [t.id])
        self._save()
        return {"track": t.name, "notes": sum(len(c.notes) for c in t.clips), "backup": backup}

    # ---- the same, but on the project that is open in Cubase right now (cubase_live.py)
    def _live(self, job: dict, timeout: float) -> dict:
        from . import cubase_live as cl
        r = cl.run_worker(self.cfg.cubase_bridge_python, job, timeout)
        if not r.get("ok") and "track" not in r:
            raise RuntimeError(r.get("problem", "unknown error"))
        return r

    def _live_job(self, action: str, cpr: str) -> dict:
        f = Path(cpr)
        d = self.cfg.ws / "cubase" / "live"
        d.mkdir(parents=True, exist_ok=True)
        return {"action": action, "folder": str(f.parent), "stem": f.stem, "out": str(d / f"{f.stem}_{time.strftime('%Y%m%d-%H%M%S')}.mid")}

    @op("cubase", "Is Cubase reachable, and what is in the project open right now: tracks with mute/solo/record state, tempo, position. Reads only.")
    def cubase_live_status(self) -> dict:
        return self._live({"action": "status"}, 40)

    @op("cubase", "Work on the project that is OPEN in Cubase, no manual export: reads its notes, controllers, tempo and markers. project_path is the .cpr "
        "file (tells the folder; the file itself is not touched). The first call makes an RMIM project, later calls take over what was edited in Cubase. "
        "Then edit with midi_read_track / midi_write_track or generators and write back with cubase_live_apply. Muted tracks are not readable.", high_level=True)
    def cubase_live_open(self, project_path: str, style: str = "dark_ambient", sections: Optional[list[dict]] = None,
                         on_conflict: Literal["report", "cubase", "rmim"] = "report") -> dict:
        from . import cubase_refine as cr
        f = self.cfg.check_path(project_path, must_exist=True)
        if f.suffix.lower() != ".cpr":
            raise ValueError("project_path must be the .cpr file of the project that is open in Cubase")
        job = self._live_job("read", str(f))
        r = self._live(job, 60)
        known = self.project is not None and cr.State(self.cfg.ws, self.project).cpr == str(f)
        out = self.cubase_update_project(job["out"], on_conflict) if known else self.cubase_open_project(job["out"], f.stem, style, sections)
        st = cr.State(self.cfg.ws, self._p())
        st.cpr = str(f)
        st.save()
        muted = [t["name"] for t in r["tracks"] if t["mute"]]
        return {**out, "read_from": "the project open in Cubase", "muted_tracks_not_read": muted, "tracks_in_cubase": [t["name"] for t in r["tracks"]]}

    @op("cubase", "Write the changed tracks into the project OPEN in Cubase. Without confirm=true only the plan: tracks, bars, seconds. Show it to the user and "
        "get a yes first. Cubase records the new bars in real time (hands off meanwhile), the previous part stays as a track version, every note is read back "
        "and compared, a mismatch is undone. New tracks must be added in Cubase by the user first (same name). The .cpr is not saved.", high_level=True)
    def cubase_live_apply(self, tracks: Optional[list[str]] = None, confirm: bool = False, max_seconds: int = 240) -> dict:
        from . import cubase_live as cl, cubase_refine as cr
        p = self._p()
        st = cr.State(self.cfg.ws, p)
        if not st.cpr:
            raise ValueError("this project was not read from an open Cubase project: use cubase_live_open first")
        if tracks:
            p_names = {t.name for t in p.tracks} | {t.id for t in p.tracks}
            if [n for n in tracks if n not in p_names]:
                raise ValueError(f"no such track(s): {[n for n in tracks if n not in p_names]}")
        diff = cr.changes(p, st)
        ids = [x["id"] for k in ("changed", "new") for x in diff[k] if not tracks or x["track"] in tracks or x["id"] in tracks]
        plans = [(p.track(i), cl.plan_track(p, st, p.track(i))) for i in ids]
        plans = [(t, x) for t, x in plans if x["ranges"]]
        view = [{"track": t.name, "bars": [r["bars"] for r in x["ranges"]], "seconds": x["seconds"], "new_in_cubase": t.id not in st.tracks} for t, x in plans]
        out: dict = {"plan": view, "seconds": sum(x["seconds"] for x in view), "tempo_changed_not_written": diff["tempo_changed"]}
        if not plans or not confirm:
            out["next"] = "nothing to write" if not plans else ("show the plan to the user; after a yes call again with confirm=true. New tracks must exist in "
                                                                "Cubase under the same name. Precount off, hands off Cubase while it records")
            return out
        self._backup_ir("before_live_apply")
        done, left, spent = [], [], 0
        for t, x in plans:
            if done and (spent + x["seconds"] > max_seconds or not done[-1]["ok"]):
                left.append(t.name)
                continue
            spent += x["seconds"]
            job = {**self._live_job("apply", st.cpr), **x}
            r = self._live(job, x["seconds"] * 2 + 120)
            r["bars"] = [q["bars"] for q in x["ranges"]]
            if r["ok"]:
                cl.adopt(p, st, t, cr.read_source(Path(job["out"])))
                st.save()
                p.record("cubase_live_apply", f"{t.name}: bars {r['bars']}", [t.id])
                self._save()
            done.append(r)
        ok = all(r["ok"] and r["check"].get("controllers_ok") and not r.get("mixer_changed") for r in done)
        return {**out, "written": done, "not_written_yet": left, "level": (Level.CUBASE_IMPORT_VERIFIED if ok else Level.PARTIALLY_VERIFIED).value,
                "note": "the previous part is the previous track version in Cubase (Track Versions in the Inspector); Ctrl+Z works too. The project is not saved"}

    def _range(self, block: Optional[str], start: Optional[float], end: Optional[float]) -> tuple[float, float]:
        if block:
            b = self._p().block(block)
            return b.start, b.end
        return start or 0.0, float("inf") if end is None else end

    @op("midi", "Read the notes of a project track (times in project beats, 0 = bar 1), for a section or a beat range.", high_level=True)
    def midi_read_track(self, track: str, block: Optional[str] = None, start: Optional[float] = None, end: Optional[float] = None) -> dict:
        t, (a, z) = self._p().track(track), self._range(block, start, end)
        ns = sorted(({**n.model_dump(), "start": round(c.start + n.start, 6)} for c in t.clips for n in c.notes if a - 1e-6 <= c.start + n.start < z - 1e-6),
                    key=lambda n: (n["start"], n["pitch"]))
        return {"track": t.name, "track_id": t.id, "role": t.role, "count": len(ns), "notes": ns,
                "controllers": sorted({x.controller for c in t.clips for x in c.cc})}

    @op("midi", "Write notes into a project track. mode=replace swaps the notes that start in the range (section, or start/end beats, or the whole track), "
        "merge adds to them; controllers stay. relative=true: note times count from the start of the range (output of the generators). "
        "create=true makes a new track with the given role. A backup of the project is written first.", high_level=True)
    def midi_write_track(self, track: str, notes: NoteList, block: Optional[str] = None, start: Optional[float] = None, end: Optional[float] = None,
                         mode: Literal["replace", "merge"] = "replace", relative: bool = False, create: bool = False, role: str = "other") -> dict:
        p = self._p()
        a, z = self._range(block, start, end)
        new = [NoteEv(**{k: n[k] for k in ("pitch", "start", "duration", "velocity", "channel") if k in n}) for n in notes]
        for n in new:
            n.start = round(n.start + (a if relative else 0), 6)
        outside = [n.start for n in new if not a - 1e-6 <= n.start < z - 1e-6]
        if outside:
            raise ValueError(f"{len(outside)} note(s) start outside the range {a:g}..{z:g} beats (first: {outside[0]:g}); times are project beats unless relative=true")
        t = next((x for x in p.tracks if track in (x.id, x.name)), None)
        if t is None and not create:
            raise KeyError(f"no track '{track}' (create=true makes a new one). Tracks: {[x.name for x in p.tracks]}")
        backup = self._backup_ir("before_write")
        if t is None:
            t = Track(name=track, role=role, order=max([x.order for x in p.tracks] + [-1]) + 1)
            p.tracks.append(t)
        removed, touched = 0, set()
        if mode == "replace":
            for c in t.clips:
                keep = [n for n in c.notes if not a - 1e-6 <= c.start + n.start < z - 1e-6]
                if len(keep) != len(c.notes):
                    removed += len(c.notes) - len(keep)
                    c.notes = keep
                    touched.add(c.id)
        rest = []
        for n in new:
            c = next((c for c in t.clips if c.start - 1e-6 <= n.start < c.start + c.length - 1e-6), None)
            if c is None:
                rest.append(n)
                continue
            c.notes.append(n.model_copy(update={"start": round(max(0.0, n.start - c.start), 6)}))
            touched.add(c.id)
        if rest:  # no clip there yet
            tm = p.tempo_map
            s = tm.bar_to_beat(tm.beat_to_bar(min(n.start for n in rest))[0])
            e = max(n.start + n.duration for n in rest)
            bar, over = tm.beat_to_bar(e)
            e = tm.bar_to_beat(bar + (1 if over > 1e-6 else 0))
            b = next((b for b in p.blocks if b.start - 1e-6 <= s and e <= b.end + 1e-6), None)
            c = Clip(name=t.name, start=s, length=e - s, source="user", block_id=b.id if b else None,
                     notes=[n.model_copy(update={"start": round(n.start - s, 6)}) for n in rest])
            t.clips.append(c)
            touched.add(c.id)
        for c in t.clips:
            if c.id in touched:
                c.notes.sort(key=lambda n: (n.start, n.pitch))
                c.locked = True  # asked for by the user: generators keep it
        p.record("midi_write_track", f"{t.name}: -{removed} +{len(new)}", [t.id])
        self._save()
        return {"track": t.name, "track_id": t.id, "removed": removed, "written": len(new), "backup": backup}

    @op("cubase", "Regenerate the human-readable import report for an export folder.")
    def cubase_generate_import_report(self, export_root: str) -> dict:
        p = Path(export_root) / "14_Reports" / "Import_Report.md"
        return {"report": p.read_text(encoding="utf-8") if p.exists() else None}

    # ================================================================== verify.*
    @op("verification", "Generic verify_change on a plugin parameter: read before -> set -> read after -> compare.", mutates_reaper=True)
    def verify_change(self, track_guid: str, fx_guid: str, values: list[dict]) -> dict:
        def read():
            r = self.plugin_get_parameters(track_guid,fx_guid)
            self._guard_scan(r)
            return {p["index"]: p["normalized"] for p in r["params"]}
        before = read()
        res = self._b().lua("fx_set_params", track=track_guid, fx=fx_guid, values=values)
        after = read()
        ok, ev = verify_param_change(before, {v["index"]: v["normalized"] for v in values}, after)
        vr = VerificationResult("verify_change")
        vr.add_check("command", True, {"results": len(res.get("results", []))}, Level.COMMAND_VERIFIED)
        vr.add_check("state", ok, ev, Level.STATE_VERIFIED)
        vr.finish(Level.STATE_VERIFIED)
        return vr.as_dict()

    @op("verification", "Verify every IR MIDI track against REAPER's real notes (MIDI_VERIFIED).", needs_reaper=True, high_level=True)
    def verify_midi(self) -> dict:
        from .reaper.sync import verify_project_midi
        return verify_project_midi(self._b(), self._p()).as_dict()

    @op("verification", "Find tracks that cannot be heard in REAPER and say why (no notes, muted, no/bypassed/offline instrument, volume, routing, "
        "MIDI channel). render=true also renders each remaining track and measures its level.", needs_reaper=True, high_level=True)
    def verify_tracks_audible(self, render: bool = False, seconds: float = 8.0) -> dict:
        from .reaper.sync import check_audible
        p = self._p()
        out = check_audible(self._b(), p)
        if not render:
            return out
        bad = {s["track_id"] for s in out["silent"]}
        out["rendered"] = {}
        for t in p.tracks:
            first = min((c.start + n.start for c in t.clips for n in c.notes), default=None)
            if t.kind != "midi" or t.role == "harmony_guide" or t.id in bad or first is None:
                continue
            end = p.tempo_map.seconds_to_beats(p.tempo_map.beats_to_seconds(first) + seconds)
            r = self.audio_render([f"rmim:{t.id}"], first, end, 1.0, label=f"audible_{t.id}")
            f = [x["path"] for x in r.get("files", []) if x.get("bytes")]
            a = self.audio_analyze(f[0]) if f else {"silent": True, "peak_dbfs": None}
            out["rendered"][t.name] = {"peak_dbfs": a["peak_dbfs"], "silent": bool(a["silent"])}
            if a["silent"]:
                out["silent"].append({"track_id": t.id, "name": t.name, "guid": t.reaper_guid,
                                      "reasons": ["rendered audio is silent: load a sound (preset, program, library) in the instrument"]})
        out["ok"], out["audio_verified"] = not out["silent"], True
        out["note"] = f"each track rendered alone for {seconds:g} s from its first note"
        return out

    @op("verification", "Verify an audio file: exists, readable, not silent, duration, peak/true peak, clipping.")
    def verify_audio(self, path: str, min_duration_s: float = .5) -> dict:
        a = self.audio_analyze(path)
        vr = VerificationResult("verify_audio")
        vr.add_check("not_silent", not a["silent"], a["peak_dbfs"])
        vr.add_check("duration", a["duration_s"] >= min_duration_s, a["duration_s"])
        vr.add_check("no_clipping_in_fixed_point_range", a["clipped_samples"] == 0 or a["peak_dbfs"] > 0, a["clipped_samples"])
        vr.finish(Level.AUDIO_VERIFIED)
        return vr.as_dict()

    @op("verification", "Verify a plugin's parameters against a saved snapshot.", needs_reaper=True)
    def verify_plugin_state(self, track_guid: str, fx_guid: str, label: str, tol: float = 1e-3) -> dict:
        snap = json.loads((self.cfg.ws / "presets" / f"{label}.rmimstate.json").read_text(encoding="utf-8"))
        scan=self.plugin_get_parameters(track_guid,fx_guid)
        self._guard_scan(scan)
        self._guard_scan(snap)
        if len(snap["params"])!=scan["count"]:raise ValueError("Incomplete state")
        cur = {p["index"]: p["normalized"] for p in scan["params"]}
        bad = [p for p in snap["params"] if abs(cur.get(p["index"], -1) - p["normalized"]) > tol]
        vr = VerificationResult("verify_plugin_state")
        vr.add_check("params_match_snapshot", not bad, {"mismatches": bad[:20], "checked": len(snap["params"])})
        vr.finish(Level.STATE_VERIFIED)
        return vr.as_dict()

    @op("verification", "Verify automation lanes of a track against REAPER.", needs_reaper=True)
    def verify_automation(self, track: str) -> dict:
        return self.automation_verify(track)

    @op("verification", "Project-level verification: MIDI vs REAPER + musical validation.", needs_reaper=True)
    def verify_project(self) -> dict:
        return {"midi": self.verify_midi(), "musical": self.composition_validate()}

    @op("verification", "Verify an export folder (alias of cubase_verify_export).")
    def verify_export(self, export_root: str) -> dict:
        return self.cubase_verify_export(export_root)

    # ================================================================== memory / transactions
    @op("memory", "Store a project fact/decision (concept, motif, decision with reason, rejected option…). Secrets are refused.")
    def memory_remember(self, kind: str, key: str, value: Any, reason: str = "") -> dict:
        return {"id": self.memory.remember(self._p().id, kind, key, value, reason)}

    @op("memory", "Recall project memory (by kind/key); include_history shows superseded decisions.", high_level=True)
    def memory_recall(self, kind: Optional[str] = None, key: Optional[str] = None, include_history: bool = False) -> list[dict]:
        return self.memory.recall(self._p().id, kind, key, include_history)

    @op("memory", "Full musical context of the current project for a newly connected client.")
    def memory_context(self) -> dict:
        return self.memory.context_summary(self._p().id)

    @op("transaction", "Undo the last committed RMIM transaction by compensating actions (reports anything irreversible).", mutates_reaper=True)
    def transaction_undo(self) -> dict:
        return self.tx.undo()

    @op("transaction", "List RMIM transactions.")
    def transaction_list(self) -> list[dict]:
        return [t.as_dict() for t in self.tx.history]

    # ================================================================== workflows
    @op("workflow", "Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement -> (optional) REAPER push + verify.", high_level=True)
    def workflow_compose_from_melody(self, notes: NoteList, title: str = "From melody", style: str = "dark_ambient", bars_per_section: int = 8,
                                     push_to_reaper: bool = False, seed: int = 1) -> dict:
        steps = []
        modes = self.harmony_detect_scale(notes)
        steps.append({"step": "detect_modes", "top": modes[:3]})
        top = modes[0]
        meter = 4
        sections = [{"name": "Intro", "function": "intro", "bars": bars_per_section // 2}, {"name": "Theme A", "function": "theme_a", "bars": bars_per_section},
                    {"name": "Development", "function": "development", "bars": bars_per_section}, {"name": "Climax", "function": "climax", "bars": bars_per_section},
                    {"name": "Reprise", "function": "reprise", "bars": bars_per_section}, {"name": "Outro", "function": "outro", "bars": bars_per_section // 2}]
        res = self.composition_generate(title=title, style=style, root=top["root"], mode=top["mode"], sections=sections, seed=seed, melody=notes)
        steps.append({"step": "compose", "tracks": len(res["summary"]["tracks"])})
        val = self.composition_validate()
        steps.append({"step": "validate", "level": val["level"]})
        if push_to_reaper:
            steps.append({"step": "push", "verification": self.project_push_to_reaper(new_tab=True).get("verification")})
        return {"steps": steps, "project_id": res["project_id"], "summary": res["summary"]}

    @op("workflow", "Chord progression -> melody -> counterpoint -> arrangement.", high_level=True)
    def workflow_compose_from_harmony(self, chords: list[str], root: str, mode: str, style: str = "dark_ambient", beats_per_chord: float = 4,
                                      title: str = "From harmony", seed: int = 1) -> dict:
        tcs = [TimedChord(parse_chord(c), i * beats_per_chord, beats_per_chord) for i, c in enumerate(chords)]
        from .compose.harmony import voice_progression
        voice_progression(tcs)
        mel = self.melody_generate(root, mode, bars=int(len(chords) * beats_per_chord / 4), style=style, seed=seed,
                                   chords=[{"symbol": c, "start": t.start, "duration": t.duration} for c, t in zip(chords, tcs)])
        return self.workflow_compose_from_melody(mel["notes"], title, style, seed=seed)

    @op("workflow", "Reference (local file) -> style profile -> composition plan -> composition.", high_level=True)
    def workflow_compose_from_reference(self, path: str, title: str = "From reference", bars: int = 64, seed: int = 1) -> dict:
        prof = self.reference_extract_style_profile([path])
        plan = self.reference_generate_composition_plan(prof, bars)
        style = max(plan["style_blend"], key=plan["style_blend"].get)
        mode = (plan.get("modes") or ["natural_minor"])[0]
        res = self.composition_generate(title=title, style=style, style_blend=plan["style_blend"], mode=mode, tempo=plan["tempo"],
                                        sections=plan["sections"], seed=seed, concept=f"after reference {Path(path).name}")
        return {"style_profile": prof, "plan": plan, "result": res}

    @op("workflow", "Full arrangement from a style and a section plan, then validation and (optionally) REAPER push.", high_level=True)
    def workflow_create_full_arrangement(self, style: str, root: str = "D", mode: Optional[str] = None, bars: int = 64, title: str = "Arrangement",
                                         seed: int = 1, push_to_reaper: bool = False) -> dict:
        res = self.composition_generate(title=title, style=style, root=root, mode=mode, bars=bars, seed=seed)
        out = {"compose": res["summary"], "analysis": self.arrangement_analyze()}
        if push_to_reaper:
            out["push"] = self.project_push_to_reaper(new_tab=True)
        return out

    @op("workflow", "Design an instrument for a role: load plugin -> capability scan -> timbre test -> (preset audition | refinement) -> save -> profile.",
        mutates_reaper=True, high_level=True)
    def workflow_design_instrument(self, track_guid: str, plugin_name: str, role: str, kind: str,
                                   mode: Literal["PRESET_FIRST", "CUSTOM_SYNTHESIS", "ANALYZE_ONLY"] = "ANALYZE_ONLY") -> dict:
        fx = self.plugin_load(track_guid, plugin_name)
        cap = self.plugin_scan_capabilities(track_guid, fx["guid"], fx["name"])
        out = {"plugin": fx, "capabilities": {k: cap[k] for k in ("parameter_count", "reaper_programs", "vstpreset_files", "unresolved_semantics")}}
        if mode == "PRESET_FIRST":
            cands = self.sound_design_find_presets(plugin_name, kind)["candidates"]
            out["audition"] = self.sound_design_audition_presets(track_guid, fx["guid"], kind, cands, role) if cands else \
                {"error": "no .vstpreset candidates found; use CUSTOM_SYNTHESIS or export presets from the plugin"}
        elif mode == "CUSTOM_SYNTHESIS":
            out["refine"] = self.sound_design_refine_patch(track_guid, fx["guid"], kind, role)
        out["timbre_profile"] = self.sound_design_analyze_timbre(track_guid, role, f"{role}_{plugin_name.replace(' ', '_')}")
        return out

    @op("workflow", "Timbre-aware counterpoint for a block using measured profiles.", high_level=True)
    def workflow_generate_timbre_aware_counterpoint(self, block: str, role: str = "atmospheric_slow") -> dict:
        p = self._p()
        b = p.block(block)
        mel = [dict(n.model_dump(), start=n.start) for t in p.tracks if t.role == "lead" for c in t.clips if c.block_id == b.id for n in c.notes]
        res = self.counterpoint_generate_timbre_aware(mel, str(b.tonal_center), b.mode, role=role, tempo_bpm=p.tempo_map.bpm_at(b.start))
        best = res["variants"][0]
        ct = next((t for t in p.tracks if t.role == "counter"), None) or Track(name="Counter", role="counter", order=len(p.tracks))
        if ct not in p.tracks:
            p.tracks.append(ct)
        ct.clips = [c for c in ct.clips if c.block_id != b.id or c.locked]
        ct.clips.append(Clip(name=f"{b.name} counter (timbre-aware)", start=b.start, length=b.end - b.start, block_id=b.id,
                             notes=[NoteEv(**n) for n in best["notes"]], generator={"engine": "counterpoint_timbre_aware"}))
        self._save()
        return {"chosen": best["metrics"], "timbre_constraints": res.get("timbre_constraints")}

    @op("workflow", "Create a transition between two blocks: analyse -> options -> realise chosen option.", high_level=True)
    def workflow_create_transition(self, from_block: str, to_block: str, option_index: int = 0) -> dict:
        s = self.transition_suggest(from_block, to_block)
        opt = s["options"][min(option_index, len(s["options"]) - 1)]
        return {"options": [o["kind"] for o in s["options"]], "chosen": opt, "result": self.transition_generate(from_block, to_block, opt["kind"])}

    @op("workflow", "Record a melody (or pass a synthetic stream), quantize, map to mode, analyse and harmonise.", high_level=True)
    def workflow_record_and_harmonize(self, notes: Optional[NoteList] = None, track_guid: Optional[str] = None, grid: str = "1/8",
                                      strength: float = .8, map_mode: Optional[str] = None, root: Optional[str] = None, mode: Optional[str] = None,
                                      style: str = "dungeon_synth") -> dict:
        if track_guid and not notes:
            back = self._b().lua("read_track_notes", track=track_guid)
            notes = [{"pitch": n[0], "start": n[1], "duration": n[2], "velocity": n[3]} for n in back["notes"]]
            src = "reaper_track"
        else:
            src = "provided/synthetic stream (no hardware test)"
        if map_mode and root and mode:
            notes = self.midi_map_to_mode(notes, root, mode, map_mode)["notes"]
        q = self.midi_quantize(notes=notes, grid=grid, strength=strength)["notes"]
        h = self.harmony_harmonize_melody(q, root, mode, style=style, variants=3)
        return {"source": src, "quantized": q, "harmony": h}

    @op("workflow", "Refinement pass: validate, suggest improvements, regenerate weakest block with a new seed (user parts kept).", high_level=True)
    def workflow_refine_composition(self, seed: int = 5) -> dict:
        val = self.composition_validate()
        weakest = None
        worst = -1.0
        for b in val["blocks"]:
            cp = b.get("counterpoint")
            if cp:
                bad = cp["strong_beat_dissonance_ratio"] + .2 * cp["parallel_perfects"] + .2 * cp["voice_crossings"]
                if bad > worst:
                    worst, weakest = bad, b["block"]
        out = {"validation": val, "suggestions": self.arrangement_suggest_improvements()}
        if weakest:
            out["regenerated"] = {"block": weakest, **self.composition_develop_block(weakest, seed=seed)}
        return out

    @op("workflow", "Mix workflow: render stems -> analyse -> plan -> (optional) apply gains -> render again -> compare.", mutates_reaper=True, high_level=True)
    def workflow_mix_project(self, apply: bool = False, style: Optional[str] = None) -> dict:
        p = self._p()
        stems, tmap = {}, {}
        for t in p.tracks:
            if t.reaper_guid and t.clips and t.role != "harmony_guide":
                r = self.audio_render([t.reaper_guid], 0, p.length_beats(), 3.0, label=f"mix_{t.role}")
                f = [x["path"] for x in r.get("files", []) if x.get("bytes")]
                if f:
                    stems[t.name] = {"path": f[0], "role": t.role}
                    tmap[t.name] = t.reaper_guid
        an = self.mixing_analyze(stems)
        plan = self.mixing_create_plan(an, style or (list(p.style)[0] if p.style else "dark_ambient"))
        out = {"analysis": an, "plan": plan}
        if apply:
            out["applied"] = self.mixing_apply(plan["moves"], tmap)
        return out

    @op("workflow", "Export to Cubase (EDITABLE_PRODUCTION): optional stem render, package, verification, import assistant.", high_level=True)
    def workflow_export_to_cubase(self, render_stems: bool = False, mode: str = "EDITABLE_PRODUCTION") -> dict:
        stems = None
        if render_stems:
            r = self.cubase_export_stems(render=True)
            return r
        res = self.cubase_export_project(mode, stems=stems)
        res["import_assistant"] = self.cubase_check_dependencies(res["root"])["exit_code"]
        return res

    # ================================================================== arranger in REAPER (regions + SWS Region Playlist)
    @op("arranger", "Create the REAPER Arranger analog: coloured part regions (A Intro, B ...), Arranger Chain 1 as an SWS "
        "Region Playlist (verified by save/reload), and colours for tracks, items (by part) and mixer strips.",
        mutates_reaper=True, high_level=True)
    def arranger_setup_in_reaper(self, parts: Optional[list[dict]] = None, chain: Optional[list[dict]] = None,
                                 colorize: bool = True, sws_playlist: bool = True) -> dict:
        from .reaper import arranger
        tx = self.tx.begin("arranger setup in REAPER", snapshot=True, require_snapshot=True)
        res = self.tx.step("arranger_set", lambda: arranger.setup(self._b(), self.project, parts=parts, chain=chain,
                                                                   colorize=colorize, sws_playlist=sws_playlist), None)
        self.tx.commit()
        return {"transaction": tx.id, **res}

    @op("arranger", "List the arranger parts (regions) and the chain in the current REAPER project.")
    def arranger_list_reaper(self) -> dict:
        return self._b().lua("arranger_list")

    @op("arranger", "Edit parts with all their content in REAPER: edit=duplicate|move|delete|reorder; part='C' or 'C Theme'; "
        "to=part or 'end'; order=['A','C','B','D'] for reorder. Constant tempo only; items re-coloured by part afterwards.",
        mutates_reaper=True, high_level=True)
    def arranger_edit_reaper(self, edit: str, part: Optional[str] = None, to: Optional[str] = None,
                             order: Optional[list[str]] = None, recolor: bool = True) -> dict:
        from .reaper import arranger
        tx = self.tx.begin(f"arranger {edit} {part or order}", snapshot=True, require_snapshot=True)
        res = self.tx.step("arranger_edit", lambda: self._b().lua("arranger_edit", timeout_s=120, edit=edit, part=part, to=to,
                                                                  order=order or []), None)
        self.tx.commit()
        if recolor:
            try:
                res["colors"] = arranger.colorize_project(self._b(), self.project)
            except Exception as e:  # noqa: BLE001 - the edit itself is done; report the colour problem separately
                res["colors"] = {"error": str(e)}
        res["note"] = "REAPER changed; the RMIM IR keeps the previous section order until the project is read back."
        return {"transaction": tx.id, **res}

    @op("arranger", "Set Arranger Chain 1 (play order with repeats): chain=[{part:1,count:1},{id:<region>,count:2}]; "
        "rewrites the SWS Region Playlist when the project is saved.", mutates_reaper=True)
    def arranger_set_chain_reaper(self, chain: list[dict], write_sws: bool = True) -> dict:
        from .reaper import arranger
        r = self._b().lua("arranger_set_chain", chain=chain)
        if write_sws:
            r["sws_playlist"] = arranger.write_playlist(self._b())
        return r

    @op("arranger", "Write Arranger Chain 1 into the SWS Region Playlist of the saved RMIM project and verify it by save/reload.",
        mutates_reaper=True)
    def arranger_write_sws_playlist(self) -> dict:
        from .reaper import arranger
        return arranger.write_playlist(self._b())

    @op("arranger", "Colour REAPER tracks (also mixer strips) by role and items by arranger part.", mutates_reaper=True)
    def reaper_colorize(self, items: bool = True) -> dict:
        from .reaper import arranger
        return arranger.colorize_project(self._b(), self.project, items=items)

    @op("arranger", "SWS info: version and the exact names of Region Playlist actions found in this REAPER (nothing guessed).")
    def sws_info(self, patterns: Optional[list[str]] = None) -> dict:
        return self._b().lua("sws_info", patterns=patterns or ["Region Playlist"], limit=100)

    @op("arranger", "Run one SWS Region Playlist action by its exact name from sws_info (e.g. open the Region Playlist window).",
        mutates_reaper=True)
    def sws_region_playlist_action(self, name: str) -> dict:
        if "Region Playlist" not in name and "region playlist" not in name:
            raise ValueError("only SWS Region Playlist actions are allowed here")
        return self._b().lua("run_action_by_name", name=name)

    @op("workflow", "Production composition gated by measured palette. Write only on explicit request. Export separately after review.", high_level=True)
    def workflow_create_complete_composition(self, title: str, style: str, root: str = "D", mode: Optional[str] = None, bars: int = 64,
                                             tempo: Optional[float] = None, sections: Optional[list[dict]] = None, seed: int = 1,
                                             push_to_reaper: bool = False, instruments: Optional[dict[str, str]] = None, export: bool = False,
                                             roles: Optional[list[str]] = None, reviewed_pairs: Optional[list[list[str]]] = None,
                                             expected_rpp: str = "") -> dict:
        from .compose.arrangement import STYLE_ROLES
        roles=roles or STYLE_ROLES.get(style,["pad","lead","counter","bass"])
        if not self.project:return {"PALETTE_READY":False,"required_roles":roles,"next":"project_create, then palette_probe per role","CUBASE_LOCK":True}
        status=self.palette_status(roles,reviewed_pairs)
        if not status["PALETTE_READY"]:return status
        if instruments:raise ValueError("Use tested tracks, do not reload instruments")
        out=self.composition_generate(title=title,style=style,root=root,mode=mode,bars=bars,tempo=tempo,sections=sections,seed=seed,roles=roles,reviewed_pairs=reviewed_pairs)
        if push_to_reaper:out["reaper"]=self.palette_write(expected_rpp,reviewed_pairs)
        if export:out["export_pending"]="Review MIDI, FX and automation, save RPP, production_capture, then cubase_export_project"
        return out
