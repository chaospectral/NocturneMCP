"""Track archives (curves, patterns and notes without mouse work) and the tempo track. See export/track_archive.py and export/tempo_track.py."""
from __future__ import annotations

import csv
import json
import re
import time
from pathlib import Path
from typing import Optional

from .compose import finale
from .export import tempo_track
from .export.track_archive import Archive, FADER, VOLUME, fader
from .registry import op
from .scaler import midi_io
from .theory.core import Note

IMPORT = ("Save the project first (or work on a copy). File > Import > Track Archive, tick ONLY the changed tracks: they arrive as new tracks beside the old ones. Delete stray 'Instrument Stack' tracks if the import makes them, one by one, and look at the name before confirming. "
          "Switch Read (R) on for the new tracks, or the curves do nothing. Mute the old track, do not delete it")


JUMP = {True: .05, False: .1}  # of the way of a lane, volume and others, between two points at the same place


def _jumps(points: list[tuple[float, float]], volume: bool) -> list[dict]:
    """Two points at one place with different values: the curve jumps there. Wanted at a cut, heard as a torn-off tail when a note is still ringing."""
    show = (lambda v: round(next((a + (b - a) * (v - u) / (w - u) for (a, u), (b, w) in zip(FADER, FADER[1:]) if v <= w), FADER[-1][0]), 1)) if volume else (lambda v: round(v, 3))
    return [{"bar": round(q[0], 3), "from": show(p[1]), "to": show(q[1])} for p, q in zip(points, points[1:]) if q[0] - p[0] < .01 and abs(q[1] - p[1]) >= JUMP[volume]]


class ArchiveOps:
    def _archive_dir(self, stem: str) -> Path:
        d, i = self.cfg.ws / "cubase" / "archives" / f"{re.sub(r'[^A-Za-z0-9_-]+', '_', stem).strip('_') or 'Archive'}_{time.strftime('%Y%m%d_%H%M%S')}", 1
        base = d
        while d.exists():
            i += 1
            d = base.with_name(f"{base.name}_{i}")
        d.mkdir(parents=True)
        return d

    @staticmethod
    def _lane(a: Archive, track: str, c: dict) -> tuple[str, str]:
        lanes = a.lanes(track)
        if "tag" in c:
            return str(c["tag"]), c.get("device", "")
        want = str(c.get("lane", "volume")).lower()
        key = VOLUME if want == "volume" else next((k for k in lanes if a.label(k) == want), None)
        if key is None and (m := re.fullmatch(r"send (\d)", want)):
            dev = "Sends\\Slot" + ("" if m[1] == "1" else f" {m[1]}")
            key = ("4097", dev) if any(k[1] == dev for k in lanes) else None
        if key is None:
            raise ValueError(f"'{track}' has no lane '{want}': volume, pan, send 1.. or tag and device out of {sorted(lanes)}")
        return key

    @op("cubase", "Read a track archive that Cubase wrote (File > Export > Selected Tracks, .xml): tracks, plug-ins, notes of MIDI parts and patterns, every automation curve with its points (also written as CSV). Shows leftover points, places where a curve jumps, and curves that the bridge cannot see. "
        "track = details of one track. Reads files only.")
    def cubase_archive_read(self, path: str, track: Optional[str] = None, meter: int = 4) -> dict:
        f = self.cfg.check_path(path, must_exist=True)
        a = Archive(f, meter)
        plug, rows, out = a.plugins(), [], {}
        for n in a.tracks if track is None else [track]:
            if n in a.twice:
                out[n] = {"problem": "this name is used twice"}
                continue
            notes, odd = a.notes(n)
            cs = a.curves(n)
            rows += [[n, c["lane"], c["tag"], c["device"], b, v] for c in cs for b, v in c["points"]]
            out[n] = {"notes": len(notes), "patterns": sum(p is not None for p in a.patterns(n)), "plugins": plug.get(n, []), "curves": [{**{k: c[k] for k in ("lane", "tag", "device", "moves")}, "points": c["points"] if track else len(c["points"]), "from_bar": c["points"][0][0], "to_bar": c["points"][-1][0], **({"jumps": j} if (j := _jumps(c["points"], c["lane"] == "volume")) else {})} for c in cs], **({"unreadable": odd} if odd else {})}
        table = self._archive_dir(f.stem) / "curves.csv"
        with open(table, "w", newline="", encoding="utf-8-sig") as h:
            w = csv.writer(h, delimiter=";")
            w.writerow(["track", "lane", "tag", "device", "bar", "value 0-1"])
            w.writerows(rows)
        return {"tracks": out, **a.faults(), "curves_csv": str(table), "note": "notes are the written ones, before the transposition of the track. Not in an archive: Stereo Out, tempo, Arranger, Chord Track"}

    @op("cubase", "Write curves, patterns or notes into a COPY of a track archive that Cubase wrote; importing it saves drawing automation and patterns by mouse. curves = [{track, lane: volume | pan | send 1, or tag and device from cubase_archive_read, points: [{bar, db | value}], "
        "whole (default true; false keeps points outside the given bars)}]; patterns = {track: plan_id of cubase_pattern_plan}; notes = {track: MIDI file}. The changed tracks get new names (suffix). The copy is read back and compared; every other track stays as it was. Cubase is not touched: PLAN_ONLY.")
    def cubase_archive_write(self, path: str, curves: Optional[list[dict]] = None, patterns: Optional[dict[str, str]] = None, notes: Optional[dict[str, str]] = None, suffix: str = " new", meter: int = 4) -> dict:
        f = self.cfg.check_path(path, must_exist=True)
        if not (curves or patterns or notes):
            raise ValueError("give curves, patterns or notes")
        if both := set(patterns or {}) & set(notes or {}):
            raise ValueError(f"{sorted(both)}: patterns or notes, not both")
        if not suffix.strip():
            raise ValueError("the changed tracks need another name, or nobody can tell them apart after the import")
        a = Archive(f, meter)
        before = {n: self._archive_state(a, n) for n in a.tracks if n not in a.twice}
        faults = a.faults()
        want: dict[str, list[Note]] = {}
        for t, pid in (patterns or {}).items():
            plan = json.loads(self._pat_file(pid).read_text(encoding="utf-8"))["patterns"]
            a.set_patterns(t, plan)
            from .cubase_patterns import sounding
            want[t] = [n for p in plan for n in sounding(p)]
        for t, m in (notes or {}).items():
            found = midi_io.named_tracks(self.cfg.check_path(m, must_exist=True))
            if t not in found and len(found) != 1:
                raise ValueError(f"no track '{t}' in {Path(m).name}; there are {sorted(found)}")
            want[t] = found.get(t) or next(iter(found.values()))
            a.set_notes(t, want[t])
        drawn: dict[tuple, list] = {}
        for c in curves or []:
            if any(("db" in p) == ("value" in p) for p in c["points"]):
                raise ValueError("each point needs db or value, not both")
            key = self._lane(a, c["track"], c)
            if any("db" in p for p in c["points"]) and key != VOLUME and not (a.label(key) or "").startswith("send"):
                raise ValueError("db is for volume and sends; other lanes take value 0..1")
            pts = [(p["bar"], fader(p["db"]) if "db" in p else p["value"]) for p in c["points"]]
            a.set_curve(c["track"], key, pts, c.get("whole", True))
            drawn[(c["track"], key)] = pts
        names = {t: t + suffix for t in {*want, *(t for t, _ in drawn)}}
        for t, new in names.items():
            a.rename(t, new)
        out = self._archive_dir(f.stem) / f"{f.stem}_changed.xml"
        a.write(out)
        b = Archive(out, meter)  # the proof is read from the file
        proof = {}
        for t, ns in want.items():
            proof[f"{t}: notes"] = midi_io.compare(ns, b.notes(names[t])[0])["exact"]
        for (t, key), pts in drawn.items():
            got = b.curve(names[t], key)
            proof[f"{t}: {b.label(key) or key[0]}"] = all(any(abs(x - q) < 1e-3 and abs(v - w) < 1e-4 for q, w in got) for x, v in pts)
        moved = [n for n, s in before.items() if n not in names and self._archive_state(b, n) != s]
        lost = b.faults()
        if not all(proof.values()) or moved or lost["lost_references"] != faults["lost_references"] or lost["ids_used_twice"] > faults["ids_used_twice"]:
            out.unlink()
            raise RuntimeError(f"the copy is not sound and was removed: {proof}, changed by mistake {moved}, {lost}")
        return {"status": "PLAN_ONLY", "file": str(out), "changed": names, "verified_in_the_file": proof, "other_tracks_unchanged": len(before) - len([n for n in before if n in names]),
                "next": f"{IMPORT}. Then export the archive again and cubase_archive_compare(before=this file, after=the new export) proves what arrived; export the audio to judge the sound"}

    @staticmethod
    def _archive_state(a: Archive, n: str) -> tuple:
        return ([(x.pitch, round(x.start, 3), round(x.duration, 3), x.velocity) for x in a.notes(n)[0]], {(c["tag"], c["device"]): c["points"] for c in a.curves(n)})

    @op("cubase", "Compare two track archives, track by track: notes and automation points. Proves that an imported copy arrived (before = the written file, after = a new export from Cubase), or shows what changed between two versions of a project. tracks = {name before: name after} "
        "for renamed ones. Reads files only.")
    def cubase_archive_compare(self, before: str, after: str, tracks: Optional[dict[str, str]] = None, meter: int = 4) -> dict:
        a, b = (Archive(self.cfg.check_path(p, must_exist=True), meter) for p in (before, after))
        ren, rows = tracks or {n: n for n in a.tracks if n in b.tracks}, {}
        for x, y in ren.items():
            na, nb = a.notes(x)[0], b.notes(y)[0]
            ca, cb = ({(c["tag"], c["device"]): c["points"] for c in q.curves(n)} for q, n in ((a, x), (b, y)))
            same = lambda p, q: len(p) == len(q) and all(abs(u[0] - v[0]) < 2e-3 and abs(u[1] - v[1]) < 1e-4 for u, v in zip(p, q))  # noqa: E731
            diff = [{"lane": a.label(k) or k[0], "device": k[1], "points": [len(ca.get(k, [])), len(cb.get(k, []))]} for k in sorted({*ca, *cb}) if not same(ca.get(k, []), cb.get(k, []))]
            c = midi_io.compare(na, nb)
            rows[x] = {"equal": bool(c["exact"]) and not diff, "notes": [len(na), len(nb)], "notes_equal": bool(c["exact"]), "curves_differ": diff}
        return {"equal": bool(rows) and all(r["equal"] for r in rows.values()), "tracks": {n: r for n, r in rows.items() if not r["equal"]}, "equal_tracks": [n for n, r in rows.items() if r["equal"]],
                "only_before": sorted(set(a.tracks) - set(ren)), "only_after": sorted(set(b.tracks) - set(ren.values()))}

    @op("cubase", "Plan a tempo that rises in STEPS that follow the arrangement: faster, about hold_s seconds on that tempo, faster again. bars = [bar] where sections, phrases or instruments begin and the tempo may change, the last one = the bar behind the end; the first rise is reached at the first of them. "
        "Takes those bars whose distance fits hold_s best, equal ratios between the steps; every rise happens in the ramp_bars before its bar (0 = at once). after_bpm = tempo behind the end. Returns stages with seconds and the points for cubase_tempo_track. PLAN_ONLY.")
    def tempo_in_steps(self, bars: list[int], start_bpm: float, end_bpm: float, hold_s: float = 30, ramp_bars: int = 1, after_bpm: Optional[float] = None) -> dict:
        if not 20 <= start_bpm < end_bpm <= 300:
            raise ValueError("20 <= start_bpm < end_bpm <= 300")
        st = finale.steps(bars, start_bpm, end_bpm, hold_s, ramp_bars)
        points = finale.step_points(st, start_bpm, ramp_bars, after_bpm)
        tm = tempo_track.tempo_map(points)
        at = lambda bar: tm.beats_to_seconds((bar - 1) * 4)  # noqa: E731
        rows = [{**s, "at": f"{int(at(s['bar']) // 60)}:{at(s['bar']) % 60:04.1f}", "seconds": round(at(s["bar"] + s["bars"]) - at(s["bar"]), 1)} for s in st]
        far = [r["bar"] for r in rows if not hold_s / 1.6 <= r["seconds"] <= hold_s * 1.6]
        return {"status": "PLAN_ONLY", "stages": rows, "points": points, "rise_per_step_percent": round((st[0]["bpm"] / start_bpm - 1) * 100, 1), **({"far_from_hold_s": far} if far else {}),
                "next": "show the stages with their times. Then cubase_tempo_track(points, end_bar). Everything behind the first rise moves in time: tell the user the new places. Delays that follow the tempo change their time in the ramps, so listen there"}

    @op("cubase", "Make a tempo that speeds up or slows down: a file for Cubase's File > Import > Tempo Track (.smt, one step per beat) and the time of every bar. points = [{bar, bpm, jump}], straight between them, jump = true: at once (tempo_in_steps plans a stair). 4/4. "
        "Pass the same points as tempo to the mixing checks, or they cut the audio at wrong places. Cubase is not touched: PLAN_ONLY.")
    def cubase_tempo_track(self, points: list[dict], end_bar: int, name: str = "Tempo") -> dict:
        tm = tempo_track.tempo_map(points)
        if end_bar <= 1:
            raise ValueError("end_bar = the bar behind the last one")
        d = self._archive_dir(name)
        (d / "tempo.smt").write_text(tempo_track.smt(tm), encoding="utf-8", newline="\n")
        at = {b: round(tm.beats_to_seconds((b - 1) * 4), 3) for b in range(1, end_bar + 1)}
        (d / "bars.json").write_text(json.dumps({"points": points, "seconds": at}, indent=1), encoding="utf-8")
        show = sorted({1, end_bar, *(int(p["bar"]) for p in points if p["bar"] <= end_bar)})
        return {"status": "PLAN_ONLY", "file": str(d / "tempo.smt"), "bars": str(d / "bars.json"), "steps": len(tm.points), "times": {b: f"{int(at[b] // 60)}:{at[b] % 60:05.2f}" for b in show}, "length_s": at[end_bar],
                "next": "it replaces the whole tempo track, so save the project first. File > Import > Tempo Track, Tempo Track on; then read the tempo at several bars. Audio parts and effects with a fixed time do not follow"}
