"""RMIM service: every operation of the unified MCP gateway (registered in the Tool Registry)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Literal, Optional

from .config import Config
from .ir.model import AutomationLane, AutoPoint, Clip, CompositionBlock, Marker, NoteEv, PluginRef, Project, TempoMap, TempoPoint, TimeSig, Track
from .memory.store import ProjectMemory
from .registry import op
from .theory.core import Chord, Note, Scale, TimedChord, notes_from, parse_chord, pc as to_pc
from .tx.manager import TransactionManager
from .verify.engine import Level, VerificationResult, verify_envelope, verify_param_change

NoteList = list[dict]


class NotConnected(RuntimeError):
    pass


def _notes(ns) -> list[dict]:
    return [n.as_dict() if isinstance(n, Note) else n for n in ns]


from . import __version__


class RMIMService:
    @op("project", "Read running RMIM code and installed distribution versions without contacting REAPER.", high_level=True)
    def rmim_version(self) -> dict:
        from importlib.metadata import version, PackageNotFoundError
        import sys
        try:
            installed = version("rmim")
        except PackageNotFoundError:
            installed = None
        return {"code_version": __version__, "package_version": installed,
                "versions_match": installed == __version__,
                "module": str(Path(__file__).resolve()), "python": sys.executable}

    def __init__(self, cfg: Config | None = None, bridge=None):
        self.cfg = cfg or Config.load()
        self.memory = ProjectMemory(self.cfg.ws / "memory.sqlite")
        self.bridge = bridge if bridge is not None else self._make_bridge()
        self.tx = TransactionManager(self.bridge, self.cfg.ws / "backups", self.cfg.ws / "logs" / "transactions.jsonl")
        self.project: Project | None = None
        self.jsfx_name = "RMIM/RMIM_ScaleMapper"

    def _make_bridge(self):
        from .reaper.bridge import Bridge, FileTransport
        if not self.cfg.reaper_daemon_root:
            return None
        return Bridge(FileTransport(self.cfg.reaper_daemon_root), timeout_s=self.cfg.bridge_timeout_s,
                      journal_path=self.cfg.ws / "logs" / "bridge_journal.jsonl", lua_ops_path=self.cfg.lua_ops_path)

    def _b(self):
        if self.bridge is None:
            raise NotConnected("REAPER bridge not configured: install reaper-daemon and set reaper_daemon_root (doctor.ps1)")
        return self.bridge

    def _p(self) -> Project:
        if self.project is None:
            raise RuntimeError("no current project: call project_create or project_load first")
        return self.project

    def _save(self, reason: str = ""):
        p = self._p()
        (self.cfg.ws / "projects").mkdir(parents=True, exist_ok=True)
        (self.cfg.ws / "projects" / f"{p.id}.json").write_text(p.to_json(), encoding="utf-8")
        self.memory.save_project(p)

    # ================================================================== project.*
    @op("project", "Create a new RMIM project (IR + memory). Optionally opens a fresh REAPER tab and writes tempo/meter.", high_level=True)
    def project_create(self, title: str, style: str = "dark_ambient", root: str = "D", mode: str = "phrygian", tempo: float = 60.0,
                       meter: int = 4, concept: str = "", style_params: Optional[dict[str, float]] = None, open_in_reaper: bool = False) -> dict:
        p = Project(title=title, style={style: 1.0}, style_params=style_params or {}, concept=concept,
                    tempo_map=TempoMap(points=[TempoPoint(beat=0, bpm=tempo)], time_sigs=[TimeSig(bar=1, num=meter, den=4)]))
        self.project = p
        self.memory.remember(p.id, "concept", "concept", concept or title)
        self.memory.remember(p.id, "style", "style", {"style": style, "params": style_params or {}})
        self.memory.remember(p.id, "scale", "home", {"root": root, "mode": mode})
        self._save()
        out = {"project_id": p.id, "title": title}
        if open_in_reaper:
            b = self._b()
            b.lua("new_project_tab")
            b.lua("set_tempo_map", points=[{"qn": 0, "bpm": tempo}], sigs=[{"qn": 0, "num": meter, "den": 4}])
            out["reaper"] = "new tab opened with tempo/meter"
        return out

    @op("project", "Load a stored project by id or title and make it current (memory context included).", high_level=True)
    def project_load(self, key: str) -> dict:
        p = self.memory.load_project(key)
        if not p:
            raise KeyError(f"no project '{key}'. Known: {self.memory.list_projects()[:20]}")
        self.project = p
        return {"project_id": p.id, "title": p.title, "context": self.memory.context_summary(p.id), "summary": self._summary(p)}

    @op("project", "List stored RMIM projects.")
    def project_list(self) -> list[dict]:
        return self.memory.list_projects()

    def _summary(self, p: Project) -> dict:
        return {"title": p.title, "version": p.version, "tempo": p.tempo_map.points[0].bpm, "meter": [p.tempo_map.time_sigs[0].num, p.tempo_map.time_sigs[0].den],
                "length_beats": p.length_beats(), "tracks": [{"id": t.id, "name": t.name, "role": t.role, "clips": len(t.clips),
                                                               "notes": sum(len(c.notes) for c in t.clips), "reaper_guid": t.reaper_guid,
                                                               "locked_clips": sum(c.locked for c in t.clips)} for t in p.tracks],
                "blocks": [{"id": b.id, "name": b.name, "function": b.function, "start": b.start, "end": b.end, "mode": b.mode,
                            "centre": b.tonal_center, "intensity": b.intensity} for b in p.blocks],
                "modulations": len(p.modulations), "history_entries": len(p.history)}

    @op("project", "Current project state: IR summary and (if connected) the REAPER project's real state.", high_level=True)
    def project_get_state(self, include_reaper: bool = True) -> dict:
        out = {"ir": self._summary(self.project) if self.project else None}
        if include_reaper and self.bridge is not None:
            try:
                out["reaper"] = self.bridge.lua("project_info")
                out["bridge"] = self.bridge.health()
            except Exception as e:  # noqa: BLE001
                out["reaper_error"] = str(e)
        return out

    @op("project", "Persist the IR project + memory; optionally save the REAPER project (gated by reaper-daemon allow_project_save).")
    def project_save(self, save_reaper: bool = False) -> dict:
        self._save()
        out = {"saved_ir": str(self.cfg.ws / "projects" / f"{self._p().id}.json")}
        if save_reaper:
            out["reaper"] = self._b().send("save_project", {}).get("data")
        return out

    @op("project", "Snapshot: write a copy of the REAPER project (.rpp) + IR version into backups.", needs_reaper=True)
    def project_snapshot(self, label: str = "") -> dict:
        path = str(self.cfg.ws / "backups" / f"{time.strftime('%Y%m%d-%H%M%S')}_{label or 'snapshot'}.rpp")
        r = self._b().lua("snapshot_copy", path=path)
        if self.project:
            self.memory.add_variant(self.project.id, "ir_snapshot", label or path, json.loads(self.project.to_json()))
        return r

    @op("project", "Restore the IR from a stored snapshot/variant id (REAPER .rpp snapshots are restored by opening the backup file).")
    def project_restore(self, variant_id: int) -> dict:
        payload = self.memory.get_variant(variant_id)
        if not payload:
            raise KeyError(variant_id)
        self.project = Project.model_validate(payload)
        self._save()
        return {"restored": self.project.id, "version": self.project.version}

    @op("project", "What this installation can really do right now (verified vs. not).", high_level=True)
    def project_get_capabilities(self) -> dict:
        from .registry import REGISTRY
        cats: dict[str, int] = {}
        for s in REGISTRY.values():
            cats[s.category] = cats.get(s.category, 0) + 1
        bridge = self.bridge.health() if self.bridge else {"connected": False, "reason": "not configured"}
        return {"version": __version__, "runtime": self.rmim_version(), "operations_by_category": cats, "bridge": bridge,
                "verified_on_this_machine": json.loads((Path(self.cfg.home) / "docs" / "verified_capabilities.json").read_text(encoding="utf-8"))
                if (Path(self.cfg.home) / "docs" / "verified_capabilities.json").exists() else "see docs/CAPABILITY_MATRIX.md",
                "workspace": str(self.cfg.ws)}

    @op("project", "Analyse the current project: form/dramaturgy, harmony, counterpoint quality, repetition.", high_level=True)
    def project_analyze(self) -> dict:
        from .compose.arrangement import arrangement_analysis
        return arrangement_analysis(self._p())

    @op("project", "Push the IR (tracks, clips, tempo, regions, volume automation) into REAPER and verify by reading notes back. new_tab=False updates the "
        "tracks of the previous push in the active tab (no copies; other tracks, FX, names and colours stay). Stops with USER_EDITED if RMIM "
        "clips were changed in REAPER, unless overwrite_edited=true. expected_rpp guards against the wrong tab. See `audibility` for silent tracks.",
        high_level=True, mutates_reaper=True)
    def project_push_to_reaper(self, new_tab: bool = True, instruments: Optional[dict[str, str]] = None, verify: bool = True,
                               overwrite_edited: bool = False, expected_rpp: Optional[str] = None) -> dict:
        from .reaper.sync import push_project
        from .compose import cubase_rules
        for name in (instruments or {}).values():self._require_vst3(name)
        rules = cubase_rules.apply_all(self._p()) if (self._p().harmony and self._p().blocks) else None  # RMIM standing rules
        if not rules:
            cubase_rules.split_clips_at_blocks(self._p())
        tx = self.tx.begin("push project to REAPER", snapshot=not new_tab, require_snapshot=not new_tab)
        res = self.tx.step("push_arrangement", lambda: push_project(self._b(), self._p(), new_tab=new_tab, instruments=instruments, verify=verify,
                                                                       region_prefix="RMIM: ", overwrite_edited=overwrite_edited, expected_rpp=expected_rpp),
                           lambda r: {"op": "undo_push", "args": {"undo": r["pushed"].pop("undo", None) or
                                                                 {"created": [t["guid"] for t in r["pushed"]["tracks"]]}}})
        self.tx.commit()
        self._save()
        out = {"transaction": tx.id, **res}
        if self._p().blocks:  # RMIM standing rule: arranger analog + colours in every pushed project
            from .reaper import arranger
            try:
                changed = [t["guid"] for t in res["pushed"]["tracks"]]
                if not new_tab and arranger.same_parts(self._b(), self._p()):  # keep the user's chain, track and item colours
                    out["arranger"] = {"unchanged": True}
                else:
                    out["arranger"] = arranger.setup(self._b(), self._p(), colorize=new_tab, sws_playlist=True)
                if not new_tab:
                    fresh = [t["guid"] for t in res["pushed"]["tracks"] if t.get("action") == "created"]
                    out["arranger"]["colors"] = arranger.colorize_project(self._b(), self._p(), only=fresh, only_items=changed)
            except Exception as e:  # noqa: BLE001 - the push itself succeeded; report, do not hide
                out["arranger"] = {"error": str(e)}
        if rules:
            out["cubase_rules"] = {"chords_track": rules["chords_track"], "clips_split": rules["clips_split"],
                                   "split_midi_at_bars": rules["arranger"]["split_midi_at_bars"],
                                   "chord_track_scales": [{"bars": [s["start_bar"][0], s["end_bar"][0]], "root": s["cubase_root"], "scale": s["cubase_scale"],
                                                           **({"check": s["note"]} if s["note"] else {})}
                                                          for s in rules["scale_plan"]]}
        return out

    # ================================================================== composition.*
    @op("composition", "Compose a complete multi-section piece (harmony, melody, counterpoint, bass, rhythm, transitions, modulations, automation) into the IR.",
        high_level=True)
    def composition_generate(self, title: str = "RMIM Piece", style: str = "dark_ambient", root: str = "D", mode: Optional[str] = None,
                             tempo: Optional[float] = None, meter: int = 4, bars: Optional[int] = None, sections: Optional[list[dict]] = None,
                             roles: Optional[list[str]] = None, seed: int = 1, style_params: Optional[dict[str, float]] = None,
                             use_timbre_profiles: bool = True, concept: str = "", melody: Optional[NoteList] = None,
                             style_blend: Optional[dict[str, float]] = None, reviewed_pairs: Optional[list[list[str]]] = None) -> dict:
        from .compose.arrangement import compose_piece, STYLE_ROLES
        required=roles or STYLE_ROLES.get(next(iter(style_blend)) if style_blend else style,["pad","lead","counter","bass"])
        records={x["key"]:x["value"] for x in self.memory.recall(self.project.id,"palette")} if self.project else {}
        if records:
            check=self.palette_status(required,reviewed_pairs)
            if not check["PALETTE_READY"]:raise ValueError(str(check))
            use_timbre_profiles=True
        timbres = self._timbres_by_role() if use_timbre_profiles and self.project else {}
        if records:timbres={r:records[r]["profile"] for r in required}
        p = compose_piece(title=title, style=style_blend or style, params=style_params, root=root, mode=mode, tempo=tempo, meter=meter,
                          sections=sections, bars=bars, roles=roles, seed=seed, melody=melody, timbres=timbres, concept=concept)
        self.project = p
        for role,profile in timbres.items():
            self.memory.remember(p.id,"timbre_profile",role,profile)
            if role in records:self.memory.remember(p.id,"palette",role,records[role])
        self.memory.remember(p.id, "concept", "concept", concept or title)
        self.memory.remember(p.id, "style", "style", {"style": style_blend or style, "params": style_params or {}, "seed": seed})
        for b in p.blocks:
            self.memory.remember(p.id, "harmony_decision", b.name, [h.symbol for h in b.harmony], reason=f"{b.function} in {b.mode}")
        self._save()
        return {"project_id": p.id, "PALETTE_READY":bool(records),"CUBASE_LOCK":True,"status":"MEASURED_IR" if records else "SKETCH_ONLY", "summary": self._summary(p), "modulations": [m.model_dump() for m in p.modulations]}

    def _timbres_by_role(self) -> dict:
        out = {}
        if not self.project:
            return out
        for f in self.memory.recall(self.project.id, "timbre_profile"):
            role = f["value"].get("role") or f["key"]
            out[role] = f["value"]
        return out

    @op("composition", "Create a CompositionBlock (section/phrase/motif) with tonal centre, mode, function and intensity.")
    def composition_create_block(self, name: str, start_bar: int, bars: int, function: str = "theme_a", root: Optional[str] = None,
                                 mode: Optional[str] = None, intensity: float = .5, level: Literal["composition", "section", "phrase", "motif"] = "section",
                                 parent: Optional[str] = None) -> dict:
        p = self._p()
        meter = p.tempo_map.time_sigs[0].num
        s = p.tempo_map.bar_to_beat(start_bar)
        b = CompositionBlock(name=name, function=function, start=s, end=s + bars * meter, tonal_center=to_pc(root) if root else None,
                             mode=mode, intensity=intensity, level=level, parent_id=p.block(parent).id if parent else None)
        p.blocks.append(b)
        p.markers.append(Marker(beat=b.start, end_beat=b.end, name=name))
        p.record("composition_create_block", name, [b.id])
        self._save()
        return b.model_dump()

    @op("composition", "Import a melody (notes or a .mid file) into a block; analyses modes with confidence when none is given.", high_level=True)
    def composition_import_melody(self, block: str, notes: Optional[NoteList] = None, midi_path: Optional[str] = None, track_index: int = 1,
                                  harmonize: bool = True, style: Optional[str] = None) -> dict:
        from .midi.smf import read_smf
        from .theory.analysis import analyze_melody
        p = self._p()
        b = p.block(block)
        if midi_path:
            data = read_smf(self.cfg.check_path(midi_path, must_exist=True))
            tr = data["tracks"][min(track_index, len(data["tracks"]) - 1)]
            notes = tr["notes"]
        ns = notes_from(notes or [])
        if not ns:
            raise ValueError("no notes")
        s0 = ns[0].start
        rel = [Note(n.pitch, n.start - s0, n.duration, n.velocity) for n in ns]
        meter = p.tempo_map.time_sigs[0].num
        an = analyze_melody(rel, meter)
        lead = next((t for t in p.tracks if t.role == "lead"), None) or Track(name="Lead", role="lead", order=len(p.tracks))
        if lead not in p.tracks:
            p.tracks.append(lead)
        clip = Clip(name=f"{b.name} melody (imported)", start=b.start, length=b.end - b.start, notes=[NoteEv(**n.as_dict()) for n in rel],
                    source="imported", block_id=b.id, locked=True)
        lead.clips.append(clip)
        b.melody_track_ids = [lead.id]
        if b.mode is None and an["modes"]:
            top = an["modes"][0]
            b.tonal_center, b.mode = top["root_pc"], top["mode"]
        out = {"analysis": an, "block": b.name, "clip": clip.id, "assigned_mode": [b.tonal_center, b.mode],
               "note": "imported melody is locked: generators will never overwrite it"}
        if harmonize:
            out["harmony"] = self.harmony_harmonize_melody(notes=_notes(rel), root=str(b.tonal_center), mode=b.mode,
                                                           style=style or list(p.style)[0] if p.style else "dark_ambient", variants=3)
        p.record("composition_import_melody", f"{len(rel)} notes into {b.name}", [clip.id])
        self._save()
        return out

    @op("composition", "Analyse material (notes or current block): modes with confidence, phrases, motifs, contour.")
    def composition_analyze(self, notes: Optional[NoteList] = None, block: Optional[str] = None, meter: int = 4) -> dict:
        from .theory.analysis import analyze_melody
        if notes is None and block:
            p = self._p()
            b = p.block(block)
            lead = next((t for t in p.tracks if t.id in b.melody_track_ids), None)
            notes = [dict(n.model_dump(), start=n.start) for c in (lead.clips if lead else []) if c.block_id == b.id for n in c.notes]
        return analyze_melody(notes_from(notes or []), meter)

    @op("composition", "Regenerate the generated (unlocked) parts of a block with a new seed / intensity / mode; user parts are kept.",
        high_level=True)
    def composition_develop_block(self, block: str, seed: int = 2, intensity: Optional[float] = None, mode: Optional[str] = None,
                                  root: Optional[str] = None) -> dict:
        from .compose.arrangement import compose_piece
        p = self._p()
        b = p.block(block)
        meter = p.tempo_map.time_sigs[0].num
        sec = {"name": b.name, "function": b.function, "bars": int((b.end - b.start) / meter), "intensity": b.intensity if intensity is None else intensity,
               "mode": mode or b.mode, "root": root if root is not None else b.tonal_center}
        style = list(p.style)[0] if p.style else "dark_ambient"
        sub = compose_piece(title="tmp", style=style, root=sec["root"] if sec["root"] is not None else "D", mode=sec["mode"],
                            tempo=p.tempo_map.points[0].bpm, meter=meter, sections=[sec], seed=seed, transitions=False)
        replaced, kept, added = [], [], 0
        for t in p.tracks:
            new_t = next((x for x in sub.tracks if x.role == t.role), None)
            for c in list(t.clips):
                if c.block_id != b.id:
                    # an imported part spans the whole song: it is the user's music in this block too
                    if c.locked and any(b.start - 1e-6 <= c.start + n.start < b.end - 1e-6 for n in c.notes):
                        kept.append(c.id)
                    continue
                if c.locked or c.source != "generated":
                    kept.append(c.id)
                    continue
                t.clips.remove(c)
                replaced.append(c.id)
            if new_t:
                for c in new_t.clips:
                    if any(k for k in kept if any(cc.id == k for cc in t.clips)):
                        continue
                    t.clips.append(c.model_copy(update={"start": b.start, "block_id": b.id}))
                    added += 1
        if kept and not replaced and not added:  # nothing was generated: the harmony of the user's parts stays as well
            return {"replaced_clips": [], "kept_user_clips": kept, "harmony": [h.symbol for h in b.harmony],
                    "note": "every part of this section is yours, nothing was changed; edit it with midi_read_track and midi_write_track"}
        b.intensity = sec["intensity"]
        b.mode = sec["mode"]
        sb = sub.blocks[0]
        b.tonal_center = sb.tonal_center
        b.harmony = [h.model_copy(update={"start": h.start + b.start}) for h in sb.harmony]
        # the project-wide lists feed the chords track, the scale plan and the export: keep them in step with the block
        p.harmony = sorted([h for h in p.harmony if not b.start - 1e-6 <= h.start < b.end - 1e-6] + b.harmony, key=lambda h: h.start)
        p.scales = sorted([x for x in p.scales if not b.start - 1e-6 <= x.start < b.end - 1e-6] +
                          [x.model_copy(update={"start": x.start + b.start, "end": x.end + b.start}) for x in sub.scales], key=lambda x: x.start)
        p.record("composition_develop_block", f"regenerated {b.name}", replaced, reason=f"seed={seed}")
        self.memory.remember(p.id, "change", f"develop:{b.name}", {"seed": seed, "replaced": replaced, "kept_user": kept})
        self._save()
        return {"replaced_clips": replaced, "kept_user_clips": kept, "harmony": [h.symbol for h in b.harmony]}

    @op("composition", "Validate musical quality: ranges, counterpoint metrics, voice-leading, dissonance per block.")
    def composition_validate(self) -> dict:
        from .compose.counterpoint import check_counterpoint
        from .compose.harmony import analyze_voice_leading
        p = self._p()
        out = []
        for b in p.blocks:
            lead = [n for t in p.tracks if t.role == "lead" for c in t.clips if c.block_id == b.id for n in c.notes]
            cp = [n for t in p.tracks if t.role == "counter" for c in t.clips if c.block_id == b.id for n in c.notes]
            res = {"block": b.name}
            if lead and cp:
                res["counterpoint"] = check_counterpoint([n.model_dump() for n in lead], [n.model_dump() for n in cp], b.meter[0], True)
            if b.harmony:
                res["voice_leading"] = analyze_voice_leading([h.voicing for h in b.harmony if h.voicing], True)
            rng = [n.pitch for t in p.tracks for c in t.clips if c.block_id == b.id and t.role not in ("rhythm",) for n in c.notes]
            if rng:
                res["range"] = [min(rng), max(rng)]
            out.append(res)
        return {"blocks": out, "level": Level.MUSICAL_VALIDATION_COMPLETED.value}

    @op("composition", "Generate and store alternative versions (harmony / melody) of a block as A/B variants in project memory.")
    def composition_generate_variants(self, block: str, family: Literal["harmony", "melody"] = "harmony", count: int = 3, seed: int = 10) -> dict:
        p = self._p()
        b = p.block(block)
        style = list(p.style)[0] if p.style else "dark_ambient"
        out = []
        if family == "harmony":
            lead = [dict(n.model_dump(), start=n.start) for t in p.tracks if t.role == "lead" for c in t.clips if c.block_id == b.id for n in c.notes]
            from .compose.harmony import harmonize
            r = harmonize(lead, b.tonal_center or 0, b.mode or "natural_minor", meter=b.meter[0], style=style, variants=count, seed=seed,
                          length_beats=b.end - b.start)
            if b.harmony:
                self.memory.add_variant(p.id, f"harmony:{b.name}", "original", [h.model_dump() for h in b.harmony], original=True, activate=True)
            for v in r["variants"]:
                vid = self.memory.add_variant(p.id, f"harmony:{b.name}", f"variant {v['variant']}", v)
                out.append({"variant_id": vid, "chords": [c["symbol"] for c in v["chords"]], "score": v["score"]})
        else:
            from .compose.melody import generate_melody
            sc = Scale(b.tonal_center or 0, b.mode or "natural_minor")
            for k in range(count):
                m = generate_melody(sc, bars=int((b.end - b.start) / b.meter[0]), meter=b.meter[0], style=style, seed=seed + k)
                vid = self.memory.add_variant(p.id, f"melody:{b.name}", f"seed {seed + k}", m)
                out.append({"variant_id": vid, "notes": len(m["notes"]), "seed": seed + k})
        return {"family": family, "block": b.name, "variants": out}

    @op("composition", "Activate a stored variant (harmony/melody) in the IR; the original is preserved.")
    def composition_switch_variant(self, variant_id: int) -> dict:
        p = self._p()
        payload = self.memory.get_variant(variant_id)
        fam = next((v["family"] for v in self.memory.list_variants(p.id) if v["id"] == variant_id), None)
        if fam is None:
            raise KeyError(variant_id)
        kind, bname = fam.split(":", 1)
        b = p.block(bname)
        if kind == "harmony":
            from .ir.model import ChordEv
            chords = payload["chords"] if isinstance(payload, dict) else payload
            b.harmony = [ChordEv(start=b.start + c["start"] if c["start"] < b.start else c["start"], duration=c["duration"], symbol=c["symbol"],
                                 root_pc=c.get("root", c.get("root_pc", 0)), quality=c["quality"], bass_pc=c.get("bass", c.get("bass_pc")),
                                 roman=c.get("roman"), function=c.get("function"), voicing=c.get("voicing", [])) for c in chords]
            gt = next((t for t in p.tracks if t.role == "harmony_guide"), None)
            if gt:
                for c in [c for c in gt.clips if c.block_id == b.id]:
                    c.notes = [NoteEv(pitch=v, start=h.start - b.start, duration=h.duration, velocity=70) for h in b.harmony for v in h.voicing]
        else:
            lead = next((t for t in p.tracks if t.role == "lead"), None)
            if lead:
                for c in lead.clips:
                    if c.block_id == b.id and not c.locked:
                        c.notes = [NoteEv(**n) for n in payload["notes"]]
        self.memory.activate_variant(p.id, fam, variant_id)
        p.record("variant_switch", f"{fam} -> {variant_id}", [b.id])
        self._save()
        return {"activated": variant_id, "family": fam}

    # ================================================================== harmony.*
    @op("harmony", "Detect scale/mode candidates with confidence (metric accents, durations, phrase endings).", high_level=True)
    def harmony_detect_scale(self, notes: NoteList, meter: int = 4, top: int = 5) -> list[dict]:
        from .theory.analysis import detect_modes
        return [h.as_dict() for h in detect_modes(notes_from(notes), meter, top)]

    @op("harmony", "Identify chords in polyphonic notes (per onset window) with roman numerals and functions.")
    def harmony_analyze(self, notes: NoteList, root: Optional[str] = None, mode: Optional[str] = None, window_beats: float = 1.0) -> dict:
        from .theory.analysis import detect_modes
        from .theory.core import harmonic_function, identify_chord, roman_numeral
        ns = notes_from(notes)
        if not ns:
            return {"chords": []}
        sc = Scale(to_pc(root), mode) if root is not None and mode else detect_modes(ns, top=1)[0].scale
        end = max(n.end for n in ns)
        out, t = [], 0.0
        while t < end:
            seg = [n for n in ns if n.start < t + window_beats and n.end > t]
            if seg:
                bass = min(seg, key=lambda n: n.pitch).pitch
                ch = identify_chord({n.pitch % 12 for n in seg}, bass % 12)
                if ch and (not out or out[-1]["symbol"] != ch.symbol()):
                    out.append({"start": t, "symbol": ch.symbol(), "roman": roman_numeral(ch, sc), "function": harmonic_function(ch, sc)})
            t += window_beats
        return {"scale": sc.name(), "chords": out}

    @op("harmony", "Suggest next chords after a progression in a mode/style.")
    def harmony_suggest(self, chords: list[str], root: str, mode: str, style: str = "dark_ambient", top: int = 6) -> list[dict]:
        from .compose.harmony import suggest_next
        return suggest_next(chords, root, mode, style, top)

    @op("harmony", "Generate chord progressions (several variants) for a mode/style/length.", high_level=True)
    def harmony_generate_progression(self, root: str, mode: str, bars: int = 8, style: str = "dark_ambient", meter: int = 4,
                                     beats_per_chord: Optional[float] = None, count: int = 3, seed: int = 0, pedal: bool = False,
                                     complexity: float = .5) -> dict:
        from .compose.harmony import generate_progression
        return generate_progression(root, mode, bars, meter=meter, style=style, seed=seed, beats_per_chord=beats_per_chord,
                                    complexity=complexity, pedal=pedal, count=count)

    @op("harmony", "Harmonise a melody: ranked distinct variants with voicings, roman numerals, borrowed chords and melody-fit scores.",
        high_level=True)
    def harmony_harmonize_melody(self, notes: NoteList, root: Optional[str] = None, mode: Optional[str] = None, style: str = "dark_ambient",
                                 meter: int = 4, beats_per_chord: Optional[float] = None, variants: int = 3, seed: int = 0,
                                 borrow: bool = True, complexity: float = .5, fixed: Optional[dict[int, str]] = None) -> dict:
        from .compose.harmony import harmonize
        return harmonize(notes, to_pc(root) if root is not None else None, mode, meter=meter, beats_per_chord=beats_per_chord, style=style,
                         variants=variants, seed=seed, borrow=borrow, complexity=complexity, fixed=fixed)

    @op("harmony", "Voice-leading analysis of voicings (parallels, crossings, leaps, motion, common tones).")
    def harmony_analyze_voice_leading(self, voicings: list[list[int]], allow_parallels: bool = False) -> dict:
        from .compose.harmony import analyze_voice_leading
        return analyze_voice_leading(voicings, allow_parallels)

    @op("harmony", "Plan a modulation (pivot, common-tone pedal, modal degree substitution, chromatic voice-leading, mediant).", high_level=True)
    def harmony_generate_modulation(self, from_root: str, from_mode: str, to_root: str, to_mode: str, bars: int = 2, meter: int = 4,
                                    style: str = "dark_ambient") -> dict:
        from .compose.harmony import plan_modulation
        return plan_modulation(from_root, from_mode, to_root, to_mode, meter=meter, bars=bars, style=style)

    @op("harmony", "Register a user-defined mode (any number of steps).")
    def harmony_register_mode(self, name: str, intervals: list[int]) -> dict:
        from .theory.core import register_mode
        return {"registered": register_mode(name, intervals)}

    # ================================================================== melody / counterpoint / bass / seq
    @op("melody", "Generate a phrase-planned motivic melody (seeded, register/chord/timbre aware).", high_level=True)
    def melody_generate(self, root: str, mode: str, bars: int = 8, meter: int = 4, style: str = "dark_ambient", seed: int = 0,
                        pitch_range: Optional[list[int]] = None, chords: Optional[list[dict]] = None, motif: Optional[NoteList] = None,
                        timbre_profile: Optional[dict] = None) -> dict:
        from .compose.melody import generate_melody
        tcs = [TimedChord(parse_chord(c["symbol"]), c["start"], c["duration"]) for c in chords] if chords else None
        return generate_melody(Scale(to_pc(root), mode), bars=bars, meter=meter, style=style, seed=seed,
                               register=tuple(pitch_range) if pitch_range else None, chords=tcs, motif=motif, timbre=timbre_profile)

    @op("melody", "Develop a motif: inversion, retrograde, augmentation, diminution, sequence, interval expand/contract, rhythmic transforms, extension, truncation, question-answer.",
        high_level=True)
    def melody_develop_motif(self, notes: NoteList, root: str, mode: str, operation: str, steps: int = -1, repeats: int = 2, factor: float = 2.0,
                             beats: float = 4.0, seed: int = 0) -> dict:
        from .compose.melody import develop
        res = develop(notes, Scale(to_pc(root), mode), operation, steps=steps, repeats=repeats, factor=factor, beats=beats, seed=seed)
        return {"operation": operation, "notes": _notes(res)}

    @op("melody", "Variations of a melody: alternative endings + a set of developments for comparison.")
    def melody_generate_variation(self, notes: NoteList, root: str, mode: str, count: int = 3) -> dict:
        from .compose.melody import alternative_endings, develop
        sc = Scale(to_pc(root), mode)
        return {"endings": alternative_endings(notes_from(notes), sc, count),
                "developments": {op_: _notes(develop(notes, sc, op_)) for op_ in ("inversion", "interval_expand", "rhythm_dotted")[:count]}}

    @op("counterpoint", "Generate counterpoint variants (roles: atmospheric_slow, active, ostinato, pedal, imitation, canon, rhythmic_independent).",
        high_level=True)
    def counterpoint_generate(self, melody: NoteList, root: str, mode: str, role: str = "atmospheric_slow", position: Literal["below", "above"] = "below",
                              style: str = "dark_ambient", chords: Optional[list[dict]] = None, meter: int = 4, variants: int = 3, seed: int = 0,
                              tempo_bpm: float = 80.0, melody_timbre: Optional[dict] = None, counter_timbre: Optional[dict] = None,
                              pitch_range: Optional[list[int]] = None) -> dict:
        from .compose.counterpoint import generate_counterpoint
        tcs = [TimedChord(parse_chord(c["symbol"]), c["start"], c["duration"]) for c in chords] if chords else None
        return generate_counterpoint(melody, Scale(to_pc(root), mode), chords=tcs, meter=meter, style=style, role=role, position=position,
                                     variants=variants, seed=seed, melody_timbre=melody_timbre, counter_timbre=counter_timbre, tempo_bpm=tempo_bpm,
                                     register=tuple(pitch_range) if pitch_range else None)

    @op("counterpoint", "Timbre-aware counterpoint: uses stored TimbreProfiles of the melody and counter instruments (attack, release, spectral overlap).",
        high_level=True)
    def counterpoint_generate_timbre_aware(self, melody: NoteList, root: str, mode: str, melody_role: str = "lead", counter_role: str = "counter",
                                           role: str = "atmospheric_slow", position: Literal["below", "above"] = "below", style: str = "dark_ambient",
                                           tempo_bpm: float = 80.0, variants: int = 3, seed: int = 0) -> dict:
        t = self._timbres_by_role()
        if counter_role not in t:
            raise ValueError(f"no TimbreProfile for role '{counter_role}': run sound_design_analyze_timbre first (no profile is invented)")
        res = self.counterpoint_generate(melody, root, mode, role, position, style, None, 4, variants, seed, tempo_bpm, t.get(melody_role), t[counter_role])
        res["timbre_profiles_used"] = {"melody": bool(t.get(melody_role)), "counter": True}
        return res

    @op("counterpoint", "Check two lines: motion types, parallels, crossings, strong-beat dissonance, rhythmic independence.")
    def counterpoint_check(self, upper: NoteList, lower: NoteList, meter: int = 4, allow_parallels: bool = False) -> dict:
        from .compose.counterpoint import check_counterpoint
        return check_counterpoint(upper, lower, meter, allow_parallels)

    @op("bassline", "Bass part from chords (pedal, root, root_fifth, ostinato, arpeggiated, berlin_sequence, synthwave, modal_walk, drone).",
        high_level=True, name="bassline_generate")
    def bassline_generate(self, chords: list[dict], root: str, mode: str, kind: str = "root", meter: int = 4, seed: int = 0,
                          pitch_range: Optional[list[int]] = None, timbre_profile: Optional[dict] = None, tempo_bpm: float = 90) -> dict:
        from .compose.parts import generate_bass
        tcs = [TimedChord(parse_chord(c["symbol"]), c["start"], c["duration"]) for c in chords]
        ns = generate_bass(tcs, Scale(to_pc(root), mode), kind=kind, meter=meter, seed=seed, register=tuple(pitch_range) if pitch_range else (28, 50),
                           timbre=timbre_profile, tempo_bpm=tempo_bpm)
        return {"kind": kind, "notes": _notes(ns)}

    @op("sequencer", "Step sequencer (probability, ratchets, octave jumps, accents, direction, gradual mutation).", high_level=True,
        name="sequence_generate")
    def sequence_generate(self, root: str, mode: str, bars: int = 4, steps: int = 16, rate: float = .25, seed: int = 0,
                          pattern: Optional[list[Optional[int]]] = None, probability: float = 1.0, gate: float = .7, mutation: float = 0.0,
                          ratchet_prob: float = 0.0, octave_jump_prob: float = 0.0, direction: str = "forward", accents: Optional[list[int]] = None,
                          octave_base: int = 48, meter: int = 4) -> dict:
        from .compose.parts import sequence
        return sequence(Scale(to_pc(root), mode), steps=steps, rate=rate, bars=bars, meter=meter, seed=seed, pattern=pattern, octave_base=octave_base,
                        probability=probability, gate=gate, accents=accents, ratchet_prob=ratchet_prob, octave_jump_prob=octave_jump_prob,
                        direction=direction, mutation=mutation)

    @op("sequencer", "Polymetric sequence layers (different step counts phasing).", name="sequence_polymetric")
    def sequence_polymetric(self, root: str, mode: str, layers: list[dict], bars: int = 8, seed: int = 0) -> dict:
        from .compose.parts import polymetric_sequence
        return polymetric_sequence(Scale(to_pc(root), mode), layers, bars=bars, seed=seed)

    @op("sequencer", "Arpeggiator over chords (up/down/updown/random/order, octaves, gate, ratchets, accents).", name="arpeggio_generate")
    def arpeggio_generate(self, chords: list[dict], rate: float = .25, direction: str = "up", octaves: int = 1, gate: float = .8,
                          ratchet_prob: float = 0.0, seed: int = 0, pitch_range: Optional[list[int]] = None) -> dict:
        from .compose.harmony import voice_progression
        from .compose.parts import arpeggiate
        tcs = [TimedChord(parse_chord(c["symbol"]), c["start"], c["duration"], c.get("voicing") or []) for c in chords]
        if not all(t.voicing for t in tcs):
            voice_progression(tcs)
        return {"notes": _notes(arpeggiate(tcs, rate=rate, direction=direction, octaves=octaves, gate=gate, ratchet_prob=ratchet_prob, seed=seed,
                                           register=tuple(pitch_range) if pitch_range else (55, 84)))}

    @op("sequencer", "Euclidean rhythm pattern (pulses over steps with rotation).", name="rhythm_euclidean")
    def rhythm_euclidean(self, pulses: int, steps: int, rotate: int = 0) -> dict:
        from .compose.parts import euclid
        return {"pattern": euclid(pulses, steps, rotate)}

    # ================================================================== rhythm.*
    @op("rhythm", "Rhythm part (ritual, four_floor, halftime, cinematic, march, sequencer, polyrhythm, euclidean, sparse) with swing, humanize, ghost notes, fills.",
        high_level=True)
    def rhythm_generate(self, kind: str = "ritual", bars: int = 4, meter: int = 4, seed: int = 0, density: float = .5, swing: float = 0.0,
                        humanize: float = .3, drum_map: Optional[dict[str, int]] = None, fill_last_bar: bool = True,
                        accent_pattern: Optional[list[int]] = None, timbre_profile: Optional[dict] = None, tempo_bpm: float = 90) -> dict:
        from .compose.parts import generate_rhythm
        return generate_rhythm(bars=bars, meter=meter, kind=kind, seed=seed, drum_map=drum_map, density=density, swing=swing, humanize=humanize,
                               fill_last_bar=fill_last_bar, accent_pattern=accent_pattern, timbre=timbre_profile, tempo_bpm=tempo_bpm)

    @op("rhythm", "Rhythm using the stored drum TimbreProfile and the discovered drum map of the loaded kit (never assumes GM).")
    def rhythm_generate_timbre_aware(self, kind: str = "ritual", bars: int = 4, role: str = "rhythm", seed: int = 0, density: float = .5,
                                     tempo_bpm: float = 90) -> dict:
        t = self._timbres_by_role().get(role)
        dm = None
        if self.project:
            f = self.memory.recall(self.project.id, "note", f"drum_map:{role}")
            dm = f[-1]["value"] if f else None
        res = self.rhythm_generate(kind, bars, 4, seed, density, 0.0, .3, dm, True, None, t, tempo_bpm)
        res["timbre_profile_used"] = bool(t)
        res["drum_map_source"] = "discovered" if dm else "General MIDI assumption (run rhythm_analyze_drum_mapping)"
        return res

    @op("rhythm", "Discover the real note map of a loaded drum instrument (reaper-daemon discover_drum_map) and store it.", needs_reaper=True)
    def rhythm_analyze_drum_mapping(self, track_guid: str, role: str = "rhythm") -> dict:
        r = self._b().send("discover_drum_map", {"target_track_guid": track_guid}, timeout_s=180)
        data = r.get("data", {})
        if self.project:
            self.memory.remember(self.project.id, "note", f"drum_map_raw:{role}", data)
        return data

    @op("rhythm", "Variation of a drum part: density change, accent shift, ghost notes, humanize.")
    def rhythm_create_variation(self, notes: NoteList, density: float = 1.0, shift_accents: int = 0, humanize: float = .3, seed: int = 0) -> dict:
        import random
        from .compose.parts import apply_groove
        rng = random.Random(seed)
        ns = notes_from(notes)
        out = [n for n in ns if density >= 1 or rng.random() < density or n.velocity >= 100]
        if density > 1:
            extra = [Note(n.pitch, n.start + .25, n.duration, max(20, n.velocity // 3), n.channel) for n in ns if rng.random() < density - 1]
            out += extra
        if shift_accents:
            for n in out:
                if n.velocity >= 95:
                    n.start += .25 * shift_accents
        return {"notes": _notes(apply_groove(sorted(out, key=lambda n: n.start), humanize=humanize, seed=seed))}

    @op("rhythm", "Fill-in for transitions.")
    def rhythm_generate_fill(self, length_beats: float = 2.0, kind: str = "cinematic", seed: int = 0, drum_map: Optional[dict[str, int]] = None) -> dict:
        import random
        from .compose.parts import GM_DRUMS, generate_fill
        dm = {**GM_DRUMS, **(drum_map or {})}
        return {"notes": _notes(generate_fill(0.0, length_beats, dm, random.Random(seed), kind))}
