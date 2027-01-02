"""Mixing on the audio that Cubase exports: checks, plan, movement of held sounds, MP3 for listening. Changes in Cubase go through cubase_ops.py."""
from __future__ import annotations

from pathlib import Path
from typing import Literal, Optional

from .registry import op
from .verify.engine import Level, VerificationResult

EXPORT = ("Cubase: set the locators, File > Export > Audio Mixdown, Channel Selection 'Multiple' with every track and Stereo Out, WAV, 48 kHz, 24 or 32 bit float, one new folder. "
          "Mutes and solos count, so check them first.")


class MixOps:
    def _stem_dir(self, folder: str) -> Path:
        d = self.cfg.check_path(folder, must_exist=True)
        if not d.is_dir():
            raise ValueError("folder = the folder with the .wav files of one export")
        return d

    def _clock(self, from_bar: int, bpm: Optional[float], meter: int, tempo: Optional[list[dict]] = None):
        """bar -> seconds in an export that begins at from_bar. tempo = points of a changing tempo; else bpm; else the map of the project."""
        tm = self._tempo_of(bpm, meter, tempo)
        if tm is None:
            return lambda bar: (bar - from_bar) * meter * 60 / (bpm or 120)
        zero = tm.beats_to_seconds(tm.bar_to_beat(from_bar))
        return lambda bar: tm.beats_to_seconds(tm.bar_to_beat(bar)) - zero

    def _tempo_of(self, bpm: Optional[float], meter: int, tempo: Optional[list[dict]]):
        """The changing tempo, or None for one bpm."""
        if tempo and bpm is not None:
            raise ValueError("bpm or tempo, not both")
        if tempo:
            from .export.tempo_track import tempo_map
            return tempo_map(tempo, meter)
        return self.project.tempo_map if bpm is None and self.project is not None else None

    def _sections(self, sections: Optional[list[dict]], from_bar: int, bpm: Optional[float], meter: int, tempo: Optional[list[dict]] = None) -> tuple[list[dict], float]:
        """[{name, start_s, end_s}] counted from the start of the export, and the seconds of a beat there. Without sections those of the current project."""
        p = self.project
        if sections and bpm is None and not tempo and p is None:
            raise ValueError("bpm is needed when no project is loaded")
        at = self._clock(from_bar, bpm, meter, tempo)
        if p is not None and bpm is None and not sections:
            tm = p.tempo_map
            sections = [{"name": b.name, "from_bar": tm.beat_to_bar(b.start)[0], "to_bar": tm.beat_to_bar(b.end - 1e-6)[0]} for b in p.blocks]
        return [{"name": s["name"], "start_s": max(0.0, at(s["from_bar"])), "end_s": at(s["to_bar"] + 1)} for s in sections or [] if at(s["to_bar"] + 1) > 0], (at(from_bar + 1) - at(from_bar)) / meter

    def _bar_times(self, from_bar: int, to_bar: int, bpm: Optional[float], meter: int, tempo: Optional[list[dict]]) -> list[float]:
        at = self._clock(from_bar, bpm, meter, tempo)
        return [at(b) for b in range(from_bar, to_bar + 2)]

    @op("mixing", "Check an export of all tracks from Cubase: tracks that cancel each other in the lows (30-130 Hz), stereo per band, silent tracks, loudness and dynamics of the main output per section "
        "(squashed or alive), silences and clicks. folder = one export with 'Multiple' (WAV); from_bar = the bar where it begins; sections = [{name, from_bar, to_bar}], default: those of the current project; tempo = [{bar, bpm}] when it changes. "
        "Reads files only.", high_level=True)
    def mixing_check_stems(self, folder: str, from_bar: int = 1, sections: Optional[list[dict]] = None, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None) -> dict:
        from .audio.stems import check
        secs, beat = self._sections(sections, from_bar, bpm, meter, tempo)
        r = check(self._stem_dir(folder), secs, beat)
        return {"level": Level.AUDIO_VERIFIED.value, "from_bar": from_bar, **r, "note": "measured on the files; click candidates and low-end numbers are places to listen to, not verdicts"}

    @op("mixing", "Does a pad or drone really move while a chord is held? Measures on the exported audio of ONE track how far its spectrum travels inside each span (0 = stands still). "
        "spans = [{from_bar, to_bar}] of held chords; default: the chords of the current project.")
    def mixing_check_movement(self, audio_path: str, from_bar: int = 1, spans: Optional[list[dict]] = None, bpm: Optional[float] = None, meter: int = 4) -> dict:
        from .audio.analysis import load
        from .audio.stems import movement
        x, sr = load(self.cfg.check_path(audio_path, must_exist=True))
        if spans:
            secs, _ = self._sections([{"name": "", **s} for s in spans], from_bar, bpm, meter)
            use = [(s["start_s"], s["end_s"]) for s in secs]
        else:
            p = self._p()
            tm = p.tempo_map
            zero = tm.beats_to_seconds(tm.bar_to_beat(from_bar))
            use = [(tm.beats_to_seconds(h.start) - zero, tm.beats_to_seconds(h.start + h.duration) - zero) for h in p.harmony]
        r = movement(x, sr, [(a, min(z, len(x) / sr)) for a, z in use if a >= 0 and min(z, len(x) / sr) - a >= 3])
        return {"level": Level.AUDIO_VERIFIED.value, **r, "note": "slow volume or filter curves, crossfaded layers of an Instrument Stack and modulation in the instrument give travel; a reverb tail alone gives little"}

    @op("mixing", "What did a change of the mix do? Two exports of all tracks, before and after, section by section: level, peak, crest, bands, and each track against the mix. Finds what an average hides: a compressor that lifts the quiet bars more than the loud ones (intro rises and "
        "fades get flat), a voice that sinks behind a heavier pad, flat tops. folder = new export, before = old one; from_bar, before_from_bar = the bars where they begin; sections as in mixing_check_stems; tempo = [{bar, bpm}] when it changes; before_tempo = that of the old export when it was another one. Reads files only.", high_level=True)
    def mixing_compare_exports(self, folder: str, before: str, sections: Optional[list[dict]] = None, from_bar: int = 1, before_from_bar: Optional[int] = None, tracks: Optional[list[str]] = None, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None,
                                before_tempo: Optional[list[dict]] = None) -> dict:
        from .audio.compare import compare
        secs, _ = self._sections(sections, from_bar, bpm, meter, tempo)
        if not secs:
            raise ValueError("sections = [{name, from_bar, to_bar}] are needed when the project has none")
        last = max([s["to_bar"] for s in sections] if sections else [self.project.tempo_map.beat_to_bar(b.end - 1e-6)[0] for b in self.project.blocks])
        old_from = from_bar if before_from_bar is None else before_from_bar
        at, other = self._clock(old_from, bpm, meter, tempo), None
        if before_tempo:
            if not sections:
                raise ValueError("sections = [{name, from_bar, to_bar}] are needed with before_tempo")
            first = max(from_bar, old_from)
            use = [s for s in sections if s["from_bar"] >= first]
            if not use:
                raise ValueError(f"no section lies in both exports, they share the bars from {first} on")
            secs, _ = self._sections(use, from_bar, bpm, meter, tempo)
            was, now = self._clock(old_from, None, meter, before_tempo), self._clock(from_bar, bpm, meter, tempo)
            other = (self._sections(use, old_from, None, meter, before_tempo)[0], [now(b) for b in range(first, last + 2)], [was(b) for b in range(first, last + 2)])
        r = compare(self._stem_dir(folder), self._stem_dir(before), secs, self._bar_times(from_bar, last, bpm, meter, tempo), at(from_bar), tracks, other)
        return {"level": Level.AUDIO_VERIFIED.value, **r, "note": "measure the quiet parts too (intro, ending), not only the loudest section. Pairs are [before, after]"}

    @op("mixing", "Level of the tracks bar by bar in one export: jumps from bar to bar, and with expect = fade_out or rise every bar that goes the other way and the tracks behind it. Finds points of automation that were left behind when a section was prolonged. "
        "from_bar..to_bar = what to look at; export_from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes; phrase = bars taken together, 4 or 8 for a rise over many bars. Reads files only.")
    def mixing_check_levels(self, folder: str, from_bar: int, to_bar: int, expect: Optional[Literal["fade_out", "rise"]] = None, tracks: Optional[list[str]] = None, export_from_bar: int = 1, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None, phrase: int = 1) -> dict:
        from .audio.compare import levels
        if not export_from_bar <= from_bar < to_bar:
            raise ValueError("export_from_bar <= from_bar < to_bar")
        if not 1 <= phrase <= (to_bar - from_bar + 1) // 2:
            raise ValueError("phrase = 1 bar or more, and two phrases at least")
        if self.project is None and bpm is None and not tempo:
            raise ValueError("bpm is needed when no project is loaded")
        r = levels(self._stem_dir(folder), export_from_bar, from_bar, to_bar, self._bar_times(export_from_bar, to_bar, bpm, meter, tempo), tracks, expect, phrase)
        return {"level": Level.AUDIO_VERIFIED.value, **r, "note": "a jump can be wanted: an entry, a rest, a new section"}

    @op("mixing", "Does the effect chain of a group (an Instrument Stack, a bus) distort? Compares its exported output with the exported tracks that feed it and measures per band the part that no level and no EQ explains: saturation and overload, also when no meter is near 0 dB. Finds the "
        "section where rising automation drives a saturator while the output does not get louder. group and inputs = track names of one export with 'Multiple'; sections as in mixing_check_stems; before = an earlier export (before_tempo when its tempo was another one): cleaner or dirtier. Reads files only.")
    def mixing_check_drive(self, folder: str, group: str, inputs: list[str], sections: Optional[list[dict]] = None, before: Optional[str] = None, from_bar: int = 1, before_from_bar: Optional[int] = None, bpm: Optional[float] = None, meter: int = 4,
                           tempo: Optional[list[dict]] = None, before_tempo: Optional[list[dict]] = None) -> dict:
        import numpy as np
        import soundfile as sf
        from .audio import faults
        from .audio.compare import files
        if not inputs or group in inputs:
            raise ValueError("inputs = the tracks that feed the group, without the group itself")

        def measure(d: str, bar: int, points: Optional[list[dict]], beat: Optional[float]) -> dict:
            found = files(self._stem_dir(d))
            if lost := [n for n in (group, *inputs) if n not in found]:
                raise ValueError(f"no file for {lost}; there are {sorted(found)}")
            out = {}
            for s in self._sections(sections, bar, beat, meter, points)[0]:
                sr, end = sf.info(str(found[group])).samplerate, min(s["end_s"], sf.info(str(found[group])).duration)
                size = min(8.0, end - s["start_s"])
                n = min(3, int((end - s["start_s"]) // max(size, .1)))
                rows, level = [], []
                for a in np.linspace(s["start_s"], end - size, n) if n > 1 else [(s["start_s"] + end - size) / 2] * (size >= 2):
                    cut = {t: sf.read(str(found[t]), start=round(a * sr), frames=round(size * sr), always_2d=True)[0] for t in (group, *inputs)}
                    if min(len(c) for c in cut.values()) < sr or (cut[group] ** 2).mean() < 1e-7 or all((cut[t] ** 2).mean() < 1e-9 for t in inputs):
                        continue
                    rows.append(faults.added([cut[t] for t in inputs], cut[group], sr))
                    level.append([10 * np.log10(sum((cut[t] ** 2).mean() for t in inputs)), 10 * np.log10((cut[group] ** 2).mean())])
                if rows:
                    out[s["name"]] = {"added_db": {k: round(float(np.median(v)), 1) for k in rows[0] if (v := [r[k] for r in rows if r[k] is not None])}, "in_db": round(float(np.mean([v[0] for v in level])), 1), "out_db": round(float(np.mean([v[1] for v in level])), 1)}
            if not out:
                raise ValueError("the group does not sound in these sections, or they are shorter than 2 s")
            return out
        new = measure(folder, from_bar, tempo, bpm)
        old = measure(before, from_bar if before_from_bar is None else before_from_bar, before_tempo or tempo, None if before_tempo else bpm) if before else {}
        for name, r in new.items():
            if name in old:
                o = old[name]
                d = {k: round(v - o["added_db"][k], 1) for k, v in r["added_db"].items() if k in o["added_db"]}
                r["before"], r["change_db"] = o, d
                up, down = any(v >= faults.CHANGE for v in d.values()), any(v <= -faults.CHANGE for v in d.values())
                r["verdict"] = "mixed" if up and down else "dirtier" if up else "cleaner" if down else "same"
        driven = [f"from '{a}' to '{b}' the input rises by {new[b]['in_db'] - new[a]['in_db']:.0f} dB, the output only by {new[b]['out_db'] - new[a]['out_db']:.0f} dB: the chain is driven into saturation or compression"
                  for a, b in zip(list(new), list(new)[1:]) if new[b]["in_db"] - new[a]["in_db"] >= 3 and new[b]["out_db"] - new[a]["out_db"] < (new[b]["in_db"] - new[a]["in_db"]) * 2 / 3]
        return {"level": Level.AUDIO_VERIFIED.value, "group": group, "sections": new, "dirtiest_first": sorted(new, key=lambda n: -new[n]["added_db"].get("all", -99)), "problems": driven,
                "note": "near 0 = nothing but added sound, -30 = clean; a band where the inputs have nothing shows 0 although little sounds there, so look at 'all' first. Chorus, long reverb and wanted saturation count too, so compare sections and versions, there is no limit that is right for all. Repair: less level into the first insert (sel.pre.gain) and the same amount back BEHIND the saturator, then measure again and compare the loudness"}

    @op("audio", "Are the ends of phrases torn off? On the exported audio of ONE track: by how many dB the sound falls within 0.35 s after every last note before a rest. The notes: notes (beats, 0 = bar 1), midi_path (a MIDI export of Cubase, track = its name there) or a track of the project. rest = shortest rest in "
        "beats that counts; from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes. Reads files only.")
    def sound_check_phrase_ends(self, audio_path: str, notes: Optional[list[dict]] = None, midi_path: Optional[str] = None, track: Optional[str] = None, rest: float = 1.0, from_bar: int = 1, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None) -> dict:
        from .audio import analysis, compare
        if notes is not None and midi_path is not None or notes is None and midi_path is None and track is None:
            raise ValueError("give notes, midi_path (with track) or a track of the project")
        if self.project is None and bpm is None and not tempo:
            raise ValueError("bpm is needed when no project is loaded")
        if rest <= 0:
            raise ValueError("rest above 0 beats")
        if notes is not None:
            spans = [(n["start"], n["start"] + n["duration"]) for n in notes]
        else:
            if midi_path is not None:
                from .scaler.midi_io import named_tracks
                found = named_tracks(self.cfg.check_path(midi_path, must_exist=True))
                if track not in found and (track is not None or len(found) != 1):
                    raise ValueError(f"track = one of {sorted(found)}")
                ns = found[track] if track is not None else next(iter(found.values()))
            else:
                ns = self._track_notes(track)
            spans = [(n.start, n.end) for n in ns]
        tm = self._tempo_of(bpm, meter, tempo)
        sec = (lambda q: q * 60 / bpm) if tm is None else tm.beats_to_seconds
        zero, ends, last = sec((from_bar - 1) * meter), {}, None
        for a, z in sorted(spans):
            if last is not None and a - last >= rest:
                ends[last] = a
            last = z if last is None else max(last, z)
        if last is not None:
            ends[last] = last + 4 * meter
        x, sr = analysis.load(self.cfg.check_path(audio_path, must_exist=True))
        bars = {round(sec(z) - zero, 2): round(z / meter + 1, 2) for z in ends}
        r = compare.phrase_ends(x, sr, [(sec(z) - zero, sec(a) - sec(z)) for z, a in ends.items()])
        for e in r["all"]:
            e["bar"] = bars[e["s"]]
        n = len(r["torn_off"])
        return {"level": Level.AUDIO_VERIFIED.value, "from_bar": from_bar, **r, "problems": [f"{n} of {r['ends']} phrases break off (up to {r['torn_off'][0]['fall_db']:.0f} dB within 0.35 s). Longer release; or an echo on this voice that is ducked while it plays and comes up behind it. An echo that stays inaudible is held down by "
                "the tail of a reverb before it: higher ducker threshold, less attenuation. If only one place is torn off, look for a jump of the volume curve there (cubase_archive_read, jumps)"] if n else [], "note": "measured on the track alone: in the mix other voices can cover an end. A stop can be wanted"}

    @op("audio", "Make an MP3 of an exported WAV for listening elsewhere; the file is read back.")
    def audio_encode_mp3(self, path: str, name: str = "") -> dict:
        import soundfile as sf
        from .audio.analysis import load
        src = self.cfg.check_path(path, must_exist=True)
        x, sr = load(src)
        out = self.cfg.ws / "exports" / f"{Path(name).stem if name else src.stem}.mp3"
        if out.exists():
            raise ValueError(f"{out.name} exists already: give another name")
        if abs(x).max() > 1:
            raise ValueError("the WAV goes above 0 dBFS and would clip in the MP3: lower the main output and export again")
        sf.write(str(out), x[:, :2], sr, format="MP3", subtype="MPEG_LAYER_III")
        y, sr2 = load(out)
        vr = VerificationResult("audio_encode_mp3")
        vr.add_check("length", abs(len(y) / sr2 - len(x) / sr) < .2, [round(len(x) / sr, 2), round(len(y) / sr2, 2)])
        vr.add_check("sounds", abs(y).max() > 1e-4, None)
        return {"mp3": str(out), "seconds": round(len(y) / sr2, 1), "kilobytes": out.stat().st_size // 1024, "verification": vr.finish(Level.AUDIO_VERIFIED).as_dict()}

    @op("cubase", "Put audio exported from Cubase into a package (MIXING_STEMS): folder = one export with 'Multiple'. Files are matched to project tracks by name.")
    def cubase_export_stems(self, folder: str) -> dict:
        from .audio.stems import find
        files, main = find(self._stem_dir(folder))
        names = {t.name for t in self._p().tracks}
        stems = {n: {"wet": str(f)} for n, f in files.items() if n in names}
        if not stems:
            raise ValueError(f"no file belongs to a track of the project. Files: {sorted(files)}, tracks: {sorted(names)}")
        r = self.cubase_export_project("MIXING_STEMS", stems=stems, reference_mix=str(main) if main else None)
        return {**r, "files_without_track": sorted(set(files) - set(stems)), "tracks_without_file": sorted(names - set(stems))}

    @op("workflow", "MIX THE PIECE. Call it when the user says «микшируем», «сводим», «сведи», «сведение», 'mix it' or 'mixdown'. The whole pass on an export of all tracks from Cubase, in five steps: phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics. Returns the "
        "findings, a treatment for every track in the order of its chain, and `process`: the steps to follow in Cubase. Without folder only the process. before = the export from before the treatment: proves what changed and warns of lost level, flattened peaks, new clipping. "
        "inside = tracks that already sound inside an exported group. roles = {track: lead | counter | pad | drone | bass | rhythm...} gives fader moves too. sound_profile = 'profile/sub-profile' also compares the mix with the finished pieces of an album. Reads files only, 1-3 minutes per export of a long song.", high_level=True)
    def workflow_mix_project(self, folder: Optional[str] = None, before: Optional[str] = None, from_bar: int = 1, sections: Optional[list[dict]] = None, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None, inside: Optional[list[str]] = None,
                             roles: Optional[dict[str, str]] = None, style: Optional[str] = None, sound_profile: Optional[str] = None) -> dict:
        from .audio import mixdown
        if folder is None:
            if before is not None:
                raise ValueError("folder = the new export, before = the old one")
            return {"status": "PLAN_ONLY", "process": mixdown.PROCESS, "how_to_export": EXPORT}
        secs = self._sections(sections, from_bar, bpm, meter, tempo)[0]
        if sound_profile:
            self._shelf().read(*(x or None for x in sound_profile.partition("/")[::2]))  # a wrong name is told before the long work
        m = mixdown.measure(self._stem_dir(folder), secs)
        r = mixdown.session(m, inside or [])
        known = {**({t.name: t.role for t in self.project.tracks} if self.project else {}), **(roles or {})}
        an = {"stems": {n: {"role": known[n], "integrated_lufs": p["lufs"], "silent": False} for n, p in m["tracks"].items() if n in known and not p["silent"]}}
        moves = []
        if an["stems"]:
            plan = self.mixing_create_plan(an, style or (next(iter(self.project.style), "dark_ambient") if self.project else "dark_ambient"))
            moves = [{"track": x["stem"], "by_db": x["db"], "why": x["why"]} for x in plan["moves"] if x["action"] == "gain"]
        out = {"level": Level.AUDIO_VERIFIED.value, "sections": [s["name"] for s in m["sections"]], **r, "fader_moves": moves}
        if before is not None:
            out["proof"] = mixdown.proof(m, mixdown.measure(self._stem_dir(before), m["sections"]))
        if sound_profile:
            from .audio.sound_profile import mix_numbers, scan
            from .audio.stems import find
            main = find(self._stem_dir(folder))[1]
            out["against_profile"] = self._against(sound_profile, mix_numbers(scan([main]))) if main else {"profile": sound_profile, "missing": "no Stereo Out in this export"}
        return {**out, "process": mixdown.PROCESS, "note": "measured on the files: places to treat, not taste. Fader moves are averages per role; a balance the user has made stays unless they ask"}
    @op("verification", "Which tracks are silent in an export from Cubase, and which tracks of the project are missing in it. folder = one export with 'Multiple'.", high_level=True)
    def verify_tracks_audible(self, folder: str) -> dict:
        from .audio.analysis import load
        from .audio.stems import find
        files, _ = find(self._stem_dir(folder))
        peaks = {}
        for n, f in files.items():
            x, _sr = load(f)
            peaks[n] = float(abs(x).max()) if len(x) else 0.0
        need = [t.name for t in self.project.tracks if t.role != "harmony_guide" and t.clips] if self.project else []
        silent = [n for n, p in peaks.items() if p < 1e-4]
        missing = [n for n in need if n not in files]
        return {"ok": not silent and not missing, "silent": silent, "missing": missing, "audible": [n for n in files if n not in silent], "how_to_export": EXPORT,
                "reasons_to_check": ["muted or not soloed", "no instrument or no sound loaded", "wrong MIDI channel", "output not routed to Stereo Out", "sample library offline"] if silent or missing else []}
