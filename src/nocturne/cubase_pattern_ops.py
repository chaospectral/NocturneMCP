"""Operations for the Melodic Pattern Sequencer of Cubase: compose a bass, plan patterns, enter their notes, prove them. See cubase_patterns.py."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Literal, Optional

from . import cubase_patterns as cp
from .compose import cubase_rules, low_line
from .registry import op
from .scaler import midi_io
from .service import NoteList
from .theory.core import Note, notes_from, parse_chord, pc as to_pc

Groove = Literal["hold", "half", "pulse", "drive"]


class PatternOps:
    def _pat_file(self, plan_id: str) -> Path:
        f = self.cfg.ws / "cubase" / "patterns" / Path(plan_id).name / "plan.json"
        if not f.exists():
            raise KeyError(f"no pattern plan '{plan_id}'")
        return f

    def _pat_song(self, export_id: Optional[str], chords: Optional[list[dict]], scales: Optional[list[dict]], parts: Optional[list[dict]], meter: int) -> dict:
        """Chords, parts and scales in beats, from an export of scaler_export_to_cubase or as given; what is given wins."""
        song: dict[str, Any] = {"bpm": 120.0, "meter": meter, "chords": [], "parts": [], "scales": [], "voices": {}}
        if export_id:
            f = self.cfg.ws / "scaler" / "exports" / Path(export_id).name / "export.json"
            if not f.exists():
                raise KeyError(f"no export '{export_id}'")
            d = json.loads(f.read_text(encoding="utf-8"))
            meter = d["meter"]
            song.update(bpm=d["bpm"], meter=meter, parts=[{"start": p["start_beat"], "end": p["end_beat"], "letter": p["letter"], "name": p["event_name"]} for p in d["parts"]],
                        scales=[{"start": s["start"], "end": s["end"], "root": s["cubase_root"], "scale": s["cubase_scale"]} for s in d["scales"] if s["cubase_root"] and s["cubase_scale"]],
                        voices={t["cubase_track"] or k: notes_from(t["content"]) for k, t in d["tracks"].items() if k != "Main Track"})
            chords = chords or d["chords"]
        if parts:
            song["parts"] = [{"start": (p["from_bar"] - 1) * meter, "end": p["to_bar"] * meter, "letter": cubase_rules._letter(i), "name": f"{cubase_rules._letter(i)} {p['name']}"} for i, p in enumerate(sorted(parts, key=lambda p: p["from_bar"]))]
        if scales:
            song["scales"] = [{"start": (s["from_bar"] - 1) * meter, "end": s["to_bar"] * meter, "root": s["root"], "scale": s["scale"]} for s in scales]
        for c in chords or []:
            ch = parse_chord(c["chord"])
            part = next((p for p in song["parts"] if p["start"] - 1e-6 <= (c["bar"] - 1) * meter < p["end"] - 1e-6), None)
            song["chords"].append({"start": (c["bar"] - 1) * meter, "end": (c["bar"] - 1 + c["bars"]) * meter, "chord": c["chord"], "root": ch.root, "tones": sorted({p % 12 for p in c.get("notes") or ch.pcs}), "part": part["name"] if part else "all"})
        return song

    def _pat_save(self, track: str, notes: list[Note], song: dict, extra: dict) -> dict:
        r = cp.plan(notes, cp.spans(song["chords"], song["parts"], song["scales"]))
        stem = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', track).strip('_') or 'Pattern'}_{time.strftime('%Y%m%d_%H%M%S')}"
        d, i = self.cfg.ws / "cubase" / "patterns" / stem, 1
        while d.exists():
            i += 1
            d = d.with_name(f"{stem}_{i}")
        d.mkdir(parents=True)
        midi_io.write_midi(d / "Part.mid", {track: [n for p in r["patterns"] for n in cp.sounding(p)]}, song["bpm"], song["meter"])
        (d / "Pattern_Steps.md").write_text(cp.steps_ru(track, r["patterns"], song["meter"]), encoding="utf-8")
        (d / "plan.json").write_text(json.dumps({"track": track, "bpm": song["bpm"], "meter": song["meter"], **r, **extra}, ensure_ascii=False, indent=1), encoding="utf-8")
        view = [{"nr": k + 1, **{x: p[x] for x in ("name", "chord", "root", "scale", "resolution", "count", "gate", "gate_exceptions", "ties", "outside_scale", "lengths_changed", "same_as") if p.get(x)},
                 "bar": p["start"] / song["meter"] + 1, "bars": (p["end"] - p["start"]) / song["meter"], "notes": sum(bool(s) for s in p["steps"])} for k, p in enumerate(r["patterns"])]
        odd = [f"{p['name']}: {p['outside_scale']} outside {p['root']} {p['scale']}, choosing this scale would move them" for p in r["patterns"] if p["outside_scale"]]
        odd += [f"{p['name']}: no scale is given for these bars" for p in r["patterns"] if not p["scale"]]
        return {"status": "PLAN_ONLY", "plan_id": d.name, "track": track, "notes": r["notes"], "patterns": view, "problems": odd, "files": {"steps": str(d / "Pattern_Steps.md"), "midi": str(d / "Part.mid"), "plan": str(d / "plan.json")}, **extra,
                "next": "show the plan. Tracks, patterns, root and scale, gates, names and placing are mouse work in Cubase (Pattern_Steps.md); cubase_pattern_enter plays the notes, long ones too, into the open pattern; cubase_pattern_check proves the notes, cubase_pattern_sound the sound"}

    @op("cubase", "Plan a one-voice part (sequence, bass, arpeggio) as pattern events for Cubase's Melodic Pattern Sequencer: one pattern per chord, cut at the Arranger parts, with steps, resolution, velocities, gates, ties, and root and scale from the "
        "Chord Track. Notes: given (beats, 0 = bar 1) or a MIDI file. Chords, parts and scales: from an export of scaler_export_to_cubase, or chords = [{bar, bars, chord}], parts = [{name, from_bar, to_bar}], scales = [{from_bar, to_bar, root, scale}]. "
        "octave moves the whole part. Cubase is not touched: PLAN_ONLY.")
    def cubase_pattern_plan(self, track: str, notes: Optional[NoteList] = None, midi_path: Optional[str] = None, export_id: Optional[str] = None, chords: Optional[list[dict]] = None, parts: Optional[list[dict]] = None,
                            scales: Optional[list[dict]] = None, meter: int = 4, octave: int = 0) -> dict:
        if (notes is None) == (midi_path is None):
            raise ValueError("give either notes or midi_path")
        if midi_path:
            found = midi_io.named_tracks(self.cfg.check_path(midi_path, must_exist=True))
            if track not in found and len(found) != 1:
                raise ValueError(f"no track '{track}' in this file; there are {sorted(found)}")
            ns = found.get(track) or next(iter(found.values()))
        else:
            ns = notes_from([dict(n) for n in notes])
        if not ns:
            raise ValueError("the part has no notes")
        ns = [Note(n.pitch + 12 * octave, n.start, n.duration, n.velocity) for n in ns]
        if not all(0 <= n.pitch <= 127 for n in ns):
            raise ValueError(f"octave={octave} leaves the range of MIDI")
        song = self._pat_song(export_id, chords, scales, parts, meter)
        r = self._pat_save(track, ns, song, {"octave": octave} if octave else {})
        for k, c in low_line.crowd(ns, {k: v for k, v in song["voices"].items() if k != track}).items():
            if c > len(ns) / 5:
                r["problems"].append(f"{c} of {len(ns)} notes lie down in the bass on the pitch of '{k}' or beside it and will not be heard apart: octave=1 lifts the part")
        return r

    @op("cubase", "Compose a bass under voices that are already there, and plan it as patterns for the Melodic Pattern Sequencer. Per chord one low tone that makes no second, seventh or tritone with drone, melody, counterpoints and sequence and no muddy "
        "third with other low notes. grooves = {part or bars: hold | half | pulse | drive}: a part by letter or name, bars as '13-16' (they win); what is left out stays silent. export_id = an export of scaler_export_to_cubase; under = plan_ids of other patterns (e.g. the sequence) to respect. "
        "4/4, 4-bar thinking. PLAN_ONLY.")
    def cubase_pattern_bass(self, export_id: str, grooves: dict[str, Groove], track: str = "Bass", under: Optional[list[str]] = None, low: int = 24, high: int = 38) -> dict:
        song = self._pat_song(export_id, None, None, None, 4)
        if song["meter"] != 4:
            raise ValueError("the grooves are made for 4/4")
        voices = dict(song["voices"])
        for pid in under or []:
            d = json.loads(self._pat_file(pid).read_text(encoding="utf-8"))
            voices[d["track"]] = [n for p in d["patterns"] for n in cp.sounding(p)]
        names = {**{p["letter"]: p["name"] for p in song["parts"]}, **{p["name"][2:]: p["name"] for p in song["parts"]}, **{p["name"]: p["name"] for p in song["parts"]}}
        cut = [{**c, "start": s["start"], "end": s["end"], "part": next(p["name"] for p in song["parts"] if p["start"] - 1e-6 <= s["start"] < p["end"] - 1e-6)}
               for s in cp.spans(song["chords"], song["parts"], []) for c in song["chords"] if c["start"] - 1e-6 <= s["start"] < c["end"] - 1e-6]
        line, why = low_line.bass(cut, voices, {names.get(k, k): v for k, v in grooves.items()}, low, high)
        rub = [[n.start, n.pitch, r] for n in line if (r := low_line.rubs(n.pitch, n.start, n.end, voices))]
        return self._pat_save(track, line, song, {"anchors": why, "rubs": rub, "checked_against": {k: len(v) for k, v in voices.items()}})

    @op("cubase", "Play the notes of one planned pattern into the Pattern Editor that is OPEN in Cubase, step by step over MIDI. Before it by hand: the empty pattern with the planned number of steps, resolution, root and scale is on screen, "
        "Step Input and 'Record Note On Velocity' are on, the cursor is on the first step to fill. Without confirm only what would be sent. The bridge cannot see the editor: look at it, then place the pattern and prove it with cubase_pattern_check.")
    def cubase_pattern_enter(self, plan_id: str, pattern: int, confirm: bool = False, from_step: int = 1, to_step: Optional[int] = None) -> dict:
        d = json.loads(self._pat_file(plan_id).read_text(encoding="utf-8"))
        if not 1 <= pattern <= len(d["patterns"]):
            raise ValueError(f"this plan has patterns 1..{len(d['patterns'])}")
        p = d["patterns"][pattern - 1]
        if not 1 <= from_step <= (to_step or p["count"]) <= p["count"]:
            raise ValueError(f"steps 1..{p['count']}")
        steps = cp.entry(p, from_step, to_step)
        out = {"pattern": p["name"], "set_first": {"steps": p["count"], "resolution": p["resolution"], "root": p["root"], "scale": p["scale"]}, "to_send": len(steps), "seconds": round(sum(x[2] if x else 1 for x in steps) * .15 + 4),
               "afterwards": {"long_notes_are_steps": p["ties"], "gate": p["gate"], "gate_exceptions": p["gate_exceptions"], "rename": p["name"], "place_at_bar": p["start"] / d["meter"] + 1}}
        if not confirm:
            return {"status": "PLAN_ONLY", **out}
        r = self._live({"action": "steps", "steps": steps}, 60 + p["count"])
        return {"status": "MANUAL_ACTION_REQUIRED", **out, "sent": r["sent"], "note": "sent, not verified: look first whether the editor still shows this pattern (after cubase_pattern_check or a click on an event it can show another one, with Step Input off: then nothing was entered and gate or name would "
                "change the wrong pattern). Compare it with the plan, finish and place it, then cubase_pattern_check"}

    @op("cubase", "Prove that the patterns of a plan are placed in the project OPEN in Cubase: Cubase writes its own MIDI file, every pattern is compared note by note (pitch, start, length, velocity). Tells apart a missing pattern, a transposition by the root "
        "note and notes moved by a wrong scale. Reads only; the track must not be muted. project_path = the .cpr file.")
    def cubase_pattern_check(self, plan_id: str, project_path: str, track: Optional[str] = None) -> dict:
        f = self._pat_file(plan_id)
        d = json.loads(f.read_text(encoding="utf-8"))
        cpr = self.cfg.check_path(project_path, must_exist=True)
        if cpr.suffix.lower() != ".cpr":
            raise ValueError("project_path must be the .cpr file of the project that is open in Cubase")
        out = f.parent / f"cubase_{time.strftime('%H%M%S')}.mid"
        r = self._live({"action": "read", "folder": str(cpr.parent), "stem": cpr.stem, "out": str(out)}, 60)
        got = midi_io.named_tracks(out)
        name = track or d["track"]
        c = cp.check(d["patterns"], got.get(name, []))
        state = next((t for t in r.get("tracks", []) if t["name"] == name), None)
        why = None if name in got else "the track is muted" if state and state["mute"] else "Cubase wrote no notes for this track: nothing is placed yet, or it has another name"
        return {"status": "VERIFIED_IN_CUBASE" if c["exact"] else "FAILED", "track": name, **c, **({"why": why} if why else {}), "other_tracks": {k: len(v) for k, v in got.items() if k != name}, "file": str(out),
                "not_checked": "names of the patterns, root and scale shown in the editor: look at them. The sound: the instrument may play in another octave, only rumble, or fade: export the audio of this track and use cubase_pattern_sound",
                "editor": "it may now show another pattern, with Step Input off: choose the pattern again before entering more"}

    @op("cubase", "Measure what the instrument makes of a planned part, on the exported audio of this ONE track (Cubase: Export Audio Mixdown, Multiple): in which octave it really sounds compared with the written notes, how much energy lies below 60 Hz "
        "and above 250 Hz (boomy or clear), how far long notes fade. Notes and meters show none of this. from_bar = the bar where the export begins; constant tempo. Reads files only.")
    def cubase_pattern_sound(self, plan_id: str, audio_path: str, from_bar: int = 1) -> dict:
        from .audio import analysis, part_sound
        d = json.loads(self._pat_file(plan_id).read_text(encoding="utf-8"))
        x, sr = analysis.load(self.cfg.check_path(audio_path, must_exist=True))
        r = part_sound.measure(x, sr, [n for p in d["patterns"] for n in cp.sounding(p)], d["bpm"], (from_bar - 1) * d["meter"])
        return {"status": "MEASURED", "track": d["track"], "from_bar": from_bar, **r, "note": "measured on this excerpt; whether it pleases is for the ear"}
