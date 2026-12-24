"""Standard MIDI File export/import for the MPIR (type 1, PPQ 960) with verification helpers."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Sequence

import mido

from .channels import out_channel
from ..ir.model import Clip, NoteEv, Project, TempoMap, TempoPoint, TimeSig, Track

PPQ = 960


def _tick(beat: float) -> int:
    return int(round(beat * PPQ))


def _abs_to_delta(events: list[tuple[int, int, mido.Message | mido.MetaMessage]]) -> list:
    # (tick, order, msg) ; order keeps note-offs before note-ons at the same tick
    events.sort(key=lambda e: (e[0], e[1]))
    out, last = [], 0
    for tick, _, msg in events:
        out.append(msg.copy(time=max(0, tick - last)))
        last = tick
    return out


def conductor_track(prj: Project, include_markers: bool = True, ramp_resolution: float = .25, end_beat: float | None = None) -> mido.MidiTrack:
    ev = [(0, 0, mido.MetaMessage("track_name", name=prj.title[:60]))]
    for p in prj.tempo_map.stepped(ramp_resolution):
        ev.append((_tick(p.beat), 1, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(p.bpm))))
    for s in prj.tempo_map.time_sigs:
        ev.append((_tick(prj.tempo_map.bar_to_beat(s.bar)), 1, mido.MetaMessage("time_signature", numerator=s.num, denominator=s.den)))
    if include_markers:
        for m in prj.markers:
            ev.append((_tick(m.beat), 2, mido.MetaMessage("marker", text=m.name[:60])))
            if m.end_beat is not None:
                ev.append((_tick(m.end_beat), 2, mido.MetaMessage("marker", text=f"{m.name[:50]} END")))
        for blk in prj.blocks:
            ev.append((_tick(blk.start), 2, mido.MetaMessage("cue_marker", text=f"{blk.function}:{blk.name}"[:60])))
    end = max([e[0] for e in ev] + [_tick(prj.length_beats() if end_beat is None else end_beat)])
    tr = mido.MidiTrack(_abs_to_delta(ev))
    tr.append(mido.MetaMessage("end_of_track", time=max(0, end - sum(m.time for m in tr))))
    return tr


def window_notes(clips: Iterable[Clip], window: tuple[float, float] | None = None, channel: int | None = None) -> list[dict]:
    """Notes in project beats; with a window: only what sounds inside it, cut at its edges, times relative to its start."""
    out = []
    for c in clips:
        for n in c.notes:
            a, b = c.start + n.start, c.start + n.start + n.duration
            if window:
                if b <= window[0] + 1e-6 or a >= window[1] - 1e-6:
                    continue
                a, b = max(a, window[0]) - window[0], min(b, window[1]) - window[0]
            out.append({"pitch": n.pitch, "start": a, "duration": b - a, "velocity": n.velocity, "channel": n.channel if channel is None else channel})
    return out


def chase(events: Iterable[tuple[float, object, object]], start: float, end: float) -> list[tuple[float, object]]:
    """(time, key, event) -> [(time relative to start, event)] inside [start, end) plus, at 0, the last earlier value per key."""
    state, inside, at_start = {}, [], set()
    for t, key, e in sorted(events, key=lambda x: x[0]):
        if t < start - 1e-6:
            state[key] = e
        elif t < end - 1e-6:
            inside.append((max(0.0, t - start), e))
            if t <= start + 1e-6:
                at_start.add(key)
    return [(0.0, e) for k, e in state.items() if k not in at_start] + inside


def clips_to_track(name: str, clips: Iterable[Clip], channel: int | None = None,
                   window: tuple[float, float] | None = None) -> tuple[mido.MidiTrack, int]:
    """One SMF track. `window` = (start, end) in project beats: the section alone, starting at tick 0, with controller state chased."""
    clips = list(clips)
    lo, hi = window or (0.0, float("inf"))
    ev: list = [(0, 0, mido.MetaMessage("track_name", name=name[:60]))]
    notes = window_notes(clips, window, channel)
    for n in notes:
        ta, tb = _tick(n["start"]), max(_tick(n["start"]) + 1, _tick(n["start"] + n["duration"]))
        ev.append((ta, 3, mido.Message("note_on", note=n["pitch"], velocity=n["velocity"], channel=n["channel"])))
        ev.append((tb, 1, mido.Message("note_off", note=n["pitch"], velocity=0, channel=n["channel"])))

    def add(kind, order, key, make):
        for t, e in chase(((c.start + e.time, key(e), e) for c in clips for e in getattr(c, kind)), lo, hi):
            ev.append((_tick(t), order, make(e, e.channel if channel is None else channel)))
    add("programs", 0, lambda e: e.channel, lambda e, ch: mido.Message("program_change", program=e.program, channel=ch))
    add("cc", 2, lambda e: (e.controller, e.channel), lambda e, ch: mido.Message("control_change", control=e.controller, value=e.value, channel=ch))
    add("pitch_bend", 2, lambda e: e.channel, lambda e, ch: mido.Message("pitchwheel", pitch=e.value, channel=ch))
    add("aftertouch", 2, lambda e: (e.pitch, e.channel), lambda e, ch: mido.Message("aftertouch", value=e.value, channel=ch) if e.pitch is None
        else mido.Message("polytouch", note=e.pitch, value=e.value, channel=ch))
    return mido.MidiTrack(_abs_to_delta(ev)), len(notes)


def window_tempo_map(tm: TempoMap, window: tuple[float, float]) -> TempoMap:
    """Tempo map of a section on its own: starts at beat 0 with the tempo, ramp and meter that apply there."""
    a, b = window
    pts = sorted(tm.points, key=lambda p: p.beat)
    active = next((p for p in reversed(pts) if p.beat <= a + 1e-9), pts[0])
    out = [TempoPoint(beat=0, bpm=tm.bpm_at(a), ramp=active.ramp)]
    out += [TempoPoint(beat=p.beat - a, bpm=p.bpm, ramp=p.ramp) for p in pts if a + 1e-9 < p.beat < b - 1e-9]
    if out[-1].ramp:  # the ramp goes on past the section: end it at the value reached there
        out.append(TempoPoint(beat=b - a, bpm=tm.bpm_at(b)))
    bar0 = tm.beat_to_bar(a)[0]
    sigs = sorted(tm.time_sigs, key=lambda s: s.bar)
    cur = next((s for s in reversed(sigs) if s.bar <= bar0), sigs[0])
    return TempoMap(points=out, time_sigs=[TimeSig(bar=1, num=cur.num, den=cur.den)] +
                    [TimeSig(bar=s.bar - bar0 + 1, num=s.num, den=s.den) for s in sigs if s.bar > bar0 and tm.bar_to_beat(s.bar) < b - 1e-9])


def export_project(prj: Project, path: str | Path, tracks: Sequence[Track] | None = None, include_harmony_guide: bool = True,
                   window: tuple[float, float] | None = None, ramp_resolution: float = .25) -> dict:
    """SMF type 1: conductor (tempo/meter/markers) + one MIDI track per IR track. Texts are UTF-8."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mf = mido.MidiFile(type=1, ticks_per_beat=PPQ, charset="utf-8")
    sub = prj
    if window:
        sub = prj.model_copy(update={
            "tempo_map": window_tempo_map(prj.tempo_map, window), "blocks": [],
            "markers": [m.model_copy(update={"beat": m.beat - window[0], "end_beat": None}) for m in prj.markers if window[0] <= m.beat < window[1]]})
    mf.tracks.append(conductor_track(sub, ramp_resolution=ramp_resolution, end_beat=window[1] - window[0] if window else None))
    counts = {}
    for t in (tracks if tracks is not None else prj.tracks):
        if t.kind not in ("midi",):
            continue
        if t.role == "harmony_guide" and not include_harmony_guide:
            continue
        mt, n = clips_to_track(t.name, t.clips, out_channel(t), window=window)
        if len(mt) > 1:  # anything besides the name: a controller-only track counts too
            mf.tracks.append(mt)
            counts[t.name] = counts.get(t.name, 0) + n
    mf.save(path)
    return {"path": str(path), "tracks": len(mf.tracks), "notes_per_track": counts, "ppq": PPQ,
            "tempo_ramp_max_error_ms": round(prj.tempo_map.ramp_approximation_error(ramp_resolution), 3)}


def read_smf(path: str | Path) -> dict:
    """Read an SMF into plain structures (beats), including tempo map, meters, markers, per-track notes and CC."""
    try:
        mf = mido.MidiFile(str(path), charset="utf-8")
    except UnicodeDecodeError:  # files of other programs
        mf = mido.MidiFile(str(path), charset="latin-1")
        names = " ".join(getattr(m, "name", None) or getattr(m, "text", None) or "" for tr in mf.tracks for m in tr if m.is_meta)
        if re.search(r"[\u00c0-\u00ff]{3}", names):  # whole words of such letters: Cyrillic in the Windows code page, not accents
            try:
                mf = mido.MidiFile(str(path), charset="cp1251")
            except UnicodeDecodeError:
                pass
    tpq = mf.ticks_per_beat
    out = {"ticks_per_beat": tpq, "type": mf.type, "tempo": [], "time_signatures": [], "markers": [], "tracks": []}
    for ti, tr in enumerate(mf.tracks):
        t = 0
        name = f"Track {ti}"
        active: dict[tuple[int, int], list[tuple[int, int]]] = {}
        notes, ccs, pbs, pcs, at = [], [], [], [], []
        for msg in tr:
            t += msg.time
            beat = t / tpq
            if msg.type == "track_name":
                name = msg.name
            elif msg.type == "set_tempo":
                out["tempo"].append({"beat": round(beat, 6), "bpm": round(mido.tempo2bpm(msg.tempo), 4)})
            elif msg.type == "time_signature":
                out["time_signatures"].append({"beat": round(beat, 6), "num": msg.numerator, "den": msg.denominator})
            elif msg.type in ("marker", "cue_marker"):
                out["markers"].append({"beat": round(beat, 6), "text": msg.text, "type": msg.type})
            elif msg.type == "note_on" and msg.velocity > 0:
                active.setdefault((msg.channel, msg.note), []).append((t, msg.velocity))
            elif msg.type in ("note_off",) or (msg.type == "note_on" and msg.velocity == 0):
                stack = active.get((msg.channel, msg.note))
                if stack:
                    st, vel = stack.pop(0)
                    notes.append({"pitch": msg.note, "start": round(st / tpq, 6), "duration": round((t - st) / tpq, 6), "velocity": vel,
                                  "channel": msg.channel})
            elif msg.type == "control_change":
                ccs.append({"time": round(beat, 6), "controller": msg.control, "value": msg.value, "channel": msg.channel})
            elif msg.type == "pitchwheel":
                pbs.append({"time": round(beat, 6), "value": msg.pitch, "channel": msg.channel})
            elif msg.type == "program_change":
                pcs.append({"time": round(beat, 6), "program": msg.program, "channel": msg.channel})
            elif msg.type in ("aftertouch", "polytouch"):
                at.append({"time": round(beat, 6), "value": msg.value, "pitch": getattr(msg, "note", None), "channel": msg.channel})
        hanging = sum(len(v) for v in active.values())
        notes.sort(key=lambda n: (n["start"], n["pitch"]))
        out["tracks"].append({"index": ti, "name": name, "notes": notes, "cc": ccs, "pitch_bend": pbs, "programs": pcs,
                              "aftertouch": at, "hanging_notes": hanging})
    return out


def compare_notes(planned: Sequence[dict | NoteEv], actual: Sequence[dict], tol_beats: float = 1.0 / PPQ * 2) -> dict:
    """Exact comparison of note lists (pitch, start, duration, velocity, channel) within a tick tolerance."""
    def norm(n):
        if isinstance(n, NoteEv):
            n = n.model_dump()
        return (int(n["pitch"]), float(n["start"]), float(n["duration"]), int(n.get("velocity", 0)), int(n.get("channel", 0)))
    P = sorted(norm(n) for n in planned)
    A = sorted(norm(n) for n in actual)
    used = [False] * len(A)
    missing, mism = [], []
    for p in P:
        best = None
        for i, a in enumerate(A):
            if used[i] or a[0] != p[0] or abs(a[1] - p[1]) > tol_beats:
                continue
            best = i
            break
        if best is None:
            missing.append(p)
            continue
        used[best] = True
        a = A[best]
        if abs(a[2] - p[2]) > tol_beats or a[3] != p[3] or a[4] != p[4]:
            mism.append({"planned": p, "actual": a})
    extra = [A[i] for i, u in enumerate(used) if not u]
    return {"planned": len(P), "actual": len(A), "matched": len(P) - len(missing), "missing": missing[:20], "extra": extra[:20],
            "attribute_mismatches": mism[:20], "exact": not missing and not extra and not mism}
