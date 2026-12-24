"""Refining the project that is open in Cubase: what to replace (here) and how it gets there (cubase_live_worker.py)."""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from . import cubase_refine as cr
from .ir.model import Project, TempoMap, Track

WORKER = Path(__file__).with_name("cubase_live_worker.py")
CROSS = .003  # beats; a cut starts the rest of a held note anew, so nothing may cross the edges
DEFAULT_PYTHON = r"D:\MusicAI\servers\cubase\.venv\Scripts\python.exe"
SETUP = ("Needed: Cubase open, loopMIDI running with the ports 'NeoCP to Cubase', 'NeoCP from Cubase' and 'NeoCP Notes', the NeoCP script "
         "enabled in the MIDI Remote tab, and `cubase_bridge_python` in config/nocturne.json pointing to a Python with the neocp package.")


def run_worker(python: str | None, job: dict, timeout: float) -> dict:
    exe = Path(python or os.environ.get("NOCTURNE_CUBASE_BRIDGE_PYTHON") or DEFAULT_PYTHON)
    if not exe.exists():
        raise RuntimeError(f"the Cubase bridge is not installed ({exe}). {SETUP}")
    env = {**os.environ, "PYTHONUTF8": "1"}
    env.pop("PYTHONPATH", None)
    try:
        r = subprocess.run([str(exe), str(WORKER)], input=json.dumps(job).encode("utf-8"), capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"no answer from Cubase within {timeout:.0f} s. Press Stop in Cubase and check the project before going on") from e
    lines = [x for x in r.stdout.decode("utf-8", "replace").splitlines() if x.startswith("{")]
    if not lines:
        raise RuntimeError(f"the Cubase bridge failed: {r.stderr.decode('utf-8', 'replace')[-600:]}. {SETUP}")
    return json.loads(lines[-1])


def _ctl(t: Track, bounds: set[float]) -> list[tuple]:
    """(time, type, number, value, channel) sorted; repeated values are left out"""
    names = {"cc": "cc", "pitch_bend": "pb", "programs": "pc", "aftertouch": "at"}
    return sorted((time, names[kind], num, val, ch) for kind, num, ch, val, time in cr._events(t, bounds)["ctl"])


def spans(tm: TempoMap, was: Track | None, now: Track, bounds: set[float]) -> list[tuple[float, float]]:
    """Whole bars to replace: every difference inside, no held note (old or new) crossing an edge."""
    def bar_start(x):
        return tm.bar_to_beat(tm.beat_to_bar(max(0.0, x) + 1e-6)[0])

    def bar_end(x):
        return tm.bar_to_beat(tm.beat_to_bar(max(0.0, x - 1e-6))[0] + 1)
    ea = cr._events(was, bounds) if was else {"notes": [], "ctl": []}
    eb = cr._events(now, bounds)
    diff = []
    left = list(eb["notes"])
    for n in ea["notes"]:
        hit = next((m for m in left if m["pitch"] == n["pitch"] and m["velocity"] == n["velocity"] and m["channel"] == n["channel"]
                    and abs(m["start"] - n["start"]) <= cr.TOL and abs(m["duration"] - n["duration"]) <= cr.TOL * 2), None)
        if hit:
            left.remove(hit)
        else:
            diff.append(n["start"])
    diff += [n["start"] for n in left]
    ca, cb = _ctl(was, bounds) if was else [], _ctl(now, bounds)
    key = lambda c: (round(c[0] * 96), *c[1:])  # noqa: E731
    ka, kb = {key(c) for c in ca}, {key(c) for c in cb}
    diff += [c[0] for c in ca if key(c) not in kb] + [c[0] for c in cb if key(c) not in ka]
    notes = [(n["start"], n["start"] + n["duration"]) for n in ea["notes"] + eb["notes"]]
    out: list[list[float]] = []
    for x in sorted(bar_start(d + cr.TOL) for d in diff):
        if out and x <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], bar_end(x + .01))
        else:
            out.append([x, bar_end(x + .01)])
    for s in out:
        while True:
            a, z = s
            for n0, n1 in notes:
                if n0 < z - CROSS and n1 > z + CROSS:
                    s[1] = max(s[1], bar_end(n1 - CROSS))
                if n0 < a - CROSS and n1 > a + CROSS:
                    s[0] = min(s[0], bar_start(n0))
            if [a, z] == s:
                break
    merged: list[list[float]] = []
    for a, z in sorted(out):
        if merged and a <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], z)
        else:
            merged.append([a, z])
    return [(a, z) for a, z in merged]


def _note_rows(t: Track | None, bounds: set[float]) -> list[list]:
    return [[n["pitch"], round(n["start"], 6), round(n["duration"], 6), n["velocity"], n["channel"]] for n in cr._events(t, bounds)["notes"]] if t else []


def plan_track(prj: Project, state: cr.State, t: Track) -> dict:
    tm, bounds = prj.tempo_map, cr._bounds(prj)
    was = state.tracks.get(t.id)
    want, ctl = _note_rows(t, bounds), _ctl(t, bounds)
    ranges = []
    for a, z in spans(tm, was, t, bounds):
        ev = [["note", n[1] - a, n[0], n[3], n[4], min(n[2], z - n[1])] for n in want if a - cr.TOL <= n[1] < z - cr.TOL]
        ev += [[c[1], c[0] - a, c[2], c[3], c[4]] for c in ctl if a - cr.TOL <= c[0] < z - cr.TOL]
        for e in ev:
            e[1] = round(max(0.0, e[1]), 6)
        ranges.append({"start": a, "end": z, "events": ev,
                       "bars": [tm.beat_to_bar(a + 1e-6)[0], tm.beat_to_bar(z - 1e-6)[0]]})
    bpm = tm.bpm_at(max([c.start + c.length for x in prj.tracks for c in x.clips] + [prj.length_beats()]))
    secs = 45 + sum(30 + ((r["end"] - r["start"]) * 60 / bpm if r["events"] else 0) for r in ranges)
    return {"track": t.name, "expect": _note_rows(was, bounds), "want": want, "want_ctl": [list(c) for c in ctl], "ranges": ranges, "seconds": round(secs),
            "sigs": [[s.bar, tm.bar_to_beat(s.bar), s.num * 4 / s.den, s.den] for s in sorted(tm.time_sigs, key=lambda s: s.bar)]}


def adopt(prj: Project, state: cr.State, t: Track, src: dict) -> None:
    """After a verified write Cubase's own reading becomes both the project version and the baseline."""
    f = next(x for x in src["tracks"] if x.name == t.name)
    t.clips, t.midi_channel = f.model_copy(deep=True).clips, f.midi_channel
    state.tracks[t.id] = t.model_copy(deep=True)
