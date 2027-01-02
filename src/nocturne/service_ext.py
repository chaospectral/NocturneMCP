"""Nocturne service, part 2: arrangement, transitions, MIDI performance, plugins, sound design, audio, reference,
Scaler, automation, mixing/mastering, Cubase export, verification, memory and workflows."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal, Optional

from .ir.model import AutomationLane, AutoPoint, Clip, NoteEv, Track
from .registry import op
from .service import NoteList, NocturneService, _notes
from .theory.core import Note, Scale, TimedChord, notes_from, parse_chord, pc as to_pc
from .verify.engine import Level, VerificationResult

from .archive_ops import ArchiveOps
from .cubase_ops import CubaseOps
from .cubase_pattern_ops import PatternOps
from .desk_ops import DeskOps
from .dialogue_ops import DialogueOps
from .guitar_ops import GuitarOps
from .mix_ops import MixOps
from .mpe_ops import MpeOps
from .preset_ops import PresetOps
from .production import Production
from .profile_ops import ProfileOps
from .scaler.ops import ScalerOps
from .variety_ops import VarietyOps


class NocturneServiceExt(ScalerOps, PatternOps, GuitarOps, CubaseOps, MpeOps, DialogueOps, ArchiveOps, MixOps, PresetOps, VarietyOps, DeskOps, ProfileOps, Production, NocturneService):
    # ================================================================== arrangement.*
    @op("arrangement", "Create a full arrangement (form A/B/C/D…, intensity curve, instrument entries/exits, transitions) — alias of composition_generate with an explicit section plan.",
        high_level=True)
    def arrangement_create(self, sections: list[dict], title: str = "Nocturne Arrangement", style: str = "dark_ambient", root: Optional[str] = None,
                           mode: Optional[str] = None, tempo: Optional[float] = None, seed: Optional[int] = None, roles: Optional[list[str]] = None) -> dict:
        return self.composition_generate(title=title, style=style, root=root, mode=mode, tempo=tempo, sections=sections, seed=seed, roles=roles)

    @op("arrangement", "Dramaturgy analysis: intensity curve, entries/exits, climax position, contrast, verbatim repetition.")
    def arrangement_analyze(self) -> dict:
        from .compose.arrangement import arrangement_analysis
        return arrangement_analysis(self._p())

    @op("arrangement", "Develop one section (new seed / intensity / mode), keeping user-edited parts.")
    def arrangement_develop_section(self, block: str, seed: Optional[int] = None, intensity: Optional[float] = None, mode: Optional[str] = None) -> dict:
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

    @op("transition", "Realise a transition option in the IR (clips/automation). Bring it into Cubase with cubase_live_apply or cubase_export_changes to hear it.",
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
    @op("midi", "Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize). With track instead of notes: the notes of a project track; write=true puts the result back there "
        "(a backup is kept).", high_level=True)
    def midi_quantize(self, notes: Optional[NoteList] = None, track: Optional[str] = None, grid: str = "1/16", strength: float = 1.0, swing: float = 0.0, quantize_ends: bool = False,
                      duration_grid: Optional[str] = None, window: float = 1.0, groove: Optional[list[float]] = None, write: bool = False) -> dict:
        from .midi.performance import quantize
        if (notes is None) == (track is None) or (write and not track):
            raise ValueError("give either notes or track; write needs track")
        q = _notes(quantize(notes if track is None else self.midi_read_track(track)["notes"], grid, strength, swing, quantize_ends, duration_grid, window, groove))
        return {"notes": q, **({"written": self.midi_write_track(track, q)} if write else {})}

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

    # ================================================================== sound_design.*
    @op("sound_design", "Create a timbre plan (spec with measurable targets) for a role and timbre type.", high_level=True)
    def sound_design_create_plan(self, role: str, kind: str, description: str = "", mode: Literal["PRESET_FIRST", "CUSTOM_SYNTHESIS"] = "PRESET_FIRST",
                                 overrides: Optional[dict] = None) -> dict:
        from .compose.sound_design import TIMBRE_TYPES, TimbreSpec
        spec = TimbreSpec.from_kind(kind, role, description, overrides)
        return {"spec": spec.as_dict(), "mode": mode, "available_kinds": sorted(TIMBRE_TYPES),
                "steps": ["choose presets in the plug-in", "sound_test_midi", "export the audio in Cubase", "sound_test_measure", "sound_design_evaluate", "choose", "refine"] if mode == "PRESET_FIRST"
                else ["load an init sound", "plugin_get_parameters", "sound_test_midi + export + sound_test_measure", "sound_design_evaluate", "plugin_set_parameters (small groups)", "export and measure again", "keep or plugin_restore_state"]}

    # ================================================================== audio.*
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
    @op("reference", "Import a local reference file (audio/MIDI) into the workspace (links/streams: only with permitted local copies).")
    def reference_import(self, path: str) -> dict:
        import shutil
        src = self.cfg.check_path(path, must_exist=True)
        dst = self.cfg.ws / "references" / src.name
        if src != dst:
            shutil.copy2(src, dst)
        return {"imported": str(dst), "note": "URLs are not downloaded by Nocturne; save a local file you are permitted to use"}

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
        blend = style_profile.get("suggested_nocturne_style_blend", {"dark_ambient": 1.0})
        tempo = style_profile.get("rhythmic_language", {}).get("tempo_bpm") or 70
        nsec = int(style_profile.get("structural_profile", {}).get("mean_sections") or 4)
        nsec = max(3, min(7, nsec))
        fns = ["intro", "theme_a", "development", "climax", "theme_b", "reprise", "outro"][:nsec - 1] + ["outro"]
        per = max(4, bars // nsec)
        return {"style_blend": blend, "tempo": round(tempo), "modes": style_profile.get("harmonic_language", {}).get("preferred_modes"),
                "sections": [{"name": f.replace("_", " ").title(), "function": f, "bars": per} for f in fns],
                "next": "composition_generate(style_blend=..., sections=..., tempo=...)"}

    # ================================================================== scaler.*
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
        return {"files": out, "how": "drag a file into Scaler's detect area, or work inside Scaler with scaler_connect and scaler_compose"}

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

    @op("automation", "Transition automation between two blocks (filter/reverb/volume).")
    def automation_generate_transition(self, from_block: str, to_block: str, kind: Literal["filter_sweep", "reverb_tail", "timbral_morph"] = "filter_sweep") -> dict:
        return self.transition_generate(from_block, to_block, kind)

    @op("automation", "Slow evolving modulation across a block for a track (macro/filter/width).")
    def automation_generate_evolution(self, track: str, block: str, target: Literal["plugin_param", "volume", "pan"] = "plugin_param",
                                      param_name: str = "filter_cutoff", depth: float = .3, seed: int = 0) -> dict:
        b = self._p().block(block)
        return self.automation_create(track, target, b.start, b.end, "slow_evolution", .5 - depth / 2, .5 + depth / 2, param_name=param_name,
                                      resolution_beats=max(1.0, (b.end - b.start) / 32), seed=seed)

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

    @op("mixing", "Compare two mix renders (before/after).")
    def mixing_compare(self, before: str, after: str) -> dict:
        return self.audio_compare(before, after)

    @op("mastering", "Master analysis: loudness, LRA, true peak, tonal balance, stereo, clipping.", high_level=True)
    def mastering_analyze(self, path: str) -> dict:
        a = self.audio_analyze(path)
        return {k: a.get(k) for k in ("integrated_lufs", "lra_lu", "true_peak_dbtp", "crest_factor_db", "clipped_samples", "stereo", "dc_offset")} | \
               {"tonal_balance_db": a.get("spectral", {}).get("band_energy_db")}

    # ================================================================== cubase.*
    @op("cubase", "Export the project as a package for a new Cubase 16 Pro project (default EDITABLE_PRODUCTION) and verify the package (EXPORT_VERIFIED).", high_level=True)
    def cubase_export_project(self, mode: str = "EDITABLE_PRODUCTION", tracks: Optional[list[str]] = None, regions: Optional[list[str]] = None,
                              stems: Optional[dict[str, dict]] = None, reference_mix: Optional[str] = None, previous_manifest: Optional[str] = None) -> dict:
        from .export.cubase import export
        p = self._p()
        timbres = {f["key"]: f["value"] for f in self.memory.recall(p.id, "timbre_profile")}
        mixer = self.memory.recall(p.id, "production", "mixer")
        r = export(p, self.cfg.ws / "exports", mode, mixer_capture=mixer[-1]["value"] if mixer else None, tracks=tracks, regions=regions, stems=stems, timbre_profiles=timbres,
                   reference_mix=reference_mix, previous_manifest=previous_manifest)
        self.memory.remember(p.id, "export", f"cubase:{mode}:{p.version}", {"root": r["root"], "level": r["verification"]["level"]}, supersede=False)
        return {"root": r["root"], "files": r["files"], "native_restore_verified": False, "verification": {k: r["verification"][k] for k in ("level", "passed", "total")},
                "report": r["report"]}

    @op("cubase", "Plan an export (what goes into the package for a mode).")
    def cubase_plan_export(self, mode: str = "EDITABLE_PRODUCTION", tracks: Optional[list[str]] = None, regions: Optional[list[str]] = None) -> dict:
        from .export.cubase import plan_export
        return plan_export(self._p(), mode, self.cfg.ws / "exports", tracks, regions)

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

    @op("cubase", "Compare a MIDI file exported back from Cubase with the Nocturne project (note-exact per track name).")
    def cubase_compare_projects(self, cubase_midi_path: str) -> dict:
        from .midi.channels import dedupe_overlaps, planned_notes
        from .midi.smf import compare_notes, read_smf
        d = read_smf(self.cfg.check_path(cubase_midi_path, True))
        by = {t["name"]: t for t in d["tracks"]}
        out = {}
        for t in self._p().tracks:
            if t.name not in by:
                out[t.name] = "missing in Cubase file"
                continue
            out[t.name] = compare_notes(dedupe_overlaps(planned_notes(t)), by[t.name]["notes"], tol_beats=4 / 960)
        ok = all(isinstance(v, dict) and v["exact"] for v in out.values())
        return {"tracks": out, "level": Level.CUBASE_IMPORT_VERIFIED.value if ok else Level.PARTIALLY_VERIFIED.value}

    # ---- refining a project that lives in Cubase (see cubase_refine.py)
    def _backup_ir(self, why: str) -> str:
        p = self._p()
        f = self.cfg.ws / "backups" / f"{p.id}_v{p.version}_{why}_{time.strftime('%Y%m%d-%H%M%S')}.json"
        f.write_text(p.to_json(), encoding="utf-8")
        return str(f)

    @op("cubase", "Open a Cubase project for refinement: reads a MIDI file or DAWproject exported from Cubase (.cpr cannot be read), makes a Nocturne "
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
        "A track changed on both sides is a conflict: on_conflict=report keeps Nocturne's version and lists it, cubase takes Cubase's, nocturne keeps Nocturne's.",
        high_level=True)
    def cubase_update_project(self, path: str, on_conflict: Literal["report", "cubase", "nocturne"] = "report") -> dict:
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

    @op("cubase", "Hand the refined project back to Cubase: a MIDI file with only the changed and new tracks (named 'Lead (Nocturne 1)', no tempo or markers), "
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
        "file (tells the folder; the file itself is not touched). The first call makes a Nocturne project, later calls take over what was edited in Cubase. "
        "Then edit with midi_read_track / midi_write_track or generators and write back with cubase_live_apply. Muted tracks are not readable.", high_level=True)
    def cubase_live_open(self, project_path: str, style: str = "dark_ambient", sections: Optional[list[dict]] = None,
                         on_conflict: Literal["report", "cubase", "nocturne"] = "report") -> dict:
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
    @op("verification", "Verify an audio file: exists, readable, not silent, duration, peak/true peak, clipping.")
    def verify_audio(self, path: str, min_duration_s: float = .5) -> dict:
        a = self.audio_analyze(path)
        vr = VerificationResult("verify_audio")
        vr.add_check("not_silent", not a["silent"], a["peak_dbfs"])
        vr.add_check("duration", a["duration_s"] >= min_duration_s, a["duration_s"])
        vr.add_check("no_clipping_in_fixed_point_range", a["clipped_samples"] == 0 or a["peak_dbfs"] > 0, a["clipped_samples"])
        vr.finish(Level.AUDIO_VERIFIED)
        return vr.as_dict()

    @op("verification", "Verify an export folder (alias of cubase_verify_export).")
    def verify_export(self, export_root: str) -> dict:
        return self.cubase_verify_export(export_root)

    # ================================================================== memory
    @op("memory", "Store a project fact/decision (concept, motif, decision with reason, rejected option…). Secrets are refused.")
    def memory_remember(self, kind: str, key: str, value: Any, reason: str = "") -> dict:
        return {"id": self.memory.remember(self._p().id, kind, key, value, reason)}

    @op("memory", "Recall project memory (by kind/key); include_history shows superseded decisions.", high_level=True)
    def memory_recall(self, kind: Optional[str] = None, key: Optional[str] = None, include_history: bool = False) -> list[dict]:
        return self.memory.recall(self._p().id, kind, key, include_history)

    @op("memory", "Full musical context of the current project for a newly connected client.")
    def memory_context(self) -> dict:
        return self.memory.context_summary(self._p().id)

    # ================================================================== workflows
    @op("workflow", "Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement.", high_level=True)
    def workflow_compose_from_melody(self, notes: NoteList, title: str = "From melody", style: str = "dark_ambient", bars_per_section: int = 8, seed: Optional[int] = None) -> dict:
        steps = []
        modes = self.harmony_detect_scale(notes)
        steps.append({"step": "detect_modes", "top": modes[:3]})
        top, n = modes[0], bars_per_section
        sections = [{"name": "Intro", "function": "intro", "bars": n // 2}, {"name": "Theme A", "function": "theme_a", "bars": n}, {"name": "Development", "function": "development", "bars": n},
                    {"name": "Climax", "function": "climax", "bars": n}, {"name": "Reprise", "function": "reprise", "bars": n}, {"name": "Outro", "function": "outro", "bars": n // 2}]
        res = self.composition_generate(title=title, style=style, root=top["root"], mode=top["mode"], sections=sections, seed=seed, melody=notes)
        steps += [{"step": "compose", "tracks": len(res["summary"]["tracks"])}, {"step": "validate", "level": self.composition_validate()["level"]}]
        return {"steps": steps, "project_id": res["project_id"], "summary": res["summary"]}

    @op("workflow", "Full arrangement from a style and a section plan, then its analysis.", high_level=True)
    def workflow_create_full_arrangement(self, style: str, root: Optional[str] = None, mode: Optional[str] = None, bars: int = 64, title: str = "Arrangement", seed: Optional[int] = None) -> dict:
        res = self.composition_generate(title=title, style=style, root=root, mode=mode, bars=bars, seed=seed)
        return {"compose": res["summary"], "analysis": self.arrangement_analyze()}

    @op("workflow", "Quantize a melody, map it to a mode if wanted, analyse and harmonise it. track = a track of the current project, for example one the user played into Cubase and cubase_live_open read; or notes.", high_level=True)
    def workflow_record_and_harmonize(self, notes: Optional[NoteList] = None, track: Optional[str] = None, grid: str = "1/8", strength: float = .8, map_mode: Optional[str] = None,
                                      root: Optional[str] = None, mode: Optional[str] = None, style: str = "dungeon_synth") -> dict:
        if (notes is None) == (track is None):
            raise ValueError("give either notes or track")
        src = "given notes"
        if track:
            r = self.midi_read_track(track)
            notes, src = r["notes"], f"track '{r['track']}'"
        if not notes:
            raise ValueError("there are no notes")
        if map_mode and root and mode:
            notes = self.midi_map_to_mode(notes, root, mode, map_mode)["notes"]
        q = self.midi_quantize(notes=notes, grid=grid, strength=strength)["notes"]
        return {"source": src, "quantized": q, "harmony": self.harmony_harmonize_melody(q, root, mode, style=style, variants=3)}

    @op("workflow", "Package for a new Cubase project: export, verification, import assistant.", high_level=True)
    def workflow_export_to_cubase(self, mode: str = "EDITABLE_PRODUCTION") -> dict:
        res = self.cubase_export_project(mode)
        res["import_assistant"] = self.cubase_check_dependencies(res["root"])["exit_code"]
        return res

    @op("workflow", "Chord progression -> melody -> counterpoint -> arrangement.", high_level=True)
    def workflow_compose_from_harmony(self, chords: list[str], root: str, mode: str, style: str = "dark_ambient", beats_per_chord: float = 4,
                                      title: str = "From harmony", seed: Optional[int] = None) -> dict:
        tcs = [TimedChord(parse_chord(c), i * beats_per_chord, beats_per_chord) for i, c in enumerate(chords)]
        from .compose.harmony import voice_progression
        voice_progression(tcs)
        mel = self.melody_generate(root, mode, bars=int(len(chords) * beats_per_chord / 4), style=style, seed=seed,
                                   chords=[{"symbol": c, "start": t.start, "duration": t.duration} for c, t in zip(chords, tcs)])
        return self.workflow_compose_from_melody(mel["notes"], title, style, seed=seed)

    @op("workflow", "Reference (local file) -> style profile -> composition plan -> composition.", high_level=True)
    def workflow_compose_from_reference(self, path: str, title: str = "From reference", bars: int = 64, seed: Optional[int] = None) -> dict:
        prof = self.reference_extract_style_profile([path])
        plan = self.reference_generate_composition_plan(prof, bars)
        style = max(plan["style_blend"], key=plan["style_blend"].get)
        mode = (plan.get("modes") or ["natural_minor"])[0]
        res = self.composition_generate(title=title, style=style, style_blend=plan["style_blend"], mode=mode, tempo=plan["tempo"],
                                        sections=plan["sections"], seed=seed, concept=f"after reference {Path(path).name}")
        return {"style_profile": prof, "plan": plan, "result": res}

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

    @op("workflow", "Refinement pass: validate, suggest improvements, regenerate weakest block with a new seed (user parts kept).", high_level=True)
    def workflow_refine_composition(self, seed: Optional[int] = None) -> dict:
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
