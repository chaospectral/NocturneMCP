"""A working session with one open Scaler: versions of its content, conflicts, PLAN -> PREVIEW -> APPLY -> READBACK -> VERIFY, rollback.

The truth about Scaler is only what its own Multi Track MIDI export says. Everything SIE writes is exported again and compared
note by note; without that comparison the status never becomes VERIFIED_IN_SCALER."""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from ..theory.core import Note, TimedChord
from . import midi_io
from .adapter import MAX_TRACKS, SKETCH_CHORDS, NotAvailable, NothingExported, ScalerAdapter, ScalerError, SyncLost
from .material import tidy
from .task import ROLE_NAMES, Status

PREFIX = "SIE "
# Measured in Cubase 16: once Scaler was stopped with its own button, it lets the next start of the DAW pass; rewind, panic and switching DAW Sync off and on do not help
FIRST_START = "Scaler misses the first start of the DAW's transport after this recording: start, stop and start again, from then on it follows"
IMPORT_VELOCITY = 110  # Scaler gives it to every imported chord (measured)
# Recording begins a little after the click, by a time that varies with the audio buffer. Notes are sent later by this much (ms), or the
# very first one is lost; too late, and everything moves by 1/16. Measured on whole takes: Cubase 16 at 480 BPM 11 of 11 exact;
# standalone at 480 BPM about 4 of 5 (the readback finds the rest and repeats them), at 240 BPM 5 of 5.
LEAD_MS = {"standalone": {480.0: 3.0, 240.0: 16.0}, "daw": {480.0: 10.0, 240.0: 22.0}}
# These times drift with the machine (measured on one day in Cubase 16: at both tempos every note exactly 1/16 late). Scaler rounds to the nearest
# 1/16 and drops what comes before its start, so a good take arrives in the first half of a cell: a late one is repeated half a cell earlier (a whole
# cell loses the first note, measured), one without its first note a quarter of a cell later. The result is kept for the next session.
RECORD_BPM = (480.0, 240.0)  # both measured exact on a 1/16 grid; the slower one is the second attempt

MANUAL_MIDI = {
    True: "Scaler received no notes. In the standalone Scaler open Options > Audio/MIDI Settings and tick the MIDI input '{port}', then repeat the command.",
    False: "Scaler received no notes. In the DAW set the MIDI input of the Scaler track to '{port}' or All MIDI Inputs and switch "
           "Record Enable or Monitor on, then repeat the command.",
}


class Conflict(ScalerError):
    """Scaler's content changed since SIE last read it."""


@dataclass
class Version:
    id: int
    label: str
    origin: str  # user | sie
    fingerprint: str
    path: Path
    tracks: list[dict]
    notes: list[list[Note]]
    tempo: float | None
    time: str
    state_file: Path | None = None

    def brief(self) -> dict:
        return {"version": self.id, "label": self.label, "origin": self.origin, "time": self.time, "tempo": self.tempo, "file": str(self.path), "full_state_file": str(self.state_file) if self.state_file else None,
                "tracks": [{"index": i, "name": t["name"], "kind": t["kind"], "notes": len(n)} for i, (t, n) in enumerate(zip(self.tracks, self.notes))]}


@dataclass
class Session:
    adapter: ScalerAdapter
    folder: Path
    port: str
    versions: list[Version] = field(default_factory=list)
    reads: int = 0  # keeps file names apart even when a read fails and is repeated at once
    notes: list[str] = field(default_factory=list)  # what the user has to know about the last write
    created: list[str] = field(default_factory=list)
    late_ms: dict[str, float] = field(default_factory=dict)  # "daw 480": by how much takes come later than LEAD_MS expects
    lanes: dict[str, list[str]] = field(default_factory=dict)  # Sketch lane -> chord names SIE wrote there  # names of tracks made by SIE in this session

    # ---- reading
    def snapshot(self, label: str, origin: str | None = None, full: bool = False) -> Version:
        a = self.adapter
        with a.front():
            tr = a.named_tracks()
            st = a.state()
            n = len(self.versions) + 1
            self.reads += 1
            stamp = f"{time.strftime('%H%M%S')}_{self.reads}"
            was_empty = self.last is not None and not any(self.last.notes) and all(t["name"] in self.created for t in tr[1:])
            looks_empty = (len(tr) == 1 or was_empty) and not st["visible_main_chords"]
            try:
                p = a.export_midi(self.folder / f"v{n:03d}_{stamp}.mid", patient=not looks_empty)
            except NothingExported:
                if not looks_empty or a._main_clips(a.view_to_start()):
                    raise
                p = None  # no chord on the Main Track, nothing to export, and every other track is a new one of ours
            state_file = a.save_state(self.folder / "states" / f"v{n:03d}_{stamp}_state") if full and a.target["standalone"] else None
        if p is None:
            p = midi_io.write_midi(self.folder / f"v{n:03d}_{stamp}_empty.mid", {t["name"]: [] for t in tr})
            notes = [[] for _ in tr]
        else:
            notes = midi_io.read_midi(p)
        if len(notes) != len(tr):
            raise SyncLost(f"the export holds {len(notes)} tracks, the Arrange page shows {len(tr)}: the readback cannot be assigned" + (f". Scaler shows at most {MAX_TRACKS} tracks to other programs; delete some" if len(notes) > MAX_TRACKS else ""))
        fp = midi_io.fingerprint(notes)
        last = self.versions[-1] if self.versions else None
        if origin is None:
            origin = last.origin if last and last.fingerprint == fp else "user"
        v = Version(n, label, origin, fp, p, tr, notes, st["tempo"], time.strftime("%Y-%m-%d %H:%M:%S"), state_file)
        self.versions.append(v)
        if n == 1:
            self._recognise(v)
        self._log()
        return v

    def _recognise(self, v: Version):
        """SIE tracks of earlier sessions are still ours: made by SIE under that name AND holding exactly the notes SIE wrote. A track the user changed is the user's."""
        names = {t["name"] for t in v.tracks[1:] if (t["name"] or "").startswith(PREFIX)}
        for f in sorted(self.folder.parent.glob("*/versions.json"), reverse=True)[:30]:
            if not names or f.parent == self.folder:
                continue
            made = names & self.created_since(self.folder.parent, f.parent.name, only=True)
            for old in self.stored(f.parent) if made else []:
                for t, ns in zip(old.tracks, old.notes):
                    i = next((i for i, x in enumerate(v.tracks) if x["name"] == t["name"]), None)
                    if t["name"] in made and old.origin == "sie" and i and ns and midi_io.compare(ns, v.notes[i])["exact"]:
                        self.created.append(t["name"])
                        made.discard(t["name"])
                        names.discard(t["name"])

    def _log(self):
        (self.folder / "versions.json").write_text(json.dumps({"versions": [v.brief() for v in self.versions], "tracks_created_by_sie": self.created, "sketches_written_by_sie": self.lanes, "late_ms": self.late_ms}, ensure_ascii=False, indent=2), encoding="utf-8")

    @property
    def last(self) -> Version | None:
        return self.versions[-1] if self.versions else None

    def check(self, expected_version: int | None = None, full: bool = False) -> tuple[Version, dict]:
        """Read again before changing anything. A change made by hand becomes a version of its own; if the caller planned on an older one, it is a conflict."""
        before = self.last
        now = self.snapshot("before change", full=full)
        changed = before is not None and now.fingerprint != before.fingerprint
        info = {"changed_by_user": changed, "changes": diff(before, now) if changed else []}
        base = expected_version if expected_version is not None else (before.id if before else None)
        if expected_version is not None:
            v = self.get(expected_version)
            if v.fingerprint != now.fingerprint:
                raise Conflict(f"Scaler was changed after version {base}: " + "; ".join(diff(v, now)) + f". The current content is version {now.id}; plan again from it or name it as expected_version")
        return now, info

    def get(self, n: int) -> Version:
        v = next((v for v in self.versions if v.id == n), None)
        if not v:
            raise KeyError(f"no version {n}; known: {[x.id for x in self.versions]}")
        return v

    @staticmethod
    def stored(folder: Path) -> list[Version]:
        """Versions of an earlier session, for example after Nocturne was restarted. Their files are read, never changed."""
        f = Path(folder) / "versions.json"
        out = []
        for v in json.loads(f.read_text(encoding="utf-8"))["versions"] if f.exists() else []:
            p, st = Path(v["file"]), v.get("full_state_file")
            if p.is_file():
                notes = [[] for _ in v["tracks"]] if p.name.endswith("_empty.mid") else midi_io.read_midi(p)
                tr = [{"index": t["index"], "name": t["name"], "kind": t["kind"]} for t in v["tracks"]]
                out.append(Version(v["version"], v["label"], v["origin"], midi_io.fingerprint(notes), p, tr, notes, v["tempo"], v["time"], Path(st) if st and Path(st).is_file() else None))
        return out

    @staticmethod
    def created_since(root: Path, first: str, only: bool = False) -> set[str]:
        """Names of tracks SIE made in that session and in all later ones: only these may a rollback delete."""
        out: set[str] = set()
        for f in sorted(Path(root).glob("*/versions.json")):
            if f.parent.name == first or (f.parent.name > first and not only):
                out |= {n for n in json.loads(f.read_text(encoding="utf-8")).get("tracks_created_by_sie", []) if n.startswith(PREFIX)}
        return out

    # ---- writing
    def write_main(self, chords: Sequence[TimedChord], *, base: Version, replace_existing: bool = False) -> dict:
        slots = midi_io.to_slots(chords)
        if base.notes[0] and not replace_existing:
            raise ScalerError("the Main Track is not empty; use a Sketch lane, or allow replace_existing (a backup is kept)")
        a = self.adapter
        f = midi_io.slots_file(self.folder / f"in_{time.strftime('%H%M%S')}_{len(self.versions)}.mid", slots.voicings)
        with a.front():
            a.detect_file(f)
            if base.notes[0]:
                a.clear_main()
                a.rewind()
            a.detected_to_main("Append")
            a.goto("arrange")
            a.main_lengths(slots.beats / 4)
        return {"expected": slots.notes, "slot_beats": slots.beats, "repeated_slots": slots.repeated}

    def write_sketch(self, chords: Sequence[TimedChord], lane: int | None = None) -> dict:
        """One alternative into an EMPTY lane; the Main Track is not touched. A lane shows names only, so the check is by chord names."""
        a = self.adapter
        voicings = [tuple(sorted(set(c.voicing))) for c in midi_io.merge_repeats(chords)]
        part = voicings[:SKETCH_CHORDS]
        with a.front():
            free = next((x["lane"] for x in a.sketches() if x["empty"] and lane in (None, x["lane"])), None)
            if free is None:
                raise ScalerError(f"Sketch {lane} is not empty" if lane else "all seven Sketch lanes are in use; nothing was overwritten")
            a.detect_file(midi_io.slots_file(self.folder / f"sketch{free}_{time.strftime('%H%M%S')}.mid", part))
            want = a._detected_names()
            a.detected_to_sketch(free)
            got = a.sketches()[free - 1]["chords"]
        ok = len(got) == len(part) and got == want[:len(part)]
        if got:
            self.lanes[str(free)] = got
            self._log()
        return {"lane": free, "chords_written": len(part), "chords_left_out": len(voicings) - len(part), "names_in_scaler": got, "status": (Status.VERIFIED_IN_SCALER if ok else Status.FAILED).value,
                "verified_by": "chord names shown by Scaler in this lane (Scaler gives no note export for lanes)"}

    def sketches_written(self) -> dict[str, list[str]]:
        """Lanes written by SIE, in this session or an earlier one; the latest entry of a lane counts."""
        out: dict[str, list[str]] = {}
        for f in sorted(self.folder.parent.glob("*/versions.json")):
            if f.parent.name < self.folder.name:
                out |= json.loads(f.read_text(encoding="utf-8")).get("sketches_written_by_sie", {})
        return {k: v for k, v in {**out, **self.lanes}.items() if v}

    def clear_sketches(self, lanes: Sequence[int] | None = None, dry: bool = True) -> dict:
        mine, now = self.sketches_written(), self.adapter.sketches()
        ours = [x["lane"] for x in now if x["chords"] and x["chords"] == mine.get(str(x["lane"]))]
        todo = [n for n in ours if lanes is None or n in lanes]
        out = {"not_touched": [x["lane"] for x in now if not x["empty"] and x["lane"] not in todo], "not_touched_because": "not written by SIE, changed since, or not asked for"}
        if dry:
            return {"status": Status.PLAN_ONLY.value, "would_clear": todo, **out, "lanes": now, "next": "repeat with confirm=true"}
        for n in todo:
            now = self.adapter.clear_sketch(n, mine[str(n)])
            self.lanes[str(n)] = []
            self._log()
        return {"status": Status.VERIFIED_IN_SCALER.value, "cleared": todo, **out, "lanes": now}

    def write_tracks(self, tracks: dict[str, Sequence[Note]], exact_names: bool = False) -> dict[str, dict]:
        """One User Track per voice, recorded in Scaler from the MIDI port and compared note by note. A take that is early or late as a whole is repeated with the timing corrected, any other bad one slower."""
        a = self.adapter
        tempo0 = float(a.one("tempo").get("value"))
        out: dict[str, dict] = {}
        todo = {n if exact_names else self._free_name(n): (n, list(ns)) for n, ns in tracks.items() if ns}
        sync = a.daw_sync()  # with DAW Sync on, Scaler follows the DAW's transport and ignores its own Play button and tempo
        try:
            if sync:
                a.daw_sync(False)
            tempos, attempt, tuned, host = list(RECORD_BPM), 0, {}, "standalone" if a.target["standalone"] else "daw"
            self.late_ms = self.late_ms or self._known_timing()
            while todo and tempos:
                want = bpm = tempos.pop(0)
                attempt += 1
                try:
                    a.set_tempo(bpm)
                except NotAvailable:
                    bpm = tempo0  # the DAW holds the tempo
                key = f"{host} {bpm:g}"
                lead = LEAD_MS[host].get(bpm, 20.0) - self.late_ms.get(key, 0.0)
                index = {}
                with a.front():  # all clicking first and together; the long takes need no window in front
                    for name in todo:
                        a.create_user_track(name)
                        self.created.append(name)
                        index[name] = len(a.tracks()) - 1
                for name, (_, ns) in todo.items():
                    a.record(index[name], ns, self.port, bpm, lead_ms=lead)
                now = self.snapshot("readback of recorded tracks", origin="sie")
                again, off = {}, set()
                for name, (role, ns) in todo.items():
                    c = midi_io.compare(ns, now.notes[index[name]])
                    out[role] = {"track": name, "attempts": attempt, "recorded_at_bpm": bpm, **c}
                    if c["read"] == 0:
                        out[role]["manual_action"] = MANUAL_MIDI[a.target["standalone"]].format(port=self.port)
                    if not c["exact"]:
                        again[name] = (role, ns)
                        off.add(midi_io.take_offset(ns, now.notes[index[name]]))
                if len(off) == 1 and None not in off and tuned.get(key, 0) < 3:
                    tuned[key] = tuned.get(key, 0) + 1
                    x = off.pop()
                    self.late_ms[key] = round(self.late_ms.get(key, 0.0) + (x / 2 if x > 0 else x / 4) * 60000 / bpm, 2)
                    tempos.insert(0, want)
                nothing_arrived = all(out[r]["read"] == 0 for r, _ in todo.values())
                for name in reversed(list(again)):  # a wrong take is ours: remove it before the next attempt
                    i = next((t["index"] for t in a.named_tracks() if t["name"] == name), None)
                    if i is not None:
                        a.delete_track(i, name)
                        self.created.remove(name)
                if nothing_arrived:
                    break
                todo = again
        finally:
            try:
                a.set_tempo(tempo0)
            except ScalerError:
                pass
            if sync:
                try:
                    a.daw_sync(True)
                    self.notes.append(FIRST_START)
                except ScalerError as e:
                    self.notes.append(f"DAW Sync was on before and could not be switched on again ({e}); do it by hand: right click on Scaler's Play button")
        return out

    def _known_timing(self) -> dict[str, float]:
        for f in sorted(self.folder.parent.glob("*/versions.json"), reverse=True)[:30]:
            try:
                d = json.loads(f.read_text(encoding="utf-8")).get("late_ms")
            except (OSError, ValueError):
                continue
            if d and f.parent != self.folder:
                return {k: float(v) for k, v in d.items()}
        return {}

    def _free_name(self, role: str) -> str:
        have = {t["name"] for t in (self.last.tracks if self.last else [])}
        base = re.sub(r" \d+$", "", role) if role.startswith(PREFIX) else PREFIX + ROLE_NAMES.get(role, role)
        base = base[:24]
        name, k = base, 2
        while name in have or name in self.created:
            name = f"{base} {k}"
            k += 1
        return name

    def apply(self, *, chords: Sequence[TimedChord] | None = None, tracks: dict[str, Sequence[Note]] | None = None, replace_existing: bool = False, tempo: float | None = None,
              expected_version: int | None = None) -> dict:
        self.notes = []
        base, info = self.check(expected_version, full=True)
        res: dict = {"base_version": base.id, **info, "steps": ["BACKUP"]}
        a = self.adapter
        expected: dict[str, list[Note]] = {}
        try:
            n = sum(bool(v) for v in (tracks or {}).values())
            if n and len(base.tracks) + n > MAX_TRACKS:
                raise ScalerError(f"{len(base.tracks)} tracks are there and {n} are to be added, but only {MAX_TRACKS} can be reached and verified; delete unused tracks in Scaler or write fewer voices. Nothing was changed")
            if chords:
                m = self.write_main(chords, base=base, replace_existing=replace_existing)
                expected["Main Track"] = m["expected"]
                res["main_track"] = {k: v for k, v in m.items() if k != "expected"}
                res["steps"].append("APPLY main track")
            if tracks:
                res["tracks"] = self.write_tracks(tracks)
                res["steps"].append("APPLY tracks")
            if tempo:
                try:
                    a.set_tempo(tempo)
                    res["tempo"] = tempo
                    if not a.target["standalone"]:
                        res["tempo_note"] = f"set in Scaler only; the DAW project keeps its own tempo, and with DAW Sync on it decides: set {tempo:g} BPM in the DAW too"
                except NotAvailable as e:
                    res["tempo_note"] = str(e)
            now = self.snapshot("after change", origin="sie")
            res["steps"].append("READBACK")
        except ScalerError as e:
            res.update(status=Status.FAILED.value, error=str(e), hint=f"the content before the change is version {base.id}: scaler_rollback(version={base.id})")
            return res
        res["version"] = now.id
        problems = []
        if chords:
            c = midi_io.compare(expected["Main Track"], now.notes[0], velocity=False)
            res["main_track"].update(c)
            if not c["exact"]:
                problems.append("the Main Track does not hold the planned chords")
        names = [t["name"] for t in now.tracks]
        for role, r in (res.get("tracks") or {}).items():
            c = midi_io.compare(tracks[role], now.notes[names.index(r["track"])]) if r["track"] in names else {"exact": False, "read": 0}
            r.update(c)
            if not c["exact"]:
                problems.append(f"{role}: not exact in Scaler")
        kept = self._others_kept(base, now, bool(chords))
        res["other_tracks_unchanged"] = not kept
        problems += kept
        res["steps"].append("VERIFY")
        manual = [r["manual_action"] for r in (res.get("tracks") or {}).values() if r.get("manual_action")]
        res["problems"] = problems
        if self.notes:
            res["notes"] = self.notes
        res["status"] = (Status.MANUAL_ACTION_REQUIRED if manual else Status.FAILED).value if problems else Status.VERIFIED_IN_SCALER.value
        if manual:
            res["manual_action"] = manual[0]
        return res

    def _others_kept(self, base: Version, now: Version, main_written: bool) -> list[str]:
        bad = []
        for i, t in enumerate(base.tracks):
            if i == 0 and main_written:
                continue
            if i >= len(now.tracks) or now.tracks[i]["name"] != t["name"]:
                bad.append(f"track {i} '{t['name']}' is not where it was")
            elif t["kind"] == "motion" and main_written:
                continue  # a Motion follows the chords by design
            elif not midi_io.compare(base.notes[i], now.notes[i])["exact"]:
                bad.append(f"track '{t['name']}' changed although it was not to be touched")
        return bad

    # ---- rollback
    def rollback(self, version: int | None = None, target: Version | None = None, also_created: set[str] = frozenset()) -> dict:
        """Standalone: Scaler loads its own complete state file. In a DAW: remove SIE tracks, write the old chords back and record
        missing User Tracks again from the stored version. Proved by a new export."""
        a = self.adapter
        target = target or (self.get(version) if version is not None else next((v for v in reversed(self.versions[:-1]) if v.fingerprint != self.versions[-1].fingerprint), None))
        if target is None:
            raise ScalerError("there is no earlier version to go back to")
        try:
            now = self.snapshot("before rollback", full=True)
        except SyncLost:
            if not (target.state_file and a.target["standalone"]):
                raise
            now = None  # e.g. more tracks than can be read: the state file does not need them
        res = {"from_version": now.id if now else None, "to_version": target.id, "kept_as_version": now.id if now else None}
        if now and now.fingerprint == target.fingerprint:
            return {**res, "status": Status.VERIFIED_IN_SCALER.value, "note": "Scaler already holds this version"}
        if target.state_file and a.target["standalone"]:
            t = a.target
            a.load_state(target.state_file)
            a.attach(pid=t["pid"], hwnd=t["hwnd"])
            res["method"] = "Scaler's own state file"
        else:
            res["method"] = "SIE tracks removed, chords and missing tracks written back"
            want = {t["name"]: (t["kind"], ns) for t, ns in list(zip(target.tracks, target.notes))[1:]}
            have = {t["name"]: ns for t, ns in list(zip(now.tracks, now.notes))[1:]}
            with a.front():
                for i in range(len(now.tracks) - 1, 0, -1):
                    name = now.tracks[i]["name"]
                    mine = name in self.created or name in also_created
                    if mine and (name not in want or not midi_io.compare(want[name][1], now.notes[i])["exact"]):
                        have.pop(name, None)
                        a.delete_track(i, name)
                        self.created = [n for n in self.created if n != name]
            if not midi_io.compare(target.notes[0], now.notes[0], velocity=False)["exact"]:
                if target.notes[0]:
                    self.write_main(midi_io.chords_from_notes(target.notes[0]), base=now, replace_existing=True)
                else:
                    a.clear_main()
            lost = {n: tidy(ns) for n, (kind, ns) in want.items() if n not in have and kind == "user" and ns}
            if lost:
                self.notes = []
                back = self.write_tracks(lost, exact_names=True)
                res["recorded_again"] = {n: {k: r[k] for k in ("exact", "planned", "read", "attempts")} for n, r in back.items()}
                res["notes"] = ["tracks recorded again stand at the end of the list and have Scaler's default sound; their mixer settings are not part of a version", *self.notes]
                manual = next((r["manual_action"] for r in back.values() if r.get("manual_action")), None)
                if manual:
                    res["manual_action"] = manual

        def same_as_target(v: Version) -> bool:
            if sorted(t["name"] for t in v.tracks[1:]) != sorted(t["name"] for t in target.tracks[1:]) or not midi_io.compare(target.notes[0], v.notes[0], velocity=False)["exact"]:
                return False
            rest = list(zip([t["name"] for t in v.tracks], v.notes))[1:]
            for t, ns in list(zip(target.tracks, target.notes))[1:]:  # by name: a restored track stands last
                hit = next((i for i, (n, x) in enumerate(rest) if n == t["name"] and midi_io.compare(ns, x)["exact"]), None)
                if hit is None:
                    return False
                del rest[hit]
            return True
        for _ in range(4):  # Scaler goes on loading a state for a while after its dialog has closed
            after = self.snapshot(f"rolled back to {target.id}", origin="sie")
            same = same_as_target(after)
            if same or not target.state_file:
                break
            a.sleep(1.5)
        names = {t["name"] for t in after.tracks}
        self.created = [n for n in self.created if n in names]
        res.update(version=after.id, status=(Status.VERIFIED_IN_SCALER if same else Status.MANUAL_ACTION_REQUIRED if res.get("manual_action") else Status.FAILED).value)
        if not same:
            res["problems"] = diff(target, after)
        self._log()
        return res

    def main_restorable(self, v: Version) -> bool:
        """Can the Main Track of this version be written again exactly as it is? True for what SIE imports: equal blocks at Scaler's import velocity."""
        if not v.notes[0] or any(t["kind"] == "motion" for t in v.tracks) or {n.velocity for n in v.notes[0]} != {IMPORT_VELOCITY}:
            return False
        try:
            return midi_io.compare(midi_io.to_slots(midi_io.chords_from_notes(v.notes[0])).notes, v.notes[0], velocity=False)["exact"]
        except ValueError:
            return False


def diff(a: Version, b: Version) -> list[str]:
    out = []
    an, bn = [t["name"] for t in a.tracks], [t["name"] for t in b.tracks]
    out += [f"track '{n}' is gone" for n in an if n not in bn] + [f"track '{n}' is new" for n in bn if n not in an]
    for i, n in enumerate(an):
        if n in bn:
            x, y = a.notes[i], b.notes[bn.index(n)]
            c = midi_io.compare(x, y)
            if not c["exact"]:
                bars = sorted({int(p[0] // 4) + 1 for k in ("missing", "extra", "changed") for p in c["examples"][k]})
                out.append(f"'{n}': {c['missing'] + c['changed_length_or_velocity']} notes changed or removed, {c['extra']} new (bars {bars})")
    return out
