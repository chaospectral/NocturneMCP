"""Expressive melodies for MPE instruments, and checks of exported audio for faults that notes and meters do not show. See midi/mpe.py and audio/faults.py."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Literal, Optional

from .midi import mpe
from .registry import op
from .service import NoteList
from .verify.engine import Level


class MpeOps:
    def _mpe_plan(self, plan_id: str) -> tuple[Path, dict]:
        f = self.cfg.ws / "cubase" / "mpe" / Path(plan_id).name / "plan.json"
        if not f.exists():
            raise KeyError(f"no MPE plan '{plan_id}'")
        return f, json.loads(f.read_text(encoding="utf-8"))

    def _mpe_held(self, d: dict) -> list[mpe.Held]:
        return mpe.build(mpe.notes_of(d["notes"]), d["bpm"], d["style"] == "legato", d["longest_phrase"], d["bend_range"])

    @op("cubase", "Write a melody for an MPE instrument (Falcon, Pigments, Equator...) as a MIDI file with bend, pressure and CC 74 per note. style=legato (default): one held note per phrase, the pitch glides from note to note, so only the start of a phrase is "
        "struck; separate: every note on its own. notes = [{pitch, start, duration, peak?, brightness?, vibrato? (cents), voice?, phrase?}] in beats, 0 = bar 1; one line per `voice`. phrase=true marks the first note of a phrase; without marks phrases end at rests and after longest_phrase beats. "
        "Constant tempo (default: the project). Cubase is not touched: PLAN_ONLY.")
    def mpe_melody(self, notes: NoteList, name: str = "MPE Melody", bpm: Optional[float] = None, style: Literal["legato", "separate"] = "legato", longest_phrase: float = 16, bend_range: float = 48, meter: int = 4) -> dict:
        ns = mpe.notes_of(notes)
        if bpm is None:
            if self.project is None:
                raise ValueError("bpm is needed when no project is loaded")
            bpm = self.project.tempo_map.bpm_at(ns[0].start)
        if not 20 <= bpm <= 300 or not 1 <= bend_range <= 96 or longest_phrase <= 0:
            raise ValueError("bpm 20..300, bend_range 1..96 semitones, longest_phrase above 0")
        d = {"track": name, "bpm": bpm, "meter": meter, "style": style, "longest_phrase": longest_phrase, "bend_range": bend_range, "notes": [dict(n) for n in notes]}
        held = self._mpe_held(d)
        stem = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', name).strip('_') or 'MPE'}_{time.strftime('%Y%m%d_%H%M%S')}"
        folder, i = self.cfg.ws / "cubase" / "mpe" / stem, 1
        while folder.exists():
            i += 1
            folder = folder.with_name(f"{stem}_{i}")
        folder.mkdir(parents=True)
        r = mpe.write(folder / "Part.mid", held, name, bpm, meter, bend_range)
        proof = mpe.check(mpe.read(folder / "Part.mid"), held, bend_range)
        (folder / "plan.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        (folder / "MPE_Steps.md").write_text(mpe.steps_ru(name, held, meter, bend_range), encoding="utf-8")
        if not proof["exact"]:
            raise RuntimeError(f"the file does not play the melody: {proof}")
        g = [x for h in held for x in h.glides]
        return {"status": "PLAN_ONLY", "plan_id": folder.name, "track": name, "written_notes": proof["written_notes"], "struck": r["held_notes"], "glides_s": [round(min(g), 2), round(max(g), 2)] if g else None, "channels": r["channels"],
                "phrases": [{"bar": round(h.start / meter + 1, 2), "beats": round(h.end - h.start, 2), "notes": len(h.written)} for h in held], "file_check": proof,
                "files": {"midi": str(folder / "Part.mid"), "steps": str(folder / "MPE_Steps.md"), "plan": str(folder / "plan.json")},
                "next": f"show it. Import and moving the part are mouse work (MPE_Steps.md); the instrument needs MPE with a bend range of {bend_range:g}, the track MIDI channel Any. Then mpe_check, export, sound_check_attacks. In legato the editor shows only the held notes: tell the user"}

    @op("cubase", "Prove that an MPE part of mpe_melody is in the project OPEN in Cubase: Cubase writes its own MIDI file, held notes and the sounding pitch (note plus bend) of every written note are compared. Reads only; the track must not be muted. "
        "project_path = the .cpr file.")
    def mpe_check(self, plan_id: str, project_path: str, track: Optional[str] = None) -> dict:
        f, d = self._mpe_plan(plan_id)
        cpr = self.cfg.check_path(project_path, must_exist=True)
        if cpr.suffix.lower() != ".cpr":
            raise ValueError("project_path must be the .cpr file of the project that is open in Cubase")
        out = f.parent / f"cubase_{time.strftime('%H%M%S')}.mid"
        self._live({"action": "read", "folder": str(cpr.parent), "stem": cpr.stem, "out": str(out)}, 60)
        name = track or d["track"]
        got = mpe.read(out, name)
        if got is None:
            return {"status": "FAILED", "track": name, "why": "Cubase wrote nothing for this track: it is muted, empty, or has another name (track=...)", "file": str(out)}
        c = mpe.check(got, self._mpe_held(d), d["bend_range"])
        return {"status": "VERIFIED_IN_CUBASE" if c["exact"] else "FAILED", "track": name, **c, "file": str(out), "not_checked": "whether the instrument follows bend and pressure: export its audio and use sound_check_attacks"}

    # ------------------------------------------------------------------ audio
    def _sung(self, plan_id: Optional[str], notes: Optional[NoteList], track: Optional[str], from_bar: int, bpm: Optional[float], meter: int) -> list[tuple[float, float, float]]:
        """The notes that should be heard as (pitch, start, end) in seconds from the start of the export."""
        if sum(x is not None for x in (plan_id, notes, track)) != 1:
            raise ValueError("give one of plan_id (of mpe_melody), notes, or track (of the current project)")
        if track is not None:
            p = self._p()
            t = next((t for t in p.tracks if t.name == track), None)
            if t is None:
                raise ValueError(f"no track '{track}'; there are {[t.name for t in p.tracks]}")
            tm = p.tempo_map
            zero = tm.beats_to_seconds(tm.bar_to_beat(from_bar))
            return [(n.pitch, tm.beats_to_seconds(c.start + n.start) - zero, tm.beats_to_seconds(c.start + n.start + n.duration) - zero) for c in t.clips for n in c.notes]
        if plan_id is not None:
            _, d = self._mpe_plan(plan_id)
            notes, bpm, meter = d["notes"], d["bpm"], d["meter"]
        elif bpm is None:
            if self.project is None:
                raise ValueError("bpm is needed when no project is loaded")
            bpm = self.project.tempo_map.bpm_at(0)
        sec, zero = 60 / bpm, (from_bar - 1) * meter
        return [(n["pitch"], (n["start"] - zero) * sec, (n["start"] + n["duration"] - zero) * sec) for n in notes]

    @op("audio", "How hard are the notes struck? On the exported audio of ONE track: by how many dB the sound falls before each note, how fast it rises after it, whether the line is legato. Tells apart a short attack of the instrument from a voice that starts anew with "
        "every note. The notes: plan_id of mpe_melody, notes (beats, 0 = bar 1) or a track of the project. from_bar = the bar where the export begins. Reads files only.")
    def sound_check_attacks(self, audio_path: str, plan_id: Optional[str] = None, notes: Optional[NoteList] = None, track: Optional[str] = None, from_bar: int = 1, bpm: Optional[float] = None, meter: int = 4) -> dict:
        from .audio import analysis, faults
        x, sr = analysis.load(self.cfg.check_path(audio_path, must_exist=True))
        return {"level": Level.AUDIO_VERIFIED.value, "from_bar": from_bar, **faults.attacks(x, sr, self._sung(plan_id, notes, track, from_bar, bpm, meter)), "note": "measured; whether it is soft enough is for the ear"}

    @op("audio", "Does an instrument ring on a fixed frequency whatever note it plays? Compares the partials of many notes on the exported audio of ONE track, leaving out those that other sounding notes share. Finds filter resonance, comb filters and humps beside an EQ cut. "
        "The notes as in sound_check_attacks; at least four of .75 s and more, on different pitches. Reads files only.")
    def sound_check_resonance(self, audio_path: str, plan_id: Optional[str] = None, notes: Optional[NoteList] = None, track: Optional[str] = None, from_bar: int = 1, bpm: Optional[float] = None, meter: int = 4) -> dict:
        from .audio import analysis, faults
        x, sr = analysis.load(self.cfg.check_path(audio_path, must_exist=True))
        return {"level": Level.AUDIO_VERIFIED.value, "from_bar": from_bar, **faults.resonances(x, sr, self._sung(plan_id, notes, track, from_bar, bpm, meter)), "note": "places to listen to: a formant can be wanted"}

    @op("audio", "Do the entries of a voice cut in or grow in? On the exported audio of ONE track: by how many dB every entry rises within 0.1 s and when it is heard. With other_audio_path (the voice it alternates with) also the hole where the voices change. "
        "Entries: plan_id of melody_dialogue with voice, or starts in beats (0 = bar 1). from_bar = the bar where the export begins; constant tempo. Reads files only.")
    def sound_check_entries(self, audio_path: str, plan_id: Optional[str] = None, voice: Literal["question", "answer"] = "answer", starts: Optional[list[float]] = None, other_audio_path: Optional[str] = None, from_bar: int = 1, bpm: Optional[float] = None,
                            meter: int = 4) -> dict:
        from .audio import analysis, compare
        if (plan_id is None) == (starts is None):
            raise ValueError("give either plan_id (of melody_dialogue) or starts")
        if plan_id is not None:
            d = self._dialogue_plan(plan_id)
            starts, bpm, meter = [j["beat"] for j in d["joints"] if j["voice"] == voice], d["bpm"], d["meter"]
        elif bpm is None:
            if self.project is None:
                raise ValueError("bpm is needed when no project is loaded")
            bpm = self.project.tempo_map.bpm_at(0)
        zero = (from_bar - 1) * meter
        x, sr = analysis.load(self.cfg.check_path(audio_path, must_exist=True))
        y = None
        if other_audio_path:
            y, sr2 = analysis.load(self.cfg.check_path(other_audio_path, must_exist=True))
            if sr2 != sr:
                raise ValueError("the two files differ in sample rate: take them from one export")
        r = compare.entries(x, sr, [(s - zero) * 60 / bpm for s in starts if s >= zero], y)
        for e in r["all"]:
            e["bar"] = round((e["s"] * bpm / 60 + zero) / meter + 1, 2)
        return {"level": Level.AUDIO_VERIFIED.value, "from_bar": from_bar, **r, "note": "measured; whether it is soft enough is for the ear"}

    @op("mixing", "Look for overload in an export of all tracks: peaks, flat tops, and per track how much noise lies between the partials (distortion inside a synthesizer shows there although every level is fine). before = an earlier export of the same bars: tells per track "
        "cleaner, dirtier or same. Drums, choirs and grains are noisy by nature: compare, or export the layers of the instrument one by one. Reads files only.", high_level=True)
    def mixing_check_overload(self, folder: str, before: Optional[str] = None) -> dict:
        from .audio.faults import overload
        r = overload(self._stem_dir(folder), self._stem_dir(before) if before else None)
        return {"level": Level.AUDIO_VERIFIED.value, **r, "note": "clean peaks do not prove a clean sound. If the user hears overload, look into the noisiest sustained tracks: distortion, saturation, multiband compressors, filter drive and grain layers inside the "
                "instrument, and the level into the first insert (export once with Effects = Disabled (DRY), then set it back)"}
