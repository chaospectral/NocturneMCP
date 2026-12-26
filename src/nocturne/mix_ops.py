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
        if tempo and bpm is not None:
            raise ValueError("bpm or tempo, not both")
        if tempo:
            from .export.tempo_track import tempo_map
            tm = tempo_map(tempo, meter)
        elif bpm is None and self.project is not None:
            tm = self.project.tempo_map
        else:
            return lambda bar: (bar - from_bar) * meter * 60 / (bpm or 120)
        zero = tm.beats_to_seconds(tm.bar_to_beat(from_bar))
        return lambda bar: tm.beats_to_seconds(tm.bar_to_beat(bar)) - zero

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
        "fades get flat), a voice that sinks behind a heavier pad, flat tops. folder = new export, before = old one; from_bar, before_from_bar = the bars where they begin; sections as in mixing_check_stems; tempo = [{bar, bpm}] when it changes, the same in both exports. Reads files only.", high_level=True)
    def mixing_compare_exports(self, folder: str, before: str, sections: Optional[list[dict]] = None, from_bar: int = 1, before_from_bar: Optional[int] = None, tracks: Optional[list[str]] = None, bpm: Optional[float] = None, meter: int = 4, tempo: Optional[list[dict]] = None) -> dict:
        from .audio.compare import compare
        secs, _ = self._sections(sections, from_bar, bpm, meter, tempo)
        if not secs:
            raise ValueError("sections = [{name, from_bar, to_bar}] are needed when the project has none")
        last = max([s["to_bar"] for s in sections] if sections else [self.project.tempo_map.beat_to_bar(b.end - 1e-6)[0] for b in self.project.blocks])
        at = self._clock(from_bar if before_from_bar is None else before_from_bar, bpm, meter, tempo)
        r = compare(self._stem_dir(folder), self._stem_dir(before), secs, self._bar_times(from_bar, last, bpm, meter, tempo), at(from_bar), tracks)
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

    @op("workflow", "Mix pass on audio exported from Cubase: check, analyse, plan. roles = {track: lead | counter | pad | drone | bass | rhythm...} (default: roles of the project). Returns fader moves for "
        "mixing_apply and EQ advice; changes nothing itself.", high_level=True)
    def workflow_mix_project(self, folder: str, from_bar: int = 1, roles: Optional[dict[str, str]] = None, style: Optional[str] = None) -> dict:
        from .audio.stems import find
        files, _ = find(self._stem_dir(folder))
        known = {t.name: t.role for t in self.project.tracks} if self.project else {}
        r = self.mixing_check_stems(folder, from_bar) if self.project else self.mixing_check_stems(folder, from_bar, bpm=120)
        use = {n: {"path": str(f), "role": (roles or {}).get(n) or known.get(n, "other")} for n, f in files.items() if not r["tracks"][n]["silent"]}
        an = self.mixing_analyze(use)
        plan = self.mixing_create_plan(an, style or (next(iter(self.project.style), "dark_ambient") if self.project else "dark_ambient"))
        moves = [{"track": m["stem"], "by_db": m["db"], "why": m["why"]} for m in plan["moves"] if m["action"] == "gain"]
        return {"check": r, "analysis": an, "plan": plan, "fader_moves": moves, "next": "the targets are averages per role, not taste: show them, change what the user wants, then mixing_apply. After it export and check again"}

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
