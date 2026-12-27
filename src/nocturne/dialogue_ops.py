"""A melody for two instruments that answer each other, an ending that speeds up while it fades, a finale that speeds up and grows. See compose/dialogue.py, compose/fading.py, compose/finale.py."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Literal, Optional

from .compose import cubase_rules, dialogue, fading, finale
from .registry import op
from .scaler import midi_io
from .service import NoteList
from .theory.core import Note, mode_intervals, notes_from, pc as to_pc


class DialogueOps:
    def _dialogue_plan(self, plan_id: str) -> dict:
        f = self.cfg.ws / "cubase" / "dialogue" / Path(plan_id).name / "plan.json"
        if not f.exists():
            raise KeyError(f"no dialogue plan '{plan_id}'")
        return json.loads(f.read_text(encoding="utf-8"))

    def _track_notes(self, name: str) -> list[Note]:
        t = next((t for t in self._p().tracks if t.name == name), None)
        if t is None:
            raise ValueError(f"no track '{name}'; there are {[t.name for t in self._p().tracks]}")
        return [Note(n.pitch, c.start + n.start, n.duration, n.velocity) for c in t.clips for n in c.notes]

    @op("melody", "Split a melody of one voice between two instruments that talk to each other (question and answer), with legato inside a turn and crossfades at the joints. Notes (beats, 0 = bar 1) or a track of the project. "
        "turns = [{start (beat of its first note), voice: question | answer}]; without them a turn ends at a rest or after longest_turn beats, and the voices alternate: show the turns, the meaning is for the user. "
        "crossfade = beats that the entering voice starts earlier while the other one still fades; soften = which voices do so. against = tracks of the project to look for semitone rubs. Writes a MIDI file; Cubase is not touched: PLAN_ONLY.")
    def melody_dialogue(self, notes: Optional[NoteList] = None, track: Optional[str] = None, turns: Optional[list[dict]] = None, question: str = "Question", answer: str = "Answer", question_octave: int = 0, answer_octave: int = -1,
                        crossfade: float = .5, soften: Literal["answer", "both", "none"] = "answer", rest: float = 1.0, longest_turn: float = 16.0, against: Optional[list[str]] = None, bpm: Optional[float] = None, meter: int = 4) -> dict:
        if (notes is None) == (track is None):
            raise ValueError("give either notes or track (of the current project)")
        if not 0 <= crossfade <= 4 or rest <= 0 or longest_turn <= 0:
            raise ValueError("crossfade 0..4 beats, rest and longest_turn above 0")
        if question == answer:
            raise ValueError("the two instruments need different names")
        ns = self._track_notes(track) if track else notes_from([dict(n) for n in notes])
        found = dialogue.turns_of(ns, turns, rest, longest_turn)
        if len({t["voice"] for t in found}) < 2:
            raise ValueError("only one voice would sing: the melody has no rest to cut at. Give turns=[{start, voice}] or a smaller longest_turn")
        if bpm is None:
            if self.project is None:
                raise ValueError("bpm is needed when no project is loaded")
            bpm = self.project.tempo_map.bpm_at(found[0]["start"])
        r = dialogue.compose(found, crossfade, {"answer": ("answer",), "both": dialogue.VOICES, "none": ()}[soften], {"question": question_octave, "answer": answer_octave})
        names = {"question": question, "answer": answer}
        rubs = dialogue.rubs(r["parts"], {n: self._track_notes(n) for n in against or []})
        stem = f"{re.sub(r'[^A-Za-z0-9_-]+', '_', f'{question}_{answer}').strip('_') or 'Dialogue'}_{time.strftime('%Y%m%d_%H%M%S')}"
        d, i = self.cfg.ws / "cubase" / "dialogue" / stem, 1
        while d.exists():
            i += 1
            d = d.with_name(f"{stem}_{i}")
        d.mkdir(parents=True)
        parts = {names[v]: p for v, p in r["parts"].items()}
        midi_io.write_midi(d / "Part.mid", parts, bpm, meter)
        back = [t for t in midi_io.read_midi(d / "Part.mid") if t]  # by order: a MIDI file cannot hold every name
        proof = {n: midi_io.compare(p, q)["exact"] for (n, p), q in zip(parts.items(), back)}
        if not all(proof.values()):
            raise RuntimeError(f"the file does not hold the parts: {proof}")
        (d / "Dialogue_Steps.md").write_text(dialogue.steps_ru(names, r["joints"], crossfade, meter), encoding="utf-8")
        (d / "plan.json").write_text(json.dumps({"names": names, "bpm": bpm, "meter": meter, "crossfade": crossfade, "joints": r["joints"], "parts": {n: [x.as_dict() for x in p] for n, p in parts.items()}}, ensure_ascii=False, indent=1), encoding="utf-8")
        holes = [j["beat"] / meter + 1 for j in r["joints"] if j["gap_to_other_voice"] and j["gap_to_other_voice"] > 2]
        return {"status": "PLAN_ONLY", "plan_id": d.name, "turns": [{"bar": round(j["beat"] / meter + 1, 3), "voice": j["voice"], "notes": j["notes"], "enters_earlier_beats": j["enters_earlier"]} for j in r["joints"]],
                "parts": {n: [x.as_dict() for x in p] for n, p in parts.items()}, "rubs": rubs, "bars_after_a_long_rest": holes, "files": {"midi": str(d / "Part.mid"), "steps": str(d / "Dialogue_Steps.md"), "plan": str(d / "plan.json")},
                "next": "show who sings which turn and change what does not fit. Two mono instruments with legato (single trigger); slow attack on the voice that enters softly, longer release on the other one: a slow attack alone leaves a hole. "
                        "Into Cubase: import, or midi_write_track and cubase_live_apply. Mute the old melody, do not delete it. Then export both tracks and sound_check_entries(plan_id=...)"}

    @op("sequencer", "Write an ending in which a sequence gets faster and quieter at constant tempo: steps from 1/4 over triplets to 1/32, falling velocities, the last bar with its lower tones only, and the points of the volume curve. chords = [{bar, bars, chord}] of the ending, "
        "whole bars of 4/4; slowest and fastest = steps per bar (4, 6, 8, 12, 16, 24, 32). The answer holds the notes and, as pattern_chords, the chords cut where the speed changes: pass both to cubase_pattern_plan. PLAN_ONLY.")
    def sequence_fade_out(self, chords: list[dict], low: int = 48, slowest: int = 4, fastest: int = 32, loud: int = 72, soft: int = 44, fade_db: float = 42) -> dict:
        r = fading.ending(chords, low, slowest, fastest, loud, soft, fade_db)
        return {"status": "PLAN_ONLY", "notes": [n.as_dict() for n in r["notes"]], "segments": r["segments"], "pattern_chords": [{k: s[k] for k in ("bar", "bars", "chord")} for s in r["segments"]], "volume_points": r["volume_points"],
                "next": "cubase_pattern_plan(track, notes=notes, chords=pattern_chords, scales=...). Hold pad and drone to the last bar and let them fade as well. Draw the volume points by hand: faster steps add level, velocities alone do not fade. If the piece got longer, look at every automation lane "
                        "where the old end was (lanes inside Instrument Stacks too): points left there make jumps. Then export and mixing_check_levels(expect='fade_out')"}

    @op("sequencer", "Write a finale in the manner of the Berlin school that gets faster, denser and more threatening: a sequence of nine densities with short minor-second neighbours, a driving bass, drums from single low toms to a roll, and the tempo. chords = [{bar, bars, chord}] of the finale, whole "
        "bars of 4/4, minor ones for dread. calm = [{bar, bars}]: a false calm with heartbeat and thin sequence; breath = [bar]: one hit, then nothing, before an attack. root and scale keep the neighbours in the scale. hold_s = 30: the tempo rises in steps at the stages and stays about 30 s on each; without it, it rises all the time. The part ends with one hit on the bar behind the last chord. PLAN_ONLY.")
    def finale_accelerate(self, chords: list[dict], start_bpm: float, end_bpm: float, calm: Optional[list[dict]] = None, breath: Optional[list[int]] = None, after_bpm: Optional[float] = None, low: int = 38, bass_from: float = .56, root: Optional[str] = None, scale: Optional[str] = None, seed: int = 21, hold_s: Optional[float] = None) -> dict:
        if not 30 <= start_bpm < end_bpm <= 220:
            raise ValueError("30 <= start_bpm < end_bpm <= 220")
        if (root is None) != (scale is None):
            raise ValueError("root and scale belong together")
        mode = next((m for m, lab in cubase_rules.CUBASE_SCALE.items() if scale and lab.lower() == scale.lower()), (scale or "").lower().replace(" ", "_"))
        pcs = {(to_pc(root) + i) % 12 for i in mode_intervals(mode)} if root else None
        r = finale.build(chords, calm or [], breath or [], low, bass_from, pcs, seed)
        d = self._archive_dir("Finale")
        parts = {"Sequence": r["sequence"], "Bass": r["bass"], "Drums": r["drums"]}
        midi_io.write_midi(d / "Finale.mid", {k: v for k, v in parts.items() if v}, start_bpm, 4)
        if hold_s is None:
            points, stairs = finale.tempo(r["first_bar"], r["end_bar"], start_bpm, end_bpm, after_bpm), None
        else:
            stairs = finale.steps([*(s["bar"] for s in r["stages"]), r["end_bar"]], start_bpm, end_bpm, hold_s, hold_first=True)
            points = finale.step_points(stairs, start_bpm, 1, after_bpm)
        return {"status": "PLAN_ONLY", "parts": {k: [n.as_dict() for n in v] for k, v in parts.items()}, "pattern_chords": r["pattern_chords"], "stages": r["stages"], "tempo": points, "sixteenths_per_second": [round(b / 15, 1) for b in (start_bpm, end_bpm)], "file": str(d / "Finale.mid"),
                **({"tempo_stages": stairs} if stairs else {}), **({"not_minor": r["not_minor"]} if r["not_minor"] else {}),
                "next": "show the stages. The MIDI file holds the notes at one tempo: the tempo comes from cubase_tempo_track(points=tempo with the bars before it). Sequence and bass as patterns: cubase_pattern_plan(notes, chords=pattern_chords, scales), then cubase_archive_write. Drums use GM keys: compare them with the kit. "
                        "Volume has to rise too: tracks, and the fader of Stereo Out if a compressor sits there, because it takes back what the tracks gain. After the export mixing_check_levels(expect='rise', tempo=...) and mixing_check_stems"}
