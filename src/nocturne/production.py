"""Measured sounds: a test MIDI file goes into Cubase, the exported audio comes back and is measured. Roles with a measured sound form the palette of a composition."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from itertools import combinations
from pathlib import Path
from typing import Optional

from .audio.timbre import constraints
from .ezdrummer import EZDrums, midi_file
from .registry import op

BANDS = ["<40", "40-80", "80-160", "160-320", "320-640", "640-1280", "1280-2560", "2560-5120", "5120-10240", ">10240"]


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def spectrum(path):
    """(hash of the samples, share of the energy per octave band); refuses silent files."""
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(path) as f:
        if f.samplerate < 8000 or f.channels > 8 or f.frames > f.samplerate * 900:
            raise ValueError("Unsupported test length, channel count or sample rate")
        freq = np.fft.rfftfreq(4096, 1 / f.samplerate)
        edges = [0, 40, 80, 160, 320, 640, 1280, 2560, 5120, 10240, 1e6]
        power = np.zeros(len(freq))
        total = 0.
        sha = hashlib.sha256()
        for block in f.blocks(blocksize=4096, fill_value=0, always_2d=True):
            sha.update(block.tobytes())
            total += float((block ** 2).sum())
            power += (np.abs(np.fft.rfft(block * np.hanning(4096)[:, None], axis=0)) ** 2).mean(axis=1)
        if not np.isfinite(total) or not f.frames or total / (f.frames * f.channels) < 1e-10 or not power.sum():
            raise ValueError("Silent or invalid audio")
        return sha.hexdigest(), np.histogram(freq, bins=edges, weights=power)[0] / power.sum()


def interaction(vectors: dict) -> list[dict]:
    import numpy as np
    out = []
    for a, b in combinations(vectors, 2):
        both = np.minimum(vectors[a], vectors[b])
        out.append({"roles": [a, b], "overlap": round(float(both.sum()), 4), "dominant_shared_band": BANDS[int(both.argmax())], "review": bool(both.sum() >= .72)})
    return out


def alignment(x, sr: int, plan: dict) -> dict:
    """Does this audio really begin where the test begins, and run at its tempo? Otherwise every number would belong to another note."""
    import numpy as np
    n = max(1, sr // 100)
    y = np.sqrt((x[:len(x) // n * n].reshape(-1, n * x.shape[1]) ** 2).mean(1))
    top = float(y.max()) if y.size else 0.0
    if top < 1e-5:
        raise ValueError("Silent instrument: check instrument, sound, mute, MIDI channel and output, then export again")
    if y.size / 100 < plan["events"][-1]["off_s"]:
        raise ValueError(f"the audio has {y.size / 100:.1f} s, the test needs {plan['length_s']:.1f} s: put the right locator behind its end")
    if y[:45].max() > top * .01:
        raise ValueError("there is sound before the first note of the test: export from the bar where the test begins, with only this track sounding")
    # Where the notes should begin, stretched by every plausible wrong tempo: does the sound really rise there, and does another tempo fit better?
    lv = np.log10(np.maximum(y, top * 1e-4))
    rise = np.clip(np.concatenate([np.zeros(5), lv[10:] - lv[:-10], np.zeros(5)]), 0, 1)
    rise = np.stack([np.roll(rise, k) for k in range(-4, 5)]).max(0)
    at = np.array([e["start_s"] for e in plan["events"]])
    first = float(np.argmax(y > top * .01)) / 100
    s = np.concatenate([[1.0], np.arange(.5, 2, .0005)])
    pos = np.round((first + (at - at[0]) * s[:, None]) * 100).astype(int)
    score = np.where(pos < rise.size, rise[np.minimum(pos, rise.size - 1)], 0).mean(1)
    best = int(score.argmax())
    if score[best] < .3:
        return {"proved": False, "note": "tails cover the note beginnings: start and tempo of the export could not be checked"}
    if score[0] < .6 * score[best]:
        raise ValueError(f"the notes drift against the test: the project seems to run at about {plan['tempo_bpm'] / s[best]:.1f} BPM instead of {plan['tempo_bpm']:g}. Make the test again with the tempo of the Cubase project")
    return {"proved": True, "notes_begin_late_by_s": round(first - float(at[0]), 2)}


class Production(EZDrums):
    # ---- test files, shared with the drums
    def _test_dir(self) -> Path:
        d = self.cfg.ws / "soundtests"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _test_file(self, name: str, suffix: str) -> Path:
        if not re.fullmatch(r"[\w .()-]+", name) or ".." in name:
            raise ValueError(f"unknown test or result '{name}'")
        f = self._test_dir() / f"{name}{suffix}"
        return f

    def _test_save(self, label: str, plan: dict, bpm: float, channel: int, **meta) -> dict:
        r = midi_file(self.cfg.ws, plan["notes"], bpm, channel, label)
        plan_id = f"{label}_{uuid.uuid4().hex[:8]}"
        self._test_file(plan_id, ".plan.json").write_text(json.dumps({"plan_id": plan_id, "plan": plan, "channel": channel, **meta}, ensure_ascii=False), encoding="utf-8")
        return {"status": "MANUAL_ACTION_REQUIRED", "plan_id": plan_id, "midi": r["path"], "bpm": bpm, "hits": len(plan["notes"]), "seconds": round(plan["length_s"], 1),
                "steps": [f"Cubase must run at {bpm:g} BPM. Cursor on a free bar line, File > Import > MIDI File, put the part on the track with the instrument",
                          f"Solo this track, effects as they shall be measured. Locators from the beginning of the part to at least {plan['length_s']:.0f} s behind it",
                          "File > Export > Audio Mixdown, this one channel, WAV", "then remove the test part (Ctrl+Z)"]}

    def _test_load(self, plan_id: str) -> dict:
        f = self._test_file(plan_id, ".plan.json")
        if not f.exists():
            raise ValueError(f"no test '{plan_id}'. Known: {[x.name.removesuffix('.plan.json') for x in sorted(self._test_dir().glob('*.plan.json'))[-10:]]}")
        return json.loads(f.read_text(encoding="utf-8"))

    def _test_profile(self, plan: dict, audio_path: str, name: str) -> tuple[dict, dict, str]:
        from .audio.analysis import load
        from .audio.timbre import profile_from_render
        f = str(self.cfg.check_path(audio_path, must_exist=True))
        x, sr = load(f)
        al = alignment(x, sr, plan)
        prof = profile_from_render(f, plan, name)
        if prof.get("silent"):
            raise ValueError("Silent instrument")
        return prof, al, spectrum(f)[0]

    def _test_keep(self, plan_id: str, role: str, prof: dict, sha: str, choose: bool, track: Optional[str], slot: int) -> str:
        """Store the result; choose=True makes it the sound of this role in the current project."""
        result = f"{plan_id}_{Path(prof['source_render']).stem}"
        result = re.sub(r"[^\w .()-]+", "_", result)
        self._test_file(result, ".result.json").write_text(json.dumps({"role": role, "profile": prof}, ensure_ascii=False, default=str), encoding="utf-8")
        if choose and self.project:
            proof = {"pcm": sha, "profile": prof, "result": result}
            if track:
                proof.update(track=track, slot=slot, patch=self._patch(track, slot))
            self.memory.remember(self.project.id, "palette", role, proof)
            self.memory.remember(self.project.id, "timbre_profile", role, prof)
        return result

    def _patch(self, track: str, slot: int) -> str:
        scan = self.plugin_get_parameters(track, slot, limit=8192)
        if not scan["complete"]:
            raise ValueError("No complete parameter scan")
        return digest([scan["plugin"], [(p["index"], round(p["normalized"] or 0, 4)) for p in scan["params"]]])

    # ---- one instrument
    @op("sound_design", "Make a MIDI test for an instrument in Cubase (single notes in three registers and three strengths, short and repeated notes, chord, phrase). The user puts it on the track and exports the "
        "audio; sound_test_measure then measures it. bpm = tempo of the open Cubase project (default: current project). For drums: ezdrummer_midi.", high_level=True)
    def sound_test_midi(self, role: str, low: int = 36, high: int = 84, gap_s: float = 6, bpm: Optional[float] = None) -> dict:
        from .audio.timbre import test_plan
        if not role.strip() or not 0 <= low < high <= 127 or high - low < 12 or not 12 <= (low + high) // 2 <= 120 or not 1 <= gap_s <= 40:
            raise ValueError("Invalid role, pitch range or gap")
        bpm = bpm or (self.project.tempo_map.bpm_at(0) if self.project else 120)
        label = "Test_" + re.sub(r"\W+", "_", role)
        return self._test_save(label, test_plan((low, high), bpm, gap_s, 2.5), bpm, 1, role=role)

    @op("sound_design", "Measure the exported audio of a sound_test_midi test: attack, release, brightness, register, response to velocity, rules for composing. choose=true makes it the sound of the role in the "
        "current project (palette); choose=false keeps it as a candidate for sound_design_evaluate. cubase_track (and slot): also remember the plug-in settings, so that palette_status can notice changes. "
        "plugin and preset (their exact names), or the id from preset_search: keep the measurement in the preset catalogue for all projects.", high_level=True)
    def sound_test_measure(self, plan_id: str, audio_path: str, choose: bool = True, cubase_track: Optional[str] = None, slot: int = 0,
                           plugin: Optional[str] = None, preset: Optional[str] = None, preset_id: Optional[int] = None) -> dict:
        d = self._test_load(plan_id)
        if d.get("notes"):
            raise ValueError("this is a drum test: use ezdrummer_probe")
        listed = any(x is not None for x in (plugin, preset, preset_id))
        row = self._preset_resolve(preset_id, plugin, preset) if listed else None  # an unclear name is refused before the work
        prof, al, sha = self._test_profile(d["plan"], audio_path, d["role"])
        prof["role"] = d["role"]
        if listed:
            prof.update(plugin=row["plugin"] if row else plugin.strip(), preset=row["name"] if row else preset.strip())
        result = self._test_keep(plan_id, d["role"], prof, sha, choose, cubase_track, slot)
        kept = None
        if listed:
            cat = self._catalogue()
            new = row is None
            row = row or cat.add(plugin, preset)
            cat.add_measurement(row["id"], result, prof)
            if choose and self.project:
                proof = self.memory.recall(self.project.id, "palette", d["role"])[-1]["value"]
                cat.place(row["id"], self.project.title, cubase_track or "", d["role"], slot, patch=proof.get("patch"))
            kept = {"id": row["id"], "plugin": row["plugin"], "preset": row["name"], "new_in_catalogue": new}
        return {"level": "AUDIO_VERIFIED", "result": result, "catalogue": kept, "role": d["role"], "in_palette": bool(choose and self.project), "alignment": al,
                "release_truncated": prof.get("release_exceeds_capture"), "profile": {k: v for k, v in prof.items() if k != "constraints"}, "constraints": prof["constraints"]}

    @op("sound_design", "Compare measured sounds with the wanted kind of timbre and rank them. results = names returned by sound_test_measure or ezdrummer_probe (default: the chosen sound of the role). With track and slot "
        "of the plug-in in Cubase also the next small parameter changes for plugin_set_parameters; after them export and measure again and keep them only if the score rises.")
    def sound_design_evaluate(self, kind: str, role: str = "pad", results: Optional[list[str]] = None, track: Optional[str] = None, slot: int = 0) -> dict:
        from .compose.sound_design import TimbreSpec, evaluate, propose_moves
        from .plugins.intelligence import resolve_all
        spec = TimbreSpec.from_kind(kind, role)
        profs = {}
        for r in results or []:
            f = self._test_file(r, ".result.json")
            if not f.exists():
                raise ValueError(f"no result '{r}'")
            profs[r] = json.loads(f.read_text(encoding="utf-8"))["profile"]
        if not profs:
            rows = self.memory.recall(self._p().id, "palette", role)
            if not rows:
                raise ValueError(f"no measured sound for '{role}': sound_test_midi, then sound_test_measure")
            profs[rows[-1]["value"]["result"]] = rows[-1]["value"]["profile"]
        ranking = sorted(({"result": n, **evaluate(p, spec)} for n, p in profs.items()), key=lambda r: -r["score"])
        out = {"wanted": spec.as_dict(), "ranking": ranking, "best": ranking[0]["result"], "note": "the score says how well the measured numbers fit the kind, not whether it is beautiful"}
        if track:
            scan = self.plugin_get_parameters(track, slot, limit=8192)
            sem = resolve_all(scan["params"])
            out.update(plugin=scan["plugin"], proposals=propose_moves(spec, sem, profs[ranking[0]["result"]]), not_reachable=[k for k, v in sem.items() if not v])
        return out

    # ---- all roles together
    @op("palette", "Are the measured sounds of all roles still valid, and which of them fill the same range? Overlap is a hint to listen, not a verdict. check_cubase=true also compares the plug-in settings in Cubase "
        "with those at the measurement.", high_level=True)
    def palette_status(self, roles: list[str], reviewed_pairs: Optional[list[list[str]]] = None, check_cubase: bool = False) -> dict:
        if not roles or len(set(roles)) != len(roles):
            raise ValueError("Provide distinct required roles")
        records = {x["key"]: x["value"] for x in self.memory.recall(self._p().id, "palette")}
        errors, vectors, rules, unchecked = {}, {}, {}, []
        for role in roles:
            try:
                if role not in records:
                    raise ValueError("Not measured: sound_test_midi, then sound_test_measure" if role != "rhythm" else "Not measured: ezdrummer_midi, then ezdrummer_probe")
                x = records[role]
                prof = x["profile"]
                if prof.get("release_exceeds_capture"):
                    raise ValueError("The tail was cut off: repeat the test with a longer gap_s")
                if not prof.get("events_analyzed"):
                    raise ValueError("Missing measured events")
                sha, v = spectrum(prof["source_render"])
                if sha != x["pcm"]:
                    raise ValueError("The audio file changed since the measurement")
                if check_cubase:
                    if x.get("patch") is None:
                        unchecked.append(role)
                    elif self._patch(x["track"], x["slot"]) != x["patch"]:
                        raise ValueError("The plug-in has other settings now: measure again")
                vectors[role] = v
                rules[role] = constraints(prof, self._p().tempo_map.bpm_at(0))
            except Exception as e:  # noqa: BLE001 - every role gets its own reason
                errors[role] = str(e)
        matrix = interaction(vectors)
        pending = [r["roles"] for r in matrix if r["review"] and not any(set(a) == set(r["roles"]) for a in reviewed_pairs or [])]
        return {"PALETTE_READY": not errors and not pending, "errors": errors, "interaction": matrix, "review_together": pending, "constraints": rules,
                **({"settings_unknown": unchecked} if unchecked else {})}

    @op("workflow", "Composition written for measured sounds: refuses until every role of the style has one (sound_test_*, ezdrummer_*) and pairs that fill the same range were listened to (reviewed_pairs). "
        "For a sketch without measurements use composition_generate.", high_level=True)
    def workflow_create_complete_composition(self, title: str, style: str, root: Optional[str] = None, mode: Optional[str] = None, bars: int = 64, tempo: Optional[float] = None,
                                             sections: Optional[list[dict]] = None, seed: Optional[int] = None, roles: Optional[list[str]] = None, reviewed_pairs: Optional[list[list[str]]] = None) -> dict:
        from .compose.arrangement import STYLE_ROLES
        roles = roles or STYLE_ROLES.get(style, ["pad", "lead", "counter", "bass"])
        if not self.project:
            return {"PALETTE_READY": False, "required_roles": roles, "next": "project_create, then measure a sound per role"}
        status = self.palette_status(roles, reviewed_pairs)
        if not status["PALETTE_READY"]:
            return status
        out = self.composition_generate(title=title, style=style, root=root, mode=mode, bars=bars, tempo=tempo, sections=sections, seed=seed, roles=roles, reviewed_pairs=reviewed_pairs)
        return {**out, "next": "show it; then cubase_export_project for a new Cubase project"}
