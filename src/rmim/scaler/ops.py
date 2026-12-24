"""MCP operations of the Scaler Intelligence Engine (registry convention of RMIM).

Generators never touch Scaler: they return a plan (PLAN_ONLY) with a plan_id, a preview MIDI file and scores. Only operations with
`confirm` write, and they report VERIFIED_IN_SCALER solely after Scaler's own export was compared note by note."""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from pathlib import Path
from typing import Literal, Optional

from ..compose.harmony import suggest_next
from ..registry import op
from ..theory.core import Note, Scale, TimedChord, notes_from, parse_chord, pc
from . import capabilities as caps
from . import counterpoint as cpt
from . import listening
from . import material as mt
from . import midi_io, modulation, planning, quality, to_cubase, voicing
from .adapter import SOUNDS, MidiPlayer, NotAvailable, ScalerAdapter, ScalerError
from .session import Conflict, Session
from .task import ROLE_NAMES, ROLES, ScalerTask, Status, parse_prompt

Mode = Literal["SCALER_FIRST", "SCALER_ASSISTED", "RMIM_FIRST"]
LIVE = "scaler"
LISTEN = True  # after a verified change also measure in Scaler's own audio whether every voice is heard
_TIMBRE_ALIASES = {"harmony": ("pad",), "pad_voices": ("pad",), "melody": ("lead",), "choir_upper": ("choir",), "choir_lower": ("choir",), "counterpoint1": ("counterpoint",), "counterpoint2": ("counterpoint",),
                   "sequence1": ("sequence",), "sequence2": ("sequence",), "arpeggio": ("sequence",), "transition": ("texture",)}


class ScalerOps:
    """Mixin of the RMIM service."""

    # ---------------------------------------------------------------- internals
    def _sie(self) -> dict:
        if not hasattr(self, "_sie_state"):
            self._sie_state = {"session": None, "mode": None, "plans": {}}
        return self._sie_state

    def _sie_dir(self, *parts: str) -> Path:
        p = self.cfg.ws.joinpath("scaler", *parts)
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _sie_session(self) -> Session:
        s = self._sie()["session"]
        if s is None:
            raise NotAvailable("not connected to Scaler; call scaler_connect")
        return s

    def _sie_plan(self, plan_id: str) -> dict:
        plans = self._sie()["plans"]
        if plan_id not in plans:
            f = self._sie_dir("plans") / f"{Path(plan_id).name}.json"
            if not f.exists():
                raise KeyError(f"no plan '{plan_id}'; known in this session: {list(plans)[-8:]}")
            d = json.loads(f.read_text(encoding="utf-8"))
            plans[plan_id] = {"id": plan_id, "kind": d["kind"], "bpm": d["bpm"], "chords": [_chord(c) for c in d["chords"]], "tracks": {k: notes_from(v) for k, v in d["tracks"].items()},
                              "variants": d.get("variants", []), "base_version": d.get("base_version"), "extra": d.get("extra", {})}
        return plans[plan_id]

    def _sie_store(self, kind: str, chords, tracks, bpm: float, *, variants=(), base_version=None, extra=None) -> dict:
        pid = f"{kind}_{time.strftime('%H%M%S')}_{uuid.uuid4().hex[:4]}"
        folder = self._sie_dir("plans")
        plan = {"id": pid, "kind": kind, "bpm": bpm, "chords": [TimedChord(c.chord, c.start, c.duration, tuple(c.voicing)) for c in chords or []], "tracks": {k: v for k, v in (tracks or {}).items() if v}, "variants": list(variants), "base_version": base_version, "extra": extra or {}}
        self._sie()["plans"][pid] = plan
        (folder / f"{pid}.json").write_text(json.dumps({"kind": kind, "bpm": bpm, "chords": [_chord_dict(c) for c in plan["chords"]], "tracks": {k: [n.as_dict() for n in v] for k, v in plan["tracks"].items()},
                                                        "variants": plan["variants"], "base_version": base_version, "extra": plan["extra"]}, ensure_ascii=False), encoding="utf-8")
        content = {**({"Harmony Main": [Note(p, c.start, c.duration, 72) for c in plan["chords"] for p in c.voicing]} if plan["chords"] else {}),
                   **{ROLE_NAMES.get(k, k): v for k, v in plan["tracks"].items() if k != "harmony"}}
        files = {}
        if content:
            files["preview_midi"] = str(midi_io.write_midi(folder / f"{pid}.mid", content, bpm))
        for v in plan["variants"]:
            if v.get("chords"):
                files[f"variant_{v['id']}"] = str(midi_io.write_midi(folder / f"{pid}_{v['id']}.mid", {"Harmony": [Note(p, c["start"], c["duration"], 72) for c in v["chords"] for p in c["voicing"]]}, bpm))
        return {"status": Status.PLAN_ONLY.value, "plan_id": pid, "files": files}

    def _sie_task(self, prompt: str = "", task: Optional[ScalerTask] = None, **over) -> ScalerTask:
        if task is not None:
            return task.model_copy(update={k: v for k, v in over.items() if v is not None}) if over else task
        return parse_prompt(prompt or "", **{k: v for k, v in over.items() if v is not None})

    def _sie_material(self, source: str, fresh: bool = True) -> dict:
        """`scaler` = read Scaler now; anything else = a plan_id."""
        if source == LIVE:
            s = self._sie_session()
            v = s.snapshot("read for planning") if fresh or not s.last else s.last
            tracks = {t["name"] or f"track {i}": mt.tidy(n) for i, (t, n) in enumerate(zip(v.tracks, v.notes)) if i and n}
            return {"chords": midi_io.chords_from_notes(v.notes[0]), "tracks": tracks, "bpm": v.tempo or 120.0, "base_version": v.id, "version": v, "centres": None}
        p = self._sie_plan(source)
        return {"chords": p["chords"], "tracks": {k: v for k, v in p["tracks"].items() if k != "harmony"}, "bpm": p["bpm"], "base_version": p["base_version"], "version": None, "centres": p["extra"].get("centres")}

    def _sie_context(self, source: str, prompt: str, task: Optional[ScalerTask], **over):
        m = self._sie_material(source)
        t = self._sie_task(prompt, task, **over).model_copy(update={"bpm": m["bpm"]})
        return m, mt.as_plan(t, m["chords"], m["tracks"], m["centres"] or (None if task or _names_key(prompt) else mt.centre_map(_all(m), max(1, round(m["chords"][-1].end / 4)) if m["chords"] else 1)))

    def _sie_timbres(self, given: Optional[dict[str, dict]]) -> dict[str, dict]:
        """Measured profiles only: those passed in, else those RMIM measured for the open project. Nothing is guessed here."""
        known = {**self._timbres_by_role(), **(given or {})}
        out = {}
        for role in ROLES:
            for name in (role, *_TIMBRE_ALIASES.get(role, ())):
                if (known.get(name) or {}).get("attack_s") is not None:
                    out[role] = known[name]
                    break
        return out

    @staticmethod
    def _sie_pick(tracks: dict, name: Optional[str], what: str) -> tuple[str, list[Note]]:
        if name:
            for k, v in tracks.items():
                if name.lower() in (k.lower(), ROLE_NAMES.get(k, k).lower(), k.lower().removeprefix("sie ")):
                    return k, v
            plain = lambda x: re.sub(r"( \d+)?$", "", ROLE_NAMES.get(x, x).lower().removeprefix("sie "))
            again = [k for k in tracks if plain(k) == plain(name)]  # "Lead Melody" = the newest take "SIE Lead Melody 2"
            if again:
                return again[-1], tracks[again[-1]]
            raise KeyError(f"no track '{name}'; there are: {list(tracks)}")
        for want in ("melody", "lead"):
            for k, v in tracks.items():
                if want in k.lower():
                    return k, v
        mono = [(k, v) for k, v in tracks.items() if v and mt._poly(v) == 1]
        if not mono:
            raise ValueError(f"no single-voice track to use as {what}; name one of {list(tracks)}")
        return max(mono, key=lambda x: sum(n.pitch for n in x[1]) / len(x[1]))

    # ---------------------------------------------------------------- session
    @op("scaler", "Connect to an ALREADY OPEN Scaler 3 (plug-in window in Cubase 16, or standalone). Reads only. SCALER_FIRST works inside Scaler, SCALER_ASSISTED prepares and checks while the user acts, "
        "RMIM_FIRST only plans. Allowed while Cubase is open; the CUBASE_LOCK of REAPER workflows is not affected.")
    def scaler_connect(self, mode: Mode = "SCALER_FIRST", pid: Optional[int] = None, hwnd: Optional[int] = None, midi_port: str = "MusicAI Keys") -> dict:
        st = self._sie()
        if mode == "RMIM_FIRST":
            st.update(mode=mode, session=None)
            return {"connected": False, "mode": mode, "note": "plans and MIDI files only; nothing is read from or written to Scaler"}
        if st["session"] is not None:
            st["session"].adapter.detach()
            st["session"] = None
        a = self._sie_adapter()
        try:
            t = a.attach(pid, hwnd)
        except ScalerError:
            a.detach()
            raise
        stamp, name, k = time.strftime("%Y%m%d_%H%M%S"), "", 1
        while not name or (self._sie_dir("sessions") / name).exists():  # two connections within one second keep their versions apart
            name, k = stamp if k == 1 else f"{stamp}_{k}", k + 1
        st.update(session=Session(a, self._sie_dir("sessions", name), midi_port), mode=mode)
        return {"connected": True, "mode": mode, "instance": {k: t[k] for k in ("process", "pid", "hwnd", "title")}, "host": self._sie_host(), "scaler_version": _file_version(t.get("file")) if t["standalone"] else None,
                "ui": a.state(), "midi_port": midi_port, "CUBASE_LOCK": {"this_session": False, "reaper_first_and_other_workflows": "unchanged"}, "earlier_sessions": self._sie_sessions(), "next": "scaler_get_state"}

    def _sie_adapter(self) -> ScalerAdapter:
        from ..cubase_live import DEFAULT_PYTHON
        py = self.cfg.cubase_bridge_python or os.environ.get("RMIM_CUBASE_BRIDGE_PYTHON") or DEFAULT_PYTHON
        return ScalerAdapter(player=MidiPlayer(py))

    def _sie_host(self) -> str:
        t = self._sie_session().adapter.target
        return "standalone" if t["standalone"] else t["process"]

    @op("scaler", "End the Scaler session. Scaler and Cubase stay open; versions, backups and plans are kept in the workspace.")
    def scaler_disconnect(self) -> dict:
        s = self._sie()["session"]
        if s:
            s.adapter.detach()
        self._sie().update(session=None, mode=None)
        return {"connected": False, "kept_in": str(self._sie_dir("sessions"))}

    @op("scaler", "Connection, open Scaler instances, known versions and plans.")
    def scaler_status(self) -> dict:
        st = self._sie()
        s: Session | None = st["session"]
        out: dict = {"mode": st["mode"], "connected": s is not None, "plans": list(st["plans"])[-10:]}
        a = s.adapter if s else self._sie_adapter()
        try:
            found = a.instances()
            out["instances"] = [{k: i[k] for k in ("process", "pid", "hwnd", "title", "iconic")} for i in found["instances"]]
            out["windows_waiting_for_the_user"] = [b["title"] for b in found.get("blocked", [])]
            if s:
                out.update(host=self._sie_host(), alive=bool(a.w.call("alive")["alive"]), versions=[{"version": v.id, "label": v.label, "origin": v.origin, "time": v.time} for v in s.versions], tracks_created_by_sie=s.created)
        except ScalerError as e:
            out["problem"] = str(e)
        finally:
            if not s:
                a.detach()
        return out

    @op("scaler", "Scaler Capability Matrix: what was really proved, reading and writing apart, for the connected host.")
    def scaler_capabilities(self) -> dict:
        return caps.matrix(self.cfg.ws, self._sie_host() if self._sie()["session"] else None)

    @op("scaler", "Read Scaler now: chords of the Main Track and the notes of every track, through Scaler's own MIDI export. Stored as a version.")
    def scaler_get_state(self, include_notes: bool = False) -> dict:
        s = self._sie_session()
        before = s.last
        v = s.snapshot("read")
        out = {**v.brief(), "changed_since_last_read": bool(before and before.fingerprint != v.fingerprint), "chords": [_chord_dict(c) for c in midi_io.chords_from_notes(v.notes[0])]}
        if include_notes:
            out["notes"] = {t["name"]: [n.as_dict() for n in ns] for t, ns in zip(v.tracks[1:], v.notes[1:])}
        self._sie_record("main_track_chords", "read", caps.NATIVE)
        return out

    @op("scaler", "Read Scaler again and compare with a version or a plan.")
    def scaler_readback(self, against_version: Optional[int] = None) -> dict:
        s = self._sie_session()
        old = s.get(against_version) if against_version else s.last
        v = s.snapshot("readback")
        from .session import diff
        return {"version": v.id, "compared_with": old.id if old else None, "identical": bool(old and old.fingerprint == v.fingerprint), "differences": diff(old, v) if old else []}

    def _sie_sessions(self) -> list[str]:
        now = self._sie()["session"]
        return [p.name for p in sorted(self._sie_dir("sessions").iterdir()) if (p / "versions.json").exists() and (now is None or p != now.folder)][-5:]

    def _sie_record(self, operation: str, side: str, status: str):
        s = self._sie()["session"]
        if s and not s.adapter.target["standalone"]:
            caps.record(self.cfg.ws, self._sie_host(), "", operation, side, status)

    # ---------------------------------------------------------------- analysis
    @op("scaler", "Analyse harmony and voices: tonal centres along the piece, chords with functions, tension, voice leading, independence. source = 'scaler' (read now) or a plan_id.")
    def scaler_analyze(self, source: str = LIVE, meter: int = 4) -> dict:
        m = self._sie_material(source)
        return {"source": source, "version": m["base_version"], **mt.analyze(m["chords"], m["tracks"], meter, centres=m["centres"]), "centres_from": "plan" if m["centres"] else "heard in the notes"}

    # ---------------------------------------------------------------- composing (PLAN_ONLY)
    @op("scaler", "Compose from a Russian or English prompt, or from a structured task: tonal map, harmony in 3 variants, modulations, independent voices, quality scores. Returns a plan; "
        "with confirm=true it is also written into the connected Scaler and verified by readback. timbre_profiles = measured TimbreProfiles by role; those of the open RMIM project are used by themselves.", high_level=True)
    def scaler_compose(self, prompt: str = "", task: Optional[ScalerTask] = None, character: Literal["atmospheric_smooth", "dark_expressive", "experimental"] = "atmospheric_smooth", confirm: bool = False,
                       replace_existing: bool = False, timbre_profiles: Optional[dict[str, dict]] = None, check_sound: bool = True) -> dict:
        t = self._sie_task(prompt, task)
        p = planning.compose(t, character=character, measured_timbres=self._sie_timbres(timbre_profiles))
        q = quality.evaluate(p)
        r = self._sie_store("compose", p.chords, {k: v for k, v in p.tracks.items() if k != "harmony"}, t.bpm, variants=p.variants, extra={"centres": _centres(p)})
        out = {**r, "task": t.model_dump(exclude_defaults=True), "assumptions": t.assumptions, "tonal_map": p.centres, "chosen": character,
               "variants": [{k: v for k, v in x.items() if k != "chords"} for x in p.variants], "modulations": [_mod_brief(x) for x in p.modulations],
               "tracks": {ROLE_NAMES.get(k, k): len(v) for k, v in p.tracks.items()}, "timbres": {k: {"source": v["source"], "kind": v["kind"]} for k, v in p.timbres.items()}, "quality": q, "notes": p.notes,
               "next": "show the variants, then scaler_apply_arrangement(plan_id, confirm=true) or scaler_create_sketch(plan_id, confirm=true)"}
        if confirm:
            out["applied"] = self.scaler_apply_arrangement(r["plan_id"], confirm=True, replace_existing=replace_existing, check_sound=check_sound)
            out["status"] = out["applied"]["status"]
        return out

    @op("scaler", "Harmony only, in at least three variants (atmospheric smooth, dark expressive, experimental).")
    def scaler_generate_harmony(self, prompt: str = "", task: Optional[ScalerTask] = None) -> dict:
        t = self._sie_task(prompt, task).model_copy(update={"tracks": ["harmony"]})
        return self.scaler_compose(task=t)

    @op("scaler", "Harmonise a melody (notes, or a voice read from Scaler) in several variants; the mode is found from the melody unless given.")
    def scaler_harmonize_melody(self, melody: Optional[list[dict]] = None, track: Optional[str] = None, prompt: str = "", task: Optional[ScalerTask] = None, detect_mode: bool = True) -> dict:
        base = None
        if melody is None:
            m = self._sie_material(LIVE)
            track, ns = self._sie_pick(m["tracks"], track, "melody")
            base, bpm = m["base_version"], m["bpm"]
        else:
            ns, bpm = notes_from(melody), None
        if not ns:
            raise ValueError("the melody is empty")
        t = self._sie_task(prompt, task)
        bars = max(1, -(-round(max(n.end for n in ns) * 100) // (t.meter * 100)))
        up: dict = {"melody": [n.as_dict() for n in ns], "bars": int(bars), "modulations": [], "tracks": ["harmony"]}
        if bpm:
            up["bpm"] = bpm
        found = mt.guess_scale(ns, t.meter)
        if detect_mode and not (task or t.root != "D" or "D" in prompt.split()):
            up.update(root=_name(found.root), mode=found.mode)
        t = ScalerTask(**{**t.model_dump(), **up})
        p = planning.compose(t)
        r = self._sie_store("harmonize", p.chords, {}, t.bpm, variants=p.variants, base_version=base)
        return {**r, "melody_track": track, "scale_used": Scale(pc(t.root), t.mode).name(), "scale_heard_in_melody": found.name(), "variants": [{k: v for k, v in x.items() if k != "chords"} for x in p.variants],
                "quality": quality.harmony_quality(p)}

    @op("scaler", "New harmony for a range of bars (or all); the other bars stay exactly as they are and the voices connect smoothly.")
    def scaler_reharmonize(self, from_bar: int, to_bar: int, source: str = LIVE, technique: Literal["chromatic_mediants", "atmospheric_smooth", "dark_expressive", "experimental"] = "chromatic_mediants",
                           prompt: str = "", task: Optional[ScalerTask] = None) -> dict:
        m, p = self._sie_context(source, prompt, task)
        ch = midi_io.merge_repeats(m["chords"])
        mel = next((v for k, v in m["tracks"].items() if "melody" in k.lower() or "lead" in k.lower()), [])
        new = planning.reharmonize(p.task, _split_at(ch, (from_bar - 1) * 4, to_bar * 4), from_bar, to_bar, technique, mel)
        r = self._sie_store("reharmonize", new, {}, m["bpm"], base_version=m["base_version"], extra={"changed_bars": [from_bar, to_bar]})
        a, b = (from_bar - 1) * 4, to_bar * 4
        return {**r, "before": [c.chord.symbol(True) for c in ch if a - 1e-6 <= c.start < b], "after": [c.chord.symbol(True) for c in new if a - 1e-6 <= c.start < b], "technique": technique,
                "voice_leading": {k: v for k, v in voicing.analyze([c.voicing for c in new], p.vl_mode).items() if k != "issues"},
                "tracks_that_may_need_attention": _clashing(new, m["tracks"], a, b)}

    @op("scaler", "Suggest what may follow the given chords (or the current Main Track), with reasons.")
    def scaler_suggest_chords(self, chords: Optional[list[str]] = None, root: Optional[str] = None, mode: Optional[str] = None, style: str = "dark_ambient", count: int = 5) -> dict:
        if chords is None:
            m = self._sie_material(LIVE)
            if not m["chords"]:
                raise ValueError("the Main Track is empty; give chords")
            chords = [c.chord.symbol(True) for c in m["chords"]]
            if root is None or mode is None:
                s = mt.guess_scale([Note(p, c.start, c.duration) for c in m["chords"] for p in c.voicing])
                root, mode = _name(s.root), s.mode
        if root is None or mode is None:
            s = mt.guess_scale([Note(p + 48, i * 4.0, 4.0) for i, x in enumerate(chords) for p in parse_chord(x).pcs])
            root, mode = root or _name(s.root), mode or s.mode
        return {"after": chords[-4:], "scale": Scale(pc(root), mode).name(), "suggestions": suggest_next(chords, root, mode, style, count)}

    @op("scaler", "Alternatives to existing harmony of the same length and scale: atmospheric, dark, experimental.")
    def scaler_generate_variations(self, source: str = LIVE, count: int = 3, prompt: str = "", task: Optional[ScalerTask] = None) -> dict:
        m, p = self._sie_context(source, prompt, task)
        t = p.task.model_copy(update={"variants": max(1, min(6, count)), "tracks": ["harmony"]})
        vs = planning.harmony_variants(t)
        r = self._sie_store("variations", m["chords"], {}, m["bpm"], variants=vs, base_version=m["base_version"])
        return {**r, "original": [c.chord.symbol(True) for c in m["chords"]], "scale": p.spans[0].scale.name(), "variants": [{k: v for k, v in x.items() if k != "chords"} for x in vs],
                "next": "scaler_create_sketch(plan_id, confirm=true) puts each into its own empty lane; the original stays"}

    @op("scaler", "Re-voice existing chords for 2-8 singing voices (classical, minimal_movement, dark_choir, open_cinematic, medieval, dungeon_synth, berlin_school, ambient_drone, gothic, extreme_metal_orchestration). "
        "compare_with_scaler=true also runs Scaler's own Auto Voice Leading on a verified backup, reads it and restores the original (in a DAW only when the chords can be written back exactly).")
    def scaler_voice_leading(self, source: str = LIVE, mode: str = "minimal_movement", voices: int = 4, independence: float = 0.0, compare_with_scaler: bool = False, confirm: bool = False) -> dict:
        m = self._sie_material(source)
        ch = midi_io.merge_repeats(m["chords"])
        if not ch:
            raise ValueError("no chords to voice")
        vm = voicing.get_mode(mode)
        new = [TimedChord(c.chord, c.start, c.duration) for c in ch]
        voicing.lead_voices(new, voices, vm, basses=[c.voicing[0] % 12 for c in ch])
        tracks = {}
        if independence > 0:
            s = mt.guess_scale([Note(p, c.start, c.duration) for c in ch for p in c.voicing])
            for i, ln in enumerate(voicing.animate(voicing.split_voices(new), new, lambda t: s, independence=independence)):
                tracks[f"Voice {i + 1}"] = planning._grid(ln, new[-1].end)
        r = self._sie_store("voice_leading", new, tracks, m["bpm"], base_version=m["base_version"])
        out = {**r, "mode": vm.name, "before": _vl([c.voicing for c in ch], vm), "after": _vl([c.voicing for c in new], vm)}
        if compare_with_scaler:
            out["comparison"] = self._sie_compare_avl(ch, new, vm.name, confirm)
        return out

    def _sie_compare_avl(self, before, ours, mode: str, confirm: bool) -> dict:
        s = self._sie_session()
        if not confirm:
            return {"status": Status.PLAN_ONLY.value, "reason": "Scaler's Auto Voice Leading changes the Main Track for a moment; repeat with confirm=true"}
        base, _ = s.check(full=True)
        if not base.notes[0]:
            return {"status": Status.FAILED.value, "reason": "the Main Track is empty"}
        if not s.adapter.target["standalone"] and not s.main_restorable(base):
            return {"status": Status.MANUAL_ACTION_REQUIRED.value, "reason": "in a DAW these chords cannot be restored exactly (own rhythm, velocities or a Motion); save a project version, press Auto Voice Leading yourself, then call scaler_get_state"}
        s.adapter.auto_voice_leading()
        v = s.snapshot("Scaler Auto Voice Leading", origin="sie")
        theirs = [c.voicing for c in midi_io.merge_repeats(midi_io.chords_from_notes(v.notes[0]))]
        back = s.rollback(base.id)
        return {"status": back["status"], "original_restored": back["status"] == Status.VERIFIED_IN_SCALER.value, "scaler_changed_chords": sum(tuple(a.voicing) != tuple(b) for a, b in zip(before, theirs)),
                **voicing.compare([c.voicing for c in ours], theirs, mode)}

    @op("scaler", "Independent counterpoint to a voice of the current material: free, imitation, canon, inversion, augmentation, diminution, or strict species 1-4. count=2 writes two complementary lines.")
    def scaler_generate_counterpoint(self, source: str = LIVE, against: Optional[str] = None, kind: Literal["free", "imitation", "canon", "inversion", "augmentation", "diminution", "species1", "species2", "species3", "species4"] = "free",
                                     count: Literal[1, 2] = 1, position: Literal["below", "above"] = "below", prompt: str = "", task: Optional[ScalerTask] = None, seed: int = 0) -> dict:
        m, p = self._sie_context(source, prompt, task)
        name, voice = self._sie_pick(m["tracks"], against, "the given voice")
        out: dict = {}
        if kind.startswith("species"):
            s = p.scale_at(voice[0].start)
            r = cpt.species(voice, s, int(kind[-1]), position=position)
            lines = {"counterpoint1": notes_from(r["notes"])}
            out["rule_violations"] = r["violations"]
        else:
            lines = {"counterpoint1": mt.add_part(p, "counterpoint1", voice, kind=kind, seed=seed, position=position)}
            if count == 2:
                lines["counterpoint2"] = mt.add_part(p, "counterpoint2", voice + lines["counterpoint1"], kind="free", seed=seed + 7)
        facts, others = {}, list(voice)
        for k, ln in lines.items():
            facts[ROLE_NAMES[k]] = cpt.independence(ln, others, p.task.meter)
            others += ln
        st = self._sie_store("counterpoint", [], lines, m["bpm"], base_version=m["base_version"], extra={"against": name})
        return {**st, "against": name, "tracks": {ROLE_NAMES[k]: len(v) for k, v in lines.items()}, "independence": facts, **out}

    def _sie_part(self, role: str, source: str, prompt: str, task, kind=None, against=(), seed=0) -> dict:
        m, p = self._sie_context(source, prompt, task)
        ns = mt.add_part(p, role, against, kind=kind, seed=seed)
        r = self._sie_store(role, [], {role: ns}, m["bpm"], base_version=m["base_version"])
        fit = sum(p.scale_at(n.start).contains(n.pitch) or n.pitch % 12 in p.chord_at(n.start).chord.pcs for n in ns) / max(1, len(ns))
        return {**r, "track": ROLE_NAMES[role], "notes": len(ns), "in_mode_or_chord": round(fit, 3), "timbre": p.timbres[role]["source"]}

    @op("scaler", "Main melody over existing harmony, developed from one motif.")
    def scaler_generate_melody(self, source: str = LIVE, prompt: str = "", task: Optional[ScalerTask] = None, seed: int = 0) -> dict:
        return self._sie_part("melody", source, prompt, task, seed=seed)

    @op("scaler", "Bass or drone under existing harmony.")
    def scaler_generate_bass(self, source: str = LIVE, kind: Literal["modal", "drone", "pedal", "root", "root_fifth", "ostinato", "berlin_sequence", "synthwave", "modal_walk"] = "modal", prompt: str = "",
                             task: Optional[ScalerTask] = None, seed: int = 0) -> dict:
        return self._sie_part("drone" if kind == "drone" else "bass", source, prompt, task, None if kind == "drone" else kind, seed=seed)

    @op("scaler", "Berlin School sequence over existing harmony; second=true writes the complementary one in the gaps of the first.")
    def scaler_generate_sequence(self, source: str = LIVE, second: bool = False, against: Optional[str] = None, prompt: str = "", task: Optional[ScalerTask] = None, seed: int = 0) -> dict:
        first = self._sie_pick(self._sie_material(source)["tracks"], against or "Berlin Sequence I", "the first sequence")[1] if second else ()
        return self._sie_part("sequence2" if second else "sequence1", source, prompt or "Berlin School", task, against=first, seed=seed)

    @op("scaler", "Moving texture from the chords: moving choir or pad voices, arpeggio, ostinato. These are exact notes, not Scaler Motions.")
    def scaler_generate_motion(self, source: str = LIVE, kind: Literal["pad_voices", "choir_upper", "choir_lower", "arpeggio", "ostinato"] = "pad_voices", prompt: str = "", task: Optional[ScalerTask] = None, seed: int = 0) -> dict:
        return self._sie_part(kind, source, prompt, task, seed=seed)

    # ---------------------------------------------------------------- modulation
    @op("scaler", "Plan a modulation in three readings: seamless, dark_cinematic, abyssal. Gives common and changed degrees, distance, motion of every voice, tension, strength of the new centre.")
    def scaler_plan_modulation(self, to_root: str, to_mode: str, from_root: Optional[str] = None, from_mode: Optional[str] = None, bars: int = 16, voices: int = 4, style: str = "dark_ambient",
                               voice_leading: Optional[str] = None, continue_from_scaler: bool = False, extra_kinds: Optional[list[Literal["common_chord", "parallel_mode", "enharmonic", "neo_riemannian", "direct"]]] = None) -> dict:
        base, start, bpm, old = None, None, 60.0, []
        if continue_from_scaler:
            m = self._sie_material(LIVE)
            if not m["chords"]:
                raise ValueError("the Main Track is empty")
            old, base, bpm = m["chords"], m["base_version"], m["bpm"]
            start, voices = old[-1].voicing, max(2, min(8, len(old[-1].voicing)))
            if from_root is None or from_mode is None:
                last = mt.centre_map([Note(p, c.start, c.duration) for c in old for p in c.voicing], max(1, round(old[-1].end / 4)))[-1]
                from_root, from_mode = last["root"], last["mode"]
        if from_root is None or from_mode is None:
            raise ValueError("give from_root and from_mode, or continue_from_scaler=true")
        a, b = modulation.scale_of(from_root, from_mode), modulation.scale_of(to_root, to_mode)
        vs = modulation.variants(a, b, bars=bars, voices=voices, style=style, vl_mode=voice_leading, start_voicing=start)
        vs += [modulation.build(a, b, kind=k, bars=bars, voices=voices, style=style, vl_mode=voice_leading, start_voicing=start) for k in (extra_kinds or [])]
        good = [{"id": v["variant"], **v} for v in vs if v["possible"]]
        r = self._sie_store("modulation", old, {}, bpm, variants=good, base_version=base, extra={"appends_to_scaler": bool(old)})
        return {**r, "from": a.name(), "to": b.name(), "variants": [{**_mod_brief(v), "common_degrees": v["common_degrees"], "changed_degrees": v["changed_degrees"], "common_chords": v["common_chords"],
                                                                     "harmonic_distance": v["harmonic_distance"], "voice_motion": v["voice_motion"], "tension_curve": v["tension_curve"]} for v in good],
                "not_possible": [v["reason"] for v in vs if not v["possible"]], "next": "let the user choose, then scaler_apply_modulation(plan_id, variant, confirm=true)"}

    @op("scaler", "One variant of a planned modulation in full: chords, voicings, MIDI file. Nothing is written to Scaler.")
    def scaler_preview_modulation(self, plan_id: str, variant: str = "seamless") -> dict:
        v = _variant(self._sie_plan(plan_id), variant)
        return {"status": Status.PLAN_ONLY.value, "file": str(self._sie_dir("plans") / f"{plan_id}_{variant}.mid"), **{k: x for k, x in v.items() if k not in ("possible",)}}

    @op("scaler", "Write the chosen modulation into Scaler. Appended to the current harmony when it was planned with continue_from_scaler; replaces nothing without replace_existing.")
    def scaler_apply_modulation(self, plan_id: str, variant: str, confirm: bool = False, replace_existing: bool = False, check_sound: bool = True) -> dict:
        p = self._sie_plan(plan_id)
        v = _variant(p, variant)
        new = [_chord(c) for c in v["chords"]]
        append = bool(p["chords"])
        chords = mt.extend(None, p["chords"], v) if append else new
        return self._sie_listen(self._sie_apply(chords, {}, p, confirm, replace_existing or append, None, f"{'append' if append else 'write'} the {variant} modulation {v['from']} -> {v['to']} ({v['bars']} bars)"), check_sound)

    # ---------------------------------------------------------------- listening
    def _sie_balance(self, v, only: Optional[list[str]] = None) -> dict:
        """Measure the tracks of version `v` in Scaler's audio. `only`: these against the sum of the others (two exports each), else every track alone."""
        from concurrent.futures import ThreadPoolExecutor
        s = self._sie_session()
        a, t0 = s.adapter, time.time()
        names = [t["name"] for t in v.tracks]
        notes = dict(zip(names, v.notes))
        folder = s.folder / "audio"
        with a.front(), ThreadPoolExecutor(2) as pool:
            levels = {x["name"]: x for x in a.strips()}
            solo, mute = a.switches("solo"), a.switches("mute")
            if len(solo) != len(names) or len(mute) != len(names):
                raise NotAvailable(f"Scaler shows Solo and Mute of {len(solo)} tracks, there are {len(names)}")
            play = [i for i, n in enumerate(names) if notes[n] and not mute[i]]
            pick = [i for i in play if only is None or names[i] in only]
            off, jobs = [False] * len(names), []

            def take(tag: str, name: str, ns):
                p = a.export_audio(folder / f"{time.strftime('%H%M%S')}_{uuid.uuid4().hex[:6]}_{tag}.wav")

                def read():
                    try:
                        return listening.measure(p, name, ns, v.tempo or 120.0)
                    finally:
                        p.unlink(missing_ok=True)  # 16 MB per minute of music
                return pool.submit(read)
            try:
                for i in pick:
                    a.set_switches("solo", [j == i for j in range(len(names))])
                    one = take(f"{i}", names[i], notes[names[i]])
                    rest = None
                    if only is not None and len(play) > 1:
                        a.set_switches("solo", off)
                        a.set_switches("mute", [m or j == i for j, m in enumerate(mute)])
                        rest = take(f"without_{i}", "(all other tracks)", [])
                        a.set_switches("mute", mute)
                    jobs.append((one, rest))
            finally:
                a.set_switches("solo", solo)
                a.set_switches("mute", mute)
            done = [(x.result(), y.result() if y else None) for x, y in jobs]
        sounds = [x["sound"] for x in levels.values()]
        if only is None:
            r = listening.balance([x for x, _ in done], None, levels, sounds) if done else {"ok": False, "warnings": ["there is nothing to hear"], "tracks": {}}
        else:
            r = {"ok": True, "tracks": {}, "warnings": []}
            for x, y in done:
                q = listening.balance([x, y] if y else [x], y.name if y else None, {x.name: levels[x.name]} if x.name in levels else {}, sounds)
                r["ok"] &= q["ok"]
                r["tracks"].update(q["tracks"])
                r["warnings"] += q["warnings"]
                for k, w in q.get("suggestion", {}).items():
                    if isinstance(w, dict):
                        r.setdefault("suggestion", {}).setdefault(k, {}).update(w)
        if any(mute):
            r["muted_tracks_left_out"] = [n for n, m in zip(names, mute) if m]
        if "suggestion" in r:
            r["next"] = "tell the user what is masked and offer scaler_set_sounds with the suggestion; it measures again"
        return {**r, "measured_on": "Scaler's audio export; masking, not taste", "seconds": round(time.time() - t0)}

    def _sie_listen(self, r: dict, wanted: bool, only: Optional[list[str]] = None) -> dict:
        """The change is written and proved already, so a failed measurement is reported and changes nothing about that."""
        if wanted and LISTEN and r.get("status") == Status.VERIFIED_IN_SCALER.value:
            try:
                r["balance"] = self._sie_balance(self._sie_session().last, only)
            except (ScalerError, OSError, RuntimeError, ValueError) as e:
                r["balance"] = {"measured": False, "why": str(e)}
        return r

    @op("scaler", "Listen: exports the audio of Scaler track by track and measures whether the melody and every other voice are heard, whether a sound only strikes or throbs, and whether the mix may clip. "
        "Suggests sounds or faders for scaler_set_sounds. Uses Solo and Mute for a moment and puts them back; about 13 seconds per track, Scaler's window stays in front. tracks = only these against the rest. "
        "Runs by itself after a verified write or change of sounds (check_sound=false skips it).")
    def scaler_check_balance(self, tracks: Optional[list[str]] = None) -> dict:
        v = self._sie_session().snapshot("read for the balance")
        have = dict(zip([t["name"] for t in v.tracks], v.notes))
        only = ["Main Track" if t.lower() in ("harmony", "chords", "main") else self._sie_pick(have, t, "the track")[0] for t in tracks] if tracks else None
        return self._sie_balance(v, only)

    # ---------------------------------------------------------------- writing
    def _sie_apply(self, chords, tracks: dict, plan: dict, confirm: bool, replace_existing: bool, tempo, what: str) -> dict:
        lead = 8.0
        secs = sum(20 + (max(n.end for n in v) + lead) * 60 / 480 for v in tracks.values() if v)
        preview = {"what": what, "main_track_chords": len(chords or []), "tracks": {ROLE_NAMES.get(k, k): len(v) for k, v in tracks.items()}, "replaces_main_track": bool(chords and replace_existing),
                   "expected_seconds": round(25 + secs), "during_this": "Scaler's window comes to the front while tracks are made and for a moment at both ends of every take; do not switch windows then and do not touch Scaler"}
        if not confirm:
            return {"status": Status.PLAN_ONLY.value, "plan_id": plan["id"], "preview": preview, "next": "repeat with confirm=true after the user agreed"}
        if self._sie()["mode"] == "SCALER_ASSISTED":
            files = str(midi_io.write_midi(self._sie_dir("exports") / f"{plan['id']}_apply.mid", {**({"Chords": midi_io.to_slots(chords).notes} if chords else {}), **{ROLE_NAMES.get(k, k): v for k, v in tracks.items()}}, plan["bpm"]))
            return {"status": Status.MANUAL_ACTION_REQUIRED.value, "file": files, "steps": ["Scaler: Browse page > Detect MIDI > open the file (chords)", "right click > Select All > Add to Main Track > Append",
                                                                                             "voices: + > Create User Track, arm, record from the MIDI port"], "next": "then scaler_verify(plan_id)"}
        s = self._sie_session()
        try:
            r = s.apply(chords=chords or None, tracks=tracks or None, replace_existing=replace_existing, tempo=tempo, expected_version=plan.get("base_version"))
        except Conflict as e:
            return {"status": Status.FAILED.value, "conflict": True, "error": str(e), "note": "nothing was changed"}
        if r["status"] == Status.VERIFIED_IN_SCALER.value:
            if chords:
                self._sie_record("main_track_chords", "write", caps.MIDI)
            if tracks:
                self._sie_record("user_track_notes", "write", caps.MIDI)
                self._sie_record("user_track_create_rename_delete", "write", caps.UI)
            plan["applied_version"] = r["version"]
        return {"plan_id": plan["id"], "preview": preview, **r}

    @op("scaler", "Put alternatives into separate EMPTY Sketch lanes (8 chords each); Main Track and filled lanes are never touched.")
    def scaler_create_sketch(self, plan_id: str, variants: Optional[list[str]] = None, confirm: bool = False) -> dict:
        p = self._sie_plan(plan_id)
        vs = [v for v in p["variants"] if v.get("chords") and (variants is None or v["id"] in variants)]
        if not vs and p["chords"]:
            vs = [{"id": "plan", "chords": [_chord_dict(c) for c in p["chords"]]}]
        if not vs:
            raise ValueError("this plan has no harmony for a lane")
        if not confirm:
            return {"status": Status.PLAN_ONLY.value, "would_write": [{"variant": v["id"], "chords": [c["symbol"] for c in v["chords"][:8]]} for v in vs], "next": "repeat with confirm=true"}
        s = self._sie_session()
        base, info = s.check()
        out = []
        for v in vs:
            try:
                out.append({"variant": v["id"], **s.write_sketch([_chord(c) for c in v["chords"]])})
            except ScalerError as e:
                out.append({"variant": v["id"], "status": Status.FAILED.value, "error": str(e)})
        now = s.snapshot("after sketches", origin=base.origin)
        ok = all(o["status"] == Status.VERIFIED_IN_SCALER.value for o in out) and now.fingerprint == base.fingerprint
        if ok:
            self._sie_record("sketch_lanes", "write", caps.MIDI)
        return {"status": (Status.VERIFIED_IN_SCALER if ok else Status.FAILED).value, "lanes": out, "main_track_and_tracks_unchanged": now.fingerprint == base.fingerprint, **info}

    @op("scaler", "Empty the Sketch lanes that SIE wrote and nobody changed since; every other lane stays. Lanes are not part of a version, so scaler_rollback leaves them alone.")
    def scaler_clear_sketch(self, lanes: Optional[list[int]] = None, confirm: bool = False) -> dict:
        return self._sie_session().clear_sketches(lanes, dry=not confirm)

    @op("scaler", "Create one new User Track with exact notes (given, or one role of a plan).")
    def scaler_create_track(self, name: str, notes: Optional[list[dict]] = None, plan_id: Optional[str] = None, role: Optional[str] = None, confirm: bool = False, check_sound: bool = True) -> dict:
        if notes is None:
            if not plan_id:
                raise ValueError("give notes, or plan_id and role")
            p = self._sie_plan(plan_id)
            _, ns = self._sie_pick(p["tracks"], role, "the track") if role else next(iter(p["tracks"].items()))
        else:
            ns = notes_from(notes)
            p = {"id": "notes", "bpm": 120, "base_version": None}
        ns = planning._grid(ns, max(n.end for n in ns))
        r = self._sie_apply(None, {name: ns}, p, confirm, False, None, f"new track '{name}'")
        return self._sie_listen(r, check_sound, [x["track"] for x in (r.get("tracks") or {}).values() if x.get("track")])

    @op("scaler", "Change a range of bars of a voice in Scaler and prove that all other bars stayed the same. operation: replace (with notes), transpose (semitones), delete, or rework (new independent, more expressive line). "
        "The new version becomes a new track; the old one is removed only if SIE made it or replace_original=true.")
    def scaler_edit_track(self, track: str, from_bar: int, to_bar: int, operation: Literal["replace", "transpose", "delete", "rework"] = "replace", notes: Optional[list[dict]] = None, semitones: int = 0, prompt: str = "",
                          replace_original: bool = False, confirm: bool = False, check_sound: bool = True) -> dict:
        m = self._sie_material(LIVE)
        name, old = self._sie_pick(m["tracks"], track, "the track")
        a, b = (from_bar - 1) * 4.0, to_bar * 4.0
        if b <= a:
            raise ValueError("to_bar must not be before from_bar")
        inside = [n for n in old if a <= n.start < b]
        if operation == "replace":
            if not notes:
                raise ValueError("replace needs notes (beats counted from the beginning of the piece)")
            new = notes_from(notes)
        elif operation == "transpose":
            new = [Note(n.pitch + semitones, n.start, n.duration, n.velocity) for n in inside]
        elif operation == "delete":
            new = []
        else:
            t = self._sie_task(prompt or "Gothic Ambient, voice independence 9, tension 7")
            others = [n for k, v in m["tracks"].items() if k != name for n in v] or [Note(max(c.voicing), c.start, c.duration) for c in m["chords"]]
            p = mt.as_plan(t.model_copy(update={"bpm": m["bpm"]}), m["chords"], m["tracks"])
            lo, hi = min(n.pitch for n in old) - 3, max(n.pitch for n in old) + 5
            new = [n for n in mt.add_part(p, "counterpoint1", others, register=(lo, max(hi, lo + 14)), seed=3) if a <= n.start < b]
        merged = planning._grid(mt.replace_range(old, new, a, b), max([n.end for n in old] + [n.end for n in new] + [b]))
        check = quality.compare_range(old, merged, a, b)
        plan = {"id": f"edit {name}", "bpm": m["bpm"], "base_version": m["base_version"]}
        r = self._sie_apply(None, {name: merged}, plan, confirm, False, None, f"'{name}', bars {from_bar}-{to_bar}: {operation}")
        r["other_bars"] = check
        if r["status"] == Status.VERIFIED_IN_SCALER.value:
            s = self._sie_session()
            v = s.last
            made = next(iter(r["tracks"].values()))["track"]
            got = mt.tidy(v.notes[[t["name"] for t in v.tracks].index(made)])
            r["other_bars_in_scaler"] = quality.compare_range(old, got, a, b)
            look = next((x for x in s.adapter.strips() if x["name"] == name), None)  # a new track starts with Scaler's default sound
            if name in s.created or replace_original:
                i = next(t["index"] for t in s.adapter.named_tracks() if t["name"] == name)
                s.adapter.delete_track(i, name)
                if name in s.created:
                    s.created.remove(name)
                r["version"] = s.snapshot(f"'{name}' replaced by '{made}'", origin="sie").id
                r["removed_old_track"] = name
            else:
                r["old_track_kept"] = f"'{name}' is unchanged; mute or delete it when you are satisfied"
            r["edited_track"] = made
            r["sound"] = self._sie_carry_look(look, made)
            if not r["other_bars_in_scaler"]["outside_unchanged"]:
                r["status"] = Status.FAILED.value
            self._sie_listen(r, check_sound and "removed_old_track" in r, [made])  # with the old track beside it the answer would mean nothing
        return r

    def _sie_carry_look(self, look: Optional[dict], made: str) -> dict:
        """Sound, volume and stereo position of the replaced track for the new one. The notes are proved already, so nothing here can fail the edit."""
        if not look:
            return {"carried_over": False, "why": "the old track was not in view in Scaler's mixer; choose the sound with scaler_set_sounds"}
        a, out = self._sie_session().adapter, {k: look[k] for k in ("sound", "volume_db", "pan")}
        try:
            a.set_level(made, look["volume_db"], look["pan"])
            a.set_sound(made, look["sound"])
            return {"carried_over": True, **out}
        except ScalerError as e:
            return {"carried_over": False, "wanted": out, "why": str(e)}

    @op("scaler", "Sounds, volume and stereo position of Scaler's tracks. Without arguments: what is set now and which internal sounds exist. sounds = {track: internal sound}, volumes_db = {track: -96..12}, "
        "pans = {track: -100..100}. Without confirm only the plan. Notes are not touched; sounds are not part of a version, so 'before' in the answer is the way back.")
    def scaler_set_sounds(self, sounds: Optional[dict[str, str]] = None, volumes_db: Optional[dict[str, float]] = None, pans: Optional[dict[str, float]] = None, confirm: bool = False, check_sound: bool = True) -> dict:
        a = self._sie_session().adapter
        now = {s["name"]: s for s in a.strips()}
        show = lambda s: {k: s[k] for k in ("sound", "volume_db", "pan")}
        want: dict[str, dict] = {}
        every = {x.lower(): x for v in SOUNDS.values() for x in v}
        for key, given in (("sound", sounds), ("volume_db", volumes_db), ("pan", pans)):
            for track, v in (given or {}).items():
                name = "Main Track" if track.lower() in ("harmony", "chords", "main") else self._sie_pick(now, track, "the track")[0]
                if key == "sound":
                    if v.lower() not in every:
                        raise ValueError(f"'{v}' is not one of Scaler's internal sounds: {SOUNDS}")
                    v = every[v.lower()]
                elif not (-96 <= v <= 12 if key == "volume_db" else -100 <= v <= 100):
                    raise ValueError(f"{key} of '{track}' is out of range: {v}")
                want.setdefault(name, {})[key] = v
        before = {n: show(s) for n, s in now.items()}
        if not want:
            return {"status": Status.PLAN_ONLY.value, "now": before, "internal_sounds": {k: list(v) for k, v in SOUNDS.items()}, "note": "tracks outside the mixer's view are not listed; other instruments (plug-ins) are chosen by hand"}
        if not confirm:
            return {"status": Status.PLAN_ONLY.value, "before": {n: before[n] for n in want}, "would_set": want, "next": "repeat with confirm=true"}
        problems = {}
        for name, w in want.items():
            try:
                a.set_level(name, w.get("volume_db"), w.get("pan"))
                if "sound" in w:
                    a.set_sound(name, w["sound"])
            except ScalerError as e:
                problems[name] = str(e)
        after = {s["name"]: show(s) for s in a.strips()}
        ok = not problems and all(after.get(n, {}).get("sound") == w["sound"] for n, w in want.items() if "sound" in w)
        r = {"status": (Status.VERIFIED_IN_SCALER if ok else Status.FAILED).value, "before": {n: before[n] for n in want}, "after": {n: after.get(n) for n in want},
             "other_tracks_unchanged": all(after.get(n) == b for n, b in before.items() if n not in want), "problems": problems, "note": "read back from Scaler's mixer; 'balance' was measured on its audio"}
        if ok and check_sound and LISTEN:
            self._sie_session().snapshot("read for the balance")
        return self._sie_listen(r, check_sound)

    @op("scaler", "Write a plan into Scaler: harmony to the Main Track, each voice to its own User Track, then read back and compare every note. Without confirm it only shows what would happen.")
    def scaler_apply_arrangement(self, plan_id: str, confirm: bool = False, tracks: Optional[list[str]] = None, harmony: bool = True, variant: Optional[str] = None, replace_existing: bool = False, set_tempo: bool = True, check_sound: bool = True) -> dict:
        p = self._sie_plan(plan_id)
        chords = [_chord(c) for c in _variant(p, variant)["chords"]] if variant else p["chords"]
        tr = {k: v for k, v in p["tracks"].items() if tracks is None or k in tracks or ROLE_NAMES.get(k, k) in tracks}
        if variant and tr and tracks is None and p["variants"] and variant != p["variants"][0]["id"]:
            raise ValueError("the voices of this plan were written for its first variant; compose again with that character, or pass tracks=[]")
        return self._sie_listen(self._sie_apply(chords if harmony else None, tr, p, confirm, replace_existing, p["bpm"] if set_tempo else None, f"plan {plan_id}"), check_sound)

    @op("scaler", "MIDI ports for writing exact voices into Scaler and what has to be set in Cubase or in the standalone. Changes nothing.")
    def scaler_route_midi(self, port: Optional[str] = None) -> dict:
        st = self._sie()
        a = st["session"].adapter if st["session"] else self._sie_adapter()
        ports = a.player.ports()
        name = port or (st["session"].port if st["session"] else "MusicAI Keys")
        found = [p for p in ports["outputs"] if p.rsplit(" ", 1)[0] == name or p == name]
        if port and st["session"] and found:
            st["session"].port = port
        return {"port": name, "available": bool(found), "outputs": ports["outputs"],
                "standalone": f"Options > Audio/MIDI Settings: tick the input '{name}'",
                "cubase": [f"Scaler instrument track: input '{name}', Monitor on", "Scaler: right click on Play, DAW Sync off while SIE records", "Preferences > MIDI: the port must not also feed another monitored track"],
                "proof": "the first verified track proves the route; if nothing arrives SIE reports MANUAL_ACTION_REQUIRED"}

    @op("scaler", "Export MIDI: from Scaler itself, or of a plan (EXPORTED_MIDI_ONLY: that is not a change in Scaler).")
    def scaler_export_midi(self, source: str = LIVE, path: Optional[str] = None) -> dict:
        import shutil
        if source == LIVE:
            v = self._sie_session().snapshot("export")
            src, status = v.path, {"source": "Scaler's Multi Track export", "tracks": [t["name"] for t in v.tracks]}
        else:
            self._sie_plan(source)
            src, status = self._sie_dir("plans") / f"{source}.mid", {"source": "plan"}
        dst = Path(path) if path else self._sie_dir("exports") / Path(src).name
        if path:
            dst = self.cfg.check_path(dst, for_write=True)
        if dst.exists():
            raise ValueError(f"{dst} exists; choose another name")
        shutil.copyfile(src, dst)
        return {"status": Status.EXPORTED_MIDI_ONLY.value, "file": str(dst), **status}

    @op("scaler", "MIDI output channels of Scaler's tracks: each Cubase instrument track listens to one. Without arguments only reads them. channels = {track: 1..16}; without confirm only the plan. "
        "Every channel is set through the menu of exactly that track and read again. The Main Track can feed an instrument directly, then every later change of its chords is heard at once.")
    def scaler_midi_channels(self, channels: Optional[dict[str, int]] = None, confirm: bool = False) -> dict:
        a = self._sie_session().adapter
        if a.playing():
            raise ScalerError("Scaler is playing; stop it first")
        index = {t["name"]: t["index"] for t in a.named_tracks()}
        want = {}
        for track, ch in (channels or {}).items():
            if not 1 <= int(ch) <= 16:
                raise ValueError(f"MIDI channel {ch} of '{track}' is not in 1..16")
            want["Main Track" if track.lower() in ("harmony", "chords", "main") else self._sie_pick(index, track, "the track")[0]] = int(ch)
        before = {n: a.midi_channel(i) for n, i in index.items()}
        shared = lambda m: {str(c): ns for c in sorted(set(m.values())) if len(ns := [n for n, x in m.items() if x == c]) > 1}
        note = "In Cubase: input 'Scaler 3 - MIDI Output', the channel in the field below it, Monitor on, the plug-in's own track muted. Mute a Chord Track: it plays its chords into every monitored track. Prove a route by the notes that arrive (MIDI insert 'MIDI Monitor'), not by meters alone."
        if not want or not confirm:
            return {"status": Status.PLAN_ONLY.value, "now": before, "shared_channels": shared(before), "would_set": {n: c for n, c in want.items() if before[n] != c}, "note": note, **({"next": "repeat with confirm=true"} if want else {})}
        problems = {}
        for n, c in want.items():
            try:
                a.midi_channel(index[n], c)
            except ScalerError as e:
                problems[n] = str(e)
        after = {n: a.midi_channel(i) for n, i in index.items()}
        ok = not problems and after == {**before, **want}
        return {"status": (Status.VERIFIED_IN_SCALER if ok else Status.FAILED).value, "before": before, "after": after, "shared_channels": shared(after), "problems": problems, "note": note}

    def _sie_plan_names(self, chords: list[TimedChord]) -> tuple[Optional[list[TimedChord]], Optional[dict]]:
        """The newest plan whose harmony is what Scaler holds now: it knows the names and the tonal centres."""
        for f in sorted(self._sie_dir("plans").glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
            try:
                p = self._sie_plan(f.stem)
            except (ValueError, KeyError):
                continue
            for cs in [p["chords"], *[[_chord(c) for c in v["chords"]] for v in p["variants"] if v.get("chords")]]:
                named = to_cubase.names_from_plan(chords, cs)
                if named:
                    return named, {"plan_id": f.stem, "centres": p["extra"].get("centres")}
        return None, None

    @op("scaler", "Hand the piece over to Cubase as files: every voice as exact MIDI cut at the parts, the Main Track's repeated chords tied to held ones, a chord guide for the Chord Track, scales, and the parts for the Arranger Track. "
        "parts = [{name, from_bar, to_bar}] covering every bar; left out, they are suggested from the entries of the voices. track_names = {Scaler track: Cubase track} is needed for scaler_check_in_cubase. "
        "Cubase itself is not touched: EXPORTED_MIDI_ONLY.")
    def scaler_export_to_cubase(self, parts: Optional[list[dict]] = None, track_names: Optional[dict[str, str]] = None, source: str = LIVE, title: str = "Scaler", meter: int = 4) -> dict:
        m = self._sie_material(source)
        if not m["chords"]:
            raise ValueError("the Main Track is empty")
        chords = midi_io.merge_repeats(m["chords"])
        named, plan = self._sie_plan_names(chords) if source == LIVE else (m["chords"], {"plan_id": source, "centres": m["centres"]})
        everything = _all(m)
        bars = to_cubase.total_bars(everything, meter)
        centres = (plan or {}).get("centres") or mt.centre_map(everything, bars, meter)
        wanted = to_cubase.check_parts(parts or to_cubase.suggest_parts(chords, m["tracks"], bars, centres, meter), bars)
        goal = {}
        for track, name in (track_names or {}).items():
            goal["Main Track" if track.lower() in ("harmony", "chords", "main", "main track") else self._sie_pick(m["tracks"], track, "the track")[0]] = name
        if len(set(goal.values())) != len(goal):
            raise ValueError("two voices are to go to the same Cubase track")
        main = [Note(p, c.start, c.duration, 110) for c in m["chords"] for p in c.voicing]
        r = to_cubase.build(named or chords, main, m["tracks"], wanted, centres, m["bpm"], title, meter)
        eid = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', title).strip('_') or 'Scaler'}_{time.strftime('%Y%m%d_%H%M%S')}"
        folder = self._sie_dir("exports", eid)
        tracks = {k: {"cubase_track": goal.get(k), "notes": len(v)} for k, v in r["voices"].items()}
        shape = {"parts": r["arranger"]["parts"], "split_midi_at_bars": r["arranger"]["split_midi_at_bars"], "chords": r["chords"], "scales": r["scales"]}
        midi_io.write_midi(folder / "Voices.mid", {**r["voices"], to_cubase.GUIDE: r["guide"]}, m["bpm"], meter)
        (folder / "Cubase_Steps.md").write_text(to_cubase.steps_ru(title, r, tracks), encoding="utf-8")
        (folder / "export.json").write_text(json.dumps({"bpm": m["bpm"], "meter": meter, "tracks": {k: {**tracks[k], "content": [n.as_dict() for n in v]} for k, v in r["voices"].items()}, **shape}, ensure_ascii=False, indent=1), encoding="utf-8")
        return {"status": Status.EXPORTED_MIDI_ONLY.value, "export_id": eid, "files": {n: str(folder / f) for n, f in (("voices", "Voices.mid"), ("steps", "Cubase_Steps.md"), ("manifest", "export.json"))}, "tracks": tracks, "bars": bars, **shape,
                "chord_names": f"as composed in {plan['plan_id']}" if named else "found from the notes of the Main Track", "parts_suggested": not parts,
                "next": "import Voices.mid into the open project, move the voices to their tracks, then scaler_check_in_cubase"}

    @op("scaler", "Prove that an export of scaler_export_to_cubase is in the project OPEN in Cubase: Cubase writes its own MIDI file, every voice is compared with its track note by note. Reads only. "
        "project_path = the .cpr file. Muted tracks and muted events are not readable. Chord Track and Arranger Track cannot be read by any interface of Cubase: look at them.")
    def scaler_check_in_cubase(self, export_id: str, project_path: str) -> dict:
        from .. import cubase_live as cl
        f = self._sie_dir("exports") / Path(export_id).name / "export.json"
        if not f.exists():
            raise KeyError(f"no export '{export_id}'")
        cpr = self.cfg.check_path(project_path, must_exist=True)
        if cpr.suffix.lower() != ".cpr":
            raise ValueError("project_path must be the .cpr file of the project that is open in Cubase")
        d = json.loads(f.read_text(encoding="utf-8"))
        want = {t["cubase_track"]: notes_from(t["content"]) for t in d["tracks"].values() if t["cubase_track"]}
        if not want:
            raise ValueError("this export has no track_names; export again with them")
        out = f.parent / f"cubase_{time.strftime('%H%M%S')}.mid"
        r = cl.run_worker(self.cfg.cubase_bridge_python, {"action": "read", "folder": str(cpr.parent), "stem": cpr.stem, "out": str(out)}, 60)
        if not r.get("ok"):
            raise RuntimeError(r.get("problem", "unknown error"))
        got = midi_io.named_tracks(out)
        c = to_cubase.check(want, got)
        state = {t["name"]: t for t in r.get("tracks", [])}
        return {"status": "VERIFIED_IN_CUBASE" if all(x["exact"] for x in c.values()) else Status.FAILED.value, "tracks": c, "tempo_in_cubase": r.get("tempo"), "tempo_planned": d["bpm"],
                "muted": [n for n in want if state.get(n, {}).get("mute")], "other_tracks": {k: len(v) for k, v in got.items() if k not in want}, "file": str(out),
                **({"hint": "every voice is complete but has extra notes: the Chord Track plays into tracks with Monitor on. Mute it or switch Monitor off, then check again"} if all(x.get("extra") and not x.get("missing") for x in c.values()) else {})}

    @op("scaler", "Read Scaler and check it against a plan note by note; also quality scores of what is really there.")
    def scaler_verify(self, plan_id: Optional[str] = None, prompt: str = "") -> dict:
        m = self._sie_material(LIVE)
        out: dict = {"version": m["base_version"]}
        ok = True
        if plan_id:
            p = self._sie_plan(plan_id)
            res = {}
            if p["chords"]:
                res["Main Track"] = midi_io.compare(midi_io.to_slots(p["chords"]).notes, m["version"].notes[0], velocity=False)
            for k, v in p["tracks"].items():
                name = ROLE_NAMES.get(k, k)
                got = next((ns for t, ns in reversed(list(zip(m["version"].tracks, m["version"].notes))) if re.fullmatch(re.escape(("SIE " + name)[:24]) + r"( \d+)?", t["name"] or "")), None)
                res[name] = midi_io.compare(v, got) if got is not None else {"exact": False, "reason": "no such track in Scaler"}
            ok = all(r["exact"] for r in res.values())
            out["against_plan"] = res
            out["status"] = (Status.VERIFIED_IN_SCALER if ok else Status.FAILED).value
        if m["chords"]:
            t = self._sie_task(prompt).model_copy(update={"bpm": m["bpm"]})
            roles = {v: k for k, v in ROLE_NAMES.items()}
            tr = {}
            for k, v in m["tracks"].items():
                base = k.removeprefix("SIE ").rstrip("0123456789 ")
                tr[roles.get(base, k)] = v
            pl = mt.as_plan(t, midi_io.merge_repeats(m["chords"]), tr)
            for r in pl.tracks:
                pl.timbres[r] = planning.timbre.resolve(r if r in ROLES else "pad_voices", None, t.main_style)
            out["quality"] = quality.evaluate(pl)
            out["centres"] = [c["centre"] for c in pl.centres]
        return out

    @op("scaler", "Go back to an earlier version of Scaler's content and prove it by a new export. The current content is kept as a version too. session = an earlier session folder, after a restart of RMIM.")
    def scaler_rollback(self, version: Optional[int] = None, confirm: bool = False, session: Optional[str] = None) -> dict:
        s = self._sie_session()
        if session:
            old = Session.stored(self._sie_dir("sessions") / Path(session).name)
            pick = next((v for v in old if v.id == version), None)
            if not confirm or pick is None:
                return {"status": Status.PLAN_ONLY.value, "session": session, "versions": [v.brief() for v in old][-12:], "next": "repeat with version, session and confirm=true"}
            return s.rollback(target=pick, also_created=Session.created_since(self._sie_dir("sessions"), Path(session).name))
        if not confirm:
            return {"status": Status.PLAN_ONLY.value, "versions": [v.brief() for v in s.versions][-8:], "earlier_sessions": self._sie_sessions(), "next": "repeat with version and confirm=true"}
        return s.rollback(version)

    @op("scaler", "Check everything the Scaler engine needs: Scaler, windows, MIDI port, UI Automation, interface scale, workspace. Changes nothing.")
    def scaler_doctor(self) -> dict:
        from .doctor import run
        return run(self.cfg, self._sie()["session"])


# -------------------------------------------------------------------------------------------------- helpers
def _name(p: int) -> str:
    return ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"][p % 12]


def _names_key(prompt: str) -> bool:
    from .task import find_centres
    return bool(find_centres(prompt or ""))


def _all(m: dict) -> list[Note]:
    return [n for v in m["tracks"].values() for n in v] + [Note(p, c.start, c.duration) for c in m["chords"] for p in c.voicing] or [Note(60, 0, 4)]


def _centres(p) -> list[dict]:
    """Map of centres of a composed plan; a transition belongs half to the old and half to the new centre."""
    out, st = [], [c for c in p.centres if c["kind"] == "stable"]
    last_mod = p.task.modulations[-1] if p.task.modulations else None
    pos = 0
    for i, c in enumerate(st):
        nxt = st[i + 1] if i + 1 < len(st) else None
        end = c["bar"] - 1 + c["bars"]
        if nxt:
            end = (end + nxt["bar"] - 1) // 2
        elif last_mod and p.centres[-1]["kind"] == "transition":
            end += last_mod.bars // 2
        out.append({"from_bar": pos + 1, "to_bar": end, "centre": c["centre"], "root": _name(c["root"]), "mode": c["mode"]})
        pos = end
    if pos < p.task.bars and last_mod:
        s = Scale(pc(last_mod.root), last_mod.mode)
        out.append({"from_bar": pos + 1, "to_bar": p.task.bars, "centre": s.name(), "root": last_mod.root, "mode": last_mod.mode})
    return out


def _chord_dict(c: TimedChord) -> dict:
    return {"symbol": c.chord.symbol(True), "start": round(c.start, 3), "duration": round(c.duration, 3), "voicing": list(c.voicing)}


def _chord(d: dict) -> TimedChord:
    try:
        ch = parse_chord(d["symbol"])
    except Exception:  # names such as clusters: the notes decide
        ch = midi_io.name_chord(d["voicing"])
    return TimedChord(ch, float(d["start"]), float(d["duration"]), tuple(d["voicing"]))


def _variant(plan: dict, vid: str) -> dict:
    v = next((x for x in plan["variants"] if x["id"] == vid), None)
    if v is None:
        raise KeyError(f"no variant '{vid}'; this plan has {[x['id'] for x in plan['variants']]}")
    return v


def _mod_brief(m: dict) -> dict:
    return {"variant": m["variant"], "from": m["from"], "to": m["to"], "bars": m["bars"], "techniques": m["techniques"], "chords": [c["symbol"] for c in m["chords"]], "smoothness": m["smoothness"],
            "register_continuity": m["register_continuity"], "genre_fit": m["genre_fit"], "new_centre_formed": m["new_centre"]["formed"], "new_centre_strength": m["new_centre"]["target"]["strength"]}


def _vl(vs, mode) -> dict:
    return {k: v for k, v in voicing.analyze(vs, mode).items() if k != "issues"}


def _split_at(chords, a: float, b: float) -> list[TimedChord]:
    """A chord held across the edge of an edited range is divided there."""
    out = []
    for c in chords:
        cuts = [c.start, *[x for x in (a, b) if c.start + 1e-6 < x < c.end - 1e-6], c.end]
        out += [TimedChord(c.chord, s, e - s, c.voicing) for s, e in zip(cuts, cuts[1:])]
    return out


def _clashing(chords, tracks: dict, a: float, b: float) -> dict:
    out = {}
    for k, ns in tracks.items():
        bad = sum(1 for n in ns if a <= n.start < b and n.start % 2 < .01 for c in chords if c.start <= n.start + 1e-6 < c.end and n.pitch % 12 not in c.chord.pcs and any((n.pitch - p) % 12 in (1, 11) for p in c.chord.pcs))
        if bad:
            out[k] = f"{bad} strong notes rub against the new chords"
    return out


def _file_version(path: str | None) -> str | None:
    if not path or os.name != "nt":
        return None
    try:
        import win32api
        i = win32api.GetFileVersionInfo(path, "\\")
        return "%d.%d.%d" % (i["FileVersionMS"] >> 16, i["FileVersionMS"] & 0xffff, i["FileVersionLS"] >> 16)
    except Exception:
        return None
