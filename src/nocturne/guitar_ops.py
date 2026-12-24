"""Guitar for Cubase: the riff engine (gie), its way into the open project, a test of the articulations of a guitar library, and a guitar sound as audio."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal, Optional

from .ir.model import CCEv, Clip, NoteEv, Track
from .registry import op

SHORT = .0625  # beats: a shorter key switch would get lost when Cubase records it
STAGES = [  # what the chain does, in words and numbers that any amp or EQ plug-in understands
    {"stage": "amp", "find": ["amp", "guitar", "saturation"], "set": "low cut before the gain 80-110 Hz, soft asymmetric clipping, mid 650 Hz -2 dB (lead +1), treble 2.8 kHz -1 dB"},
    {"stage": "cabinet", "find": ["cabinet", "cab", "impulse"], "set": "steep low-pass 5-5.5 kHz, presence peak 2.2 kHz +2.5 dB, body peak 110 Hz +2 dB. Exactly one cabinet: switch it off in the library or in the amp"},
    {"stage": "eq", "find": ["eq"], "set": "high-pass 110 Hz (8 strings 70 Hz), low-pass 7 kHz; colder: low shelf 300 Hz down and 4 kHz (Q 0.9) up by about the same amount"},
    {"stage": "chorus", "find": ["chorus", "modulation"], "set": "0.18 Hz, 9 ms with 3 ms depth, left and right about 120 degrees apart, 22 % wet; none on fast distorted rhythm guitars"},
    {"stage": "room", "find": ["reverb", "delay"], "set": "on FX channels, not as inserts; rhythm guitars dry, lead 10-20 %"}]


class GuitarOps:
    # ================================================================== the engine
    @op("guitar", "Guitar engine (GIE): genres, tunings, known instruments, what it needs. It writes playable riffs, counterpoint, tapping solos and drums as MIDI.", high_level=True)
    def gie_capabilities(self) -> dict:
        from .gie.core import GENRES, TUNINGS
        from .gie.instruments import PROFILES
        from .gie.sound import TONES
        return dict(version="0.2.0", genres=sorted(GENRES), tunings=TUNINGS, profiles={k: v for k, v in PROFILES.items() if k in ("hydra", "odin2", "odin2_keys", "custom")},
                    per_track_guitar_mapping=True, meter="4/4", tempo="45-240 constant", tones=list(TONES),
                    order=["gie_studio_maps", "gie_test_articulations + export + gie_measure_articulations", "gie_generate", "gie_to_project", "cubase_live_apply"])

    @op("guitar", "Key switch maps of Hydra and Odin II as observed in their windows. They count as unproved until gie_measure_articulations was run on the exported audio.", high_level=True)
    def gie_studio_maps(self) -> dict:
        from .gie.instruments import odin_slide_profile, studio_rules
        return dict(odin_repick=dict(source="untitled(6).wav", attacks=16, ks=24, midi=64, bpm=80, velocity=94, step_ticks=90, gate_ticks=70, ppq=480, ks19_held_attacks=1, ks19_short_attacks=1, config="odin_repick_bars"),
                    unison_test=dict(verified=False, octave_verified=True, tremolo_verified=False, mode="opt_in", source="untitled(5).wav", odin_calibration="Guitar1_B_SWIFT_OFF_DROP_OFF", instrument="odin2_keys",
                                     parameter="odin_note_shift", default=0, test=12, hydra=0, keyswitch_shift=0),
                    odin2_slide_measurements=odin_slide_profile(), odin2_keys=studio_rules("odin2_keys"), odin2=studio_rules("odin2"), hydra=studio_rules("hydra"),
                    evidence="Hydra 3.5 Articulations and Odin II Guitar 1 INFO Swift ON/OFF, calibration B", audio_verified=False, odin2_keyswitch_numbers_verified=False, reported_indicator_notes=[22, 27],
                    keys_demo="examples/Hydra_OdinII_042.json", demo="examples/Hydra_OdinII_041.json")

    def _gie_path(self, path: str) -> Path:
        root = (self.cfg.ws / "gie").resolve()
        root.mkdir(parents=True, exist_ok=True)
        p = (root / path).resolve()
        if not p.is_relative_to(root) or not root.is_relative_to(self.cfg.ws.resolve()):
            raise ValueError("Outside workspace/gie")
        return p

    @op("guitar", "Generate a guitar package: MIDI per track, with key switches and as clean MIDI for a Cubase Expression Map, tables of the articulations. Paths under workspace/gie. Preview unless confirmed. "
        "bpm in the config = tempo of the Cubase project. Next: gie_to_project.", high_level=True)
    def gie_generate(self, config_path: str, output_dir: str, confirmed: bool = False) -> dict:
        from .gie.export import make_package
        p = self._gie_path(config_path)
        if p.stat().st_size > 1000000:
            raise ValueError("Oversized config")
        return make_package(json.loads(p.read_text(encoding="utf-8-sig")), self._gie_path(output_dir), not confirmed, p.parent)

    @op("guitar", "Check the files of a guitar package against their hashes. Says nothing about playback.", high_level=True)
    def gie_verify_package(self, output_dir: str) -> dict:
        from .gie.export import verify_package
        return verify_package(self._gie_path(output_dir))

    @op("guitar", "Peak, level, clipping and first onset of a PCM WAV in workspace/gie.")
    def gie_analyze_wav(self, wav_path: str) -> dict:
        from .gie.audio import analyze
        return analyze(self._gie_path(wav_path))

    # ================================================================== into the Cubase project
    @op("guitar", "Put the tracks of a guitar package into the current project from at_bar on. route=keyswitches: MIDI with key switches and controllers; route=expression_map: clean MIDI, the articulations are set in the "
        "Key Editor from the tables (never both on one track, or switches come twice). tracks = {package track: project track} (default: guitars and drums, same names). Existing notes there stop it unless replace=true. "
        "Then cubase_live_apply writes them into the project open in Cubase and compares every note.", high_level=True)
    def gie_to_project(self, output_dir: str, route: Literal["keyswitches", "expression_map"] = "keyswitches", at_bar: int = 1, tracks: Optional[dict[str, str]] = None, replace: bool = False) -> dict:
        from .gie.export import verify_package
        from .midi.smf import read_smf
        out = self._gie_path(output_dir)
        if not verify_package(out)["hashes_ok"]:
            raise ValueError("the package was changed after it was made: generate it again")
        man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        p, tm = self._p(), self._p().tempo_map
        a, bars = tm.bar_to_beat(at_bar), man["bars"]
        z = tm.bar_to_beat(at_bar + bars)
        if at_bar < 1 or abs(z - a - 4 * bars) > 1e-6 or any(s.num != 4 or s.den != 4 for s in tm.time_sigs if at_bar <= s.bar < at_bar + bars):
            raise ValueError("the package is in 4/4, these bars of the project are not")
        if any(abs(tm.bpm_at(b) - man["bpm"]) > .01 for b in (a, z - 1e-3)) or any(a < q.beat < z for q in tm.points):
            raise ValueError(f"the package was made for {man['bpm']} BPM: generate it with the tempo of the project ({tm.bpm_at(a):g}), gaps and playability depend on it")
        want = tracks or {n: n for n, t in man["tracks"].items() if t["role"] in ("guitar", "drums")}
        unknown = [n for n in want if n not in man["tracks"]]
        if unknown or len(set(want.values())) != len(want):
            raise ValueError(f"unknown package tracks {unknown} or two onto one track. In the package: {list(man['tracks'])}")
        src = {t["name"]: t for t in read_smf(out / ("all_tracks.mid" if route == "keyswitches" else "Cubase_Expression_Tracks.mid"))["tracks"]}
        found = {dst: next((t for t in p.tracks if dst in (t.id, t.name)), None) for dst in want.values()}
        full = [d for d, t in found.items() if t and any(a - 1e-6 <= c.start + n.start < z - 1e-6 for c in t.clips for n in c.notes)]
        if full and not replace:
            raise ValueError(f"bars {at_bar}-{at_bar + bars - 1} are not empty on {full}: other tracks, another bar, or replace=true")
        backup, rows = self._backup_ir("before_guitar"), []
        for name, dst in want.items():
            s, info = src[name], man["tracks"][name]
            t = found[dst]
            if t is None:
                t = Track(name=dst, role="rhythm" if info["role"] == "drums" else info["role"], order=max([x.order for x in p.tracks] + [-1]) + 1, midi_channel=s["notes"][0]["channel"] if s["notes"] else 0)
                p.tracks.append(t)
            for c in t.clips:
                c.notes = [n for n in c.notes if not a - 1e-6 <= c.start + n.start < z - 1e-6]
                c.cc = [e for e in c.cc if not a - 1e-6 <= c.start + e.time < z - 1e-6]
            t.clips = [c for c in t.clips if c.notes or c.cc or c.pitch_bend or c.programs or c.aftertouch]
            notes = [NoteEv(**n) for n in s["notes"]]
            short = [n for n in notes if n.duration < SHORT]
            for n in short:
                n.duration = SHORT
            t.clips.append(Clip(name=f"{name} (GIE)", start=a, length=z - a, notes=notes, cc=[CCEv(**e) for e in s["cc"]], source="user", locked=True, generator={"engine": "gie", "package": out.name, "route": route}))
            rows.append({"track": t.name, "notes": len(notes), "controllers": len(s["cc"]), "switches_lengthened": len(short), "new_track": found[dst] is None,
                         **({"articulations": str(out / info["expression_map"]["articulation_events"]), "slots": str(out / info["expression_map"]["slot_setup"])} if route == "expression_map" and "expression_map" in info else {})})
        p.record("gie_to_project", f"{out.name} at bar {at_bar}", [t.id for t in p.tracks if t.name in want.values()])
        self._save()
        return {"bars": [at_bar, at_bar + bars - 1], "route": route, "tracks": rows, "backup": backup, "package_status": man["status"],
                "next": ["new tracks: add them in Cubase under the same names with the guitar library", "cubase_live_apply"] +
                        (["Expression Map: make the slots from the slots table (Expression Map Setup), then set the articulations from the table in the Key Editor"] if route == "expression_map" else [])}

    # ================================================================== is the map right?
    @op("guitar", "Make a MIDI test that plays every articulation of a guitar library on a few notes (instrument = hydra | odin2 | odin2_keys, or your own map {articulation: rule}). The user puts it on the track and exports the "
        "audio, gie_measure_articulations then shows which switches really do something. bpm = tempo of the Cubase project.")
    def gie_test_articulations(self, instrument: str = "custom", mapping: Optional[dict[str, dict]] = None, pitches: Optional[list[int]] = None, bpm: float = 120, channel: int = 1) -> dict:
        from .gie.core import compile_guitar, event
        from .gie.instruments import studio_rules
        rules = mapping or studio_rules(instrument)
        pitches = pitches or [40, 52, 64]
        if not 1 <= len(pitches) <= 6 or not all(0 <= p <= 127 for p in pitches) or not 1 <= channel <= 16 or not 45 <= bpm <= 240:
            raise ValueError("1-6 pitches, channel 1-16, bpm 45-240")
        arts = (["picked"] if "picked" in rules else []) + [a for a in rules if a != "picked"]
        beat = 60 / bpm
        first, step, held = int(-(-.5 // beat)), int(-(-2.5 // beat)), 1.0  # whole beats, so the test sits on the grid
        ev, plan = [], []
        for i, (art, pitch) in enumerate((x, y) for x in arts for y in pitches):
            t = first + i * step
            ev.append(event(t * 480, round(held / beat * 480), pitch, 100, art))
            plan.append({"kind": "single", "art": art, "pitches": [pitch], "start_s": t * beat, "off_s": t * beat + held, "window_end_s": (t + step) * beat - .1, "velocity": 100})
        notes, cc = compile_guitar(ev, {a: {**r, "allow_during_previous": True, "overlap_ticks": 0} for a, r in rules.items()}, False)
        if cc:
            raise ValueError("maps with controllers cannot be tested this way yet: only key switches and velocity")
        hits = [{"pitch": n["pitch"], "start": n["tick"] / 480, "duration": max(n["duration"] / 480, SHORT), "velocity": n["velocity"], "channel": channel - 1} for n in notes]
        return {**self._test_save("Guitar_test", {"length_s": (first + len(plan) * step) * beat, "tempo_bpm": bpm, "events": plan, "notes": hits}, bpm, channel, role="guitar", rules=rules, instrument=instrument),
                "articulations": arts, "pitches": pitches}

    @op("guitar", "Measure the exported audio of gie_test_articulations: does each articulation sound, on which pitch, how long and how bright, and does it differ from 'picked'? A switch that changes nothing is "
        "reported. A difference proves the switch does something, not that the name is right: listen.")
    def gie_measure_articulations(self, plan_id: str, audio_path: str) -> dict:
        import numpy as np
        from .audio.analysis import db, load, pitch_track, spectral_features
        from .production import alignment
        d = self._test_load(plan_id)
        if "rules" not in d:
            raise ValueError("this is not an articulation test")
        x, sr = load(self.cfg.check_path(audio_path, must_exist=True))
        al = alignment(x, sr, d["plan"])
        top, rows = float(np.abs(x).max()), {}
        for e in d["plan"]["events"]:
            y = x[round(e["start_s"] * sr):round(e["window_end_s"] * sr)]
            peak = float(np.abs(y).max()) if len(y) else 0.0
            r = {"pitch": e["pitches"][0], "peak_db": round(db(peak), 1), "sounds": peak > top * .01}
            if r["sounds"]:
                n = sr // 100
                env = np.sqrt((y[:len(y) // n * n].reshape(-1, n * y.shape[1]) ** 2).mean(1))
                r["length_s"] = round(float(np.where(env > env.max() * .1)[0][-1] + 1) / 100, 2)
                r["centroid_hz"] = round(spectral_features(y, sr)["centroid_hz"])
                f = pitch_track(y[:sr], sr)["f0_hz"]
                r["semitones_off"] = round(69 + 12 * float(np.log2(f / 440)) - r["pitch"], 1) if f else None
            rows.setdefault(e["art"], []).append(r)
        base = {r["pitch"]: r for r in rows.get("picked", [])}
        out = {}
        for art, rs in rows.items():
            silent = [r["pitch"] for r in rs if not r["sounds"]]
            same = [r for r in rs if art != "picked" and r["sounds"] and (b := base.get(r["pitch"])) and b["sounds"] and abs(r["length_s"] - b["length_s"]) < .06
                    and abs(r["centroid_hz"] / max(1, b["centroid_hz"]) - 1) < .05 and abs(r["peak_db"] - b["peak_db"]) < .7]
            out[art] = {"verdict": "REFERENCE" if art == "picked" else "SILENT" if len(silent) == len(rs) else "NO_DIFFERENCE" if base and len(same) == len(rs) - len(silent) else "DIFFERENT" if base else "SOUNDS",
                        "silent_pitches": silent, "notes": rs}
        return {"level": "AUDIO_VERIFIED", "instrument": d["instrument"], "alignment": al, "articulations": out, "suspicious": [a for a, v in out.items() if v["verdict"] in ("SILENT", "NO_DIFFERENCE")],
                "next": "listen to the test, then confirm the map in the config (confirmed, source, preset, version, tuning_confirmed)"}

    # ================================================================== sound
    @op("guitar", "Render a guitar part to audio without a plug-in, as a sketch: plucked strings, then amp, cabinet, EQ and chorus. Source: a track of the current project, or package_dir (all guitar tracks of a package, with palm "
        "mutes and harmonics). tone = clean | crunch | high_gain, changes = single values. Writes dry and processed WAV files from bar 1 for an audio track in Cubase.")
    def guitar_render(self, track: Optional[str] = None, package_dir: Optional[str] = None, tone: str = "clean", changes: Optional[dict[str, float]] = None, seed: int = 1) -> dict:
        import numpy as np
        import soundfile as sf
        from .gie import sound
        if bool(track) == bool(package_dir):
            raise ValueError("give either track or package_dir")
        p = sound.tone(tone, changes)
        parts: dict[str, tuple[list[dict], float]] = {}
        if track:
            t, tm = self._p().track(track), self._p().tempo_map
            at = [(c.start + n.start, n) for c in t.clips for n in c.notes]
            parts[t.name] = ([{"start_s": tm.beats_to_seconds(b), "length_s": tm.beats_to_seconds(b + n.duration) - tm.beats_to_seconds(b), "pitch": n.pitch, "velocity": n.velocity} for b, n in at], 0.0)
        else:
            d = self._gie_path(package_dir)
            man, ev = (json.loads((d / f).read_text(encoding="utf-8")) for f in ("manifest.json", "events.json"))
            s = 60 / man["bpm"] / man["ppq"]
            for name, info in man["tracks"].items():
                if info["role"] == "guitar" and ev[name]:
                    parts[name] = ([{"start_s": n["tick"] * s, "length_s": n["duration"] * s, "pitch": n["pitch"], "velocity": n["velocity"], "art": n["art"]} for n in ev[name]], info["pan"])
        folder = self.cfg.ws / "audio" / "guitar"
        folder.mkdir(parents=True, exist_ok=True)
        files = []
        for i, (name, (notes, pan)) in enumerate(parts.items()):
            dry = sound.render(notes, seed=seed + i)
            wet = sound.chain(dry, sound.SR, p)
            row = {"track": name, "notes": len(notes), "pan": pan}
            for kind, y in (("Dry", dry), ("Processed", wet)):
                peak = float(np.abs(y).max())
                y = y * (.5 / peak)  # -6 dBFS
                f = folder / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', name)}_{kind}.wav"
                k = 2
                while f.exists():
                    f, k = f.with_name(f"{re.sub(r'(_v[0-9]+)?$', '', f.stem)}_v{k}.wav"), k + 1
                sf.write(str(f), y, sound.SR, subtype="PCM_24")
                row[kind.lower()] = str(f)
            files.append(row)
        return {"files": files, "tone": p, "sample_rate": sound.SR, "next": "File > Import > Audio File at bar 1 of an audio track; pan as listed. For the real sound use a guitar library or a player and guitar_tone_plan",
                "note": "a synthetic sketch; peak set to -6 dBFS, not judged by ear"}

    @op("guitar", "Send a dry guitar recording (DI, exported from Cubase) through amp, cabinet, EQ and chorus into a new WAV. tone = clean | crunch | high_gain, changes = single values, stages = part of [amp, cab, eq, chorus]. "
        "The source file stays.")
    def guitar_process_audio(self, path: str, tone: str = "clean", changes: Optional[dict[str, float]] = None, stages: Optional[list[Literal["amp", "cab", "eq", "chorus"]]] = None) -> dict:
        import numpy as np
        import soundfile as sf
        from .audio.analysis import db, load
        from .gie import sound
        src = self.cfg.check_path(path, must_exist=True)
        x, sr = load(src)
        if len(x) > sr * 1200 or x.shape[1] > 2:
            raise ValueError("mono or stereo, up to 20 minutes")
        if not len(x) or np.abs(x).max() < 1e-4:
            raise ValueError("the audio is silent")
        x = x if x.shape[1] == 2 else np.repeat(x, 2, 1)
        y = sound.chain(x, sr, sound.tone(tone, changes), tuple(stages or ("amp", "cab", "eq", "chorus")))
        folder = self.cfg.ws / "audio" / "guitar"
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"{src.stem}_{tone}.wav"
        if out.exists():
            raise ValueError(f"{out} exists already: rename it first")
        peak = float(np.abs(y).max())
        sf.write(str(out), y * min(1.0, .89 / peak), sr, subtype="PCM_24")
        return {"file": str(out), "peak_db_before_and_after": [round(db(float(np.abs(x).max())), 1), round(db(min(peak, .89)), 1)], "seconds": round(len(y) / sr, 2)}

    @op("guitar", "How to build the guitar sound with inserts in Cubase: amp, cabinet, EQ, chorus, room with starting values. search=true also lists matching plug-ins installed in Cubase, third party first. Load and set them with "
        "plugin_load and plugin_set_parameters.")
    def guitar_tone_plan(self, search: bool = False) -> dict:
        stages = [dict(s) for s in STAGES]
        if search:
            for s in stages:
                seen: dict[str, dict] = {}
                for q in s["find"]:
                    for x in self.plugin_scan(q, "effect", limit=60)["plugins"]:
                        seen.setdefault(x["name"], {k: x[k] for k in ("name", "vendor", "categories")})
                s["installed"] = sorted(seen.values(), key=lambda x: ("steinberg" in (x["vendor"] or "").lower(), x["name"]))[:25]
        return {"stages": stages, "note": "starting values from the chain of guitar_process_audio, not measured on your plug-ins: set, export, compare with audio_compare"}
