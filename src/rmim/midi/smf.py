"""Standard MIDI File export/import for the MPIR (type 1, PPQ 960) with verification helpers."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, Sequence

import mido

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


def conductor_track(prj: Project, include_markers: bool = True, ramp_resolution: float = .25) -> mido.MidiTrack:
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
    end = max([e[0] for e in ev] + [_tick(prj.length_beats())])
    tr = mido.MidiTrack(_abs_to_delta(ev))
    tr.append(mido.MetaMessage("end_of_track", time=max(0, end - sum(m.time for m in tr))))
    return tr


def clips_to_track(name: str, clips: Iterable[Clip], channel: int | None = None, offset_beats: float = 0.0,
                   window: tuple[float, float] | None = None) -> tuple[mido.MidiTrack, int]:
    ev: list = [(0, 0, mido.MetaMessage("track_name", name=name[:60]))]
    count = 0
    for c in clips:
        base = c.start - offset_beats
        for n in c.notes:
            a = base + n.start
            b = a + n.duration
            if window and (a < window[0] - 1e-9 or a >= window[1] - 1e-9):
                continue
            if window:
                b = min(b, window[1])
                a -= 0
            ch = n.channel if channel is None else channel
            ta, tb = _tick(a), max(_tick(a) + 1, _tick(b))
            ev.append((ta, 3, mido.Message("note_on", note=n.pitch, velocity=n.velocity, channel=ch)))
            ev.append((tb, 1, mido.Message("note_off", note=n.pitch, velocity=0, channel=ch)))
            count += 1
        for cc in c.cc:
            t = base + cc.time
            if window and not window[0] <= t < window[1]:
                continue
            ev.append((_tick(t), 2, mido.Message("control_change", control=cc.controller, value=cc.value, channel=cc.channel if channel is None else channel)))
        for pb in c.pitch_bend:
            t = base + pb.time
            if window and not window[0] <= t < window[1]:
                continue
            ev.append((_tick(t), 2, mido.Message("pitchwheel", pitch=pb.value, channel=pb.channel if channel is None else channel)))
        for pg in c.programs:
            t = base + pg.time
            ev.append((_tick(t), 0, mido.Message("program_change", program=pg.program, channel=pg.channel if channel is None else channel)))
        for at in c.aftertouch:
            t = base + at.time
            if at.pitch is None:
                ev.append((_tick(t), 2, mido.Message("aftertouch", value=at.value, channel=at.channel)))
            else:
                ev.append((_tick(t), 2, mido.Message("polytouch", note=at.pitch, value=at.value, channel=at.channel)))
    if window:
        ev = [(max(0, t - _tick(window[0] - offset_beats)) if t else 0, o, m) for t, o, m in ev]
    return mido.MidiTrack(_abs_to_delta(ev)), count


def export_project(prj: Project, path: str | Path, tracks: Sequence[Track] | None = None, include_harmony_guide: bool = True,
                   window: tuple[float, float] | None = None, ramp_resolution: float = .25) -> dict:
    """SMF type 1: conductor (tempo/meter/markers) + one MIDI track per IR track."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    mf = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    sub = prj
    if window:
        # tempo map of a window starting at 0 (assumes constant tempo inside the window if it starts later)
        sub = prj.model_copy(deep=True)
        bpm0 = prj.tempo_map.bpm_at(window[0])
        sub.tempo_map = TempoMap(points=[TempoPoint(beat=0, bpm=bpm0)] + [TempoPoint(beat=p.beat - window[0], bpm=p.bpm, ramp=p.ramp)
                                                                        for p in prj.tempo_map.points if window[0] < p.beat < window[1]],
                                 time_sigs=prj.tempo_map.time_sigs)
        sub.markers = [m.model_copy(update={"beat": m.beat - window[0], "end_beat": None}) for m in prj.markers if window[0] <= m.beat < window[1]]
        sub.blocks = []
    mf.tracks.append(conductor_track(sub, ramp_resolution=ramp_resolution))
    counts = {}
    for t in (tracks if tracks is not None else prj.tracks):
        if t.kind not in ("midi",):
            continue
        if t.role == "harmony_guide" and not include_harmony_guide:
            continue
        mt, n = clips_to_track(t.name, t.clips, None, offset_beats=window[0] if window else 0.0, window=window)
        if n:
            mf.tracks.append(mt)
            counts[t.name] = n
    mf.save(path)
    return {"path": str(path), "tracks": len(mf.tracks), "notes_per_track": counts, "ppq": PPQ,
            "tempo_ramp_max_error_ms": round(prj.tempo_map.ramp_approximation_error(ramp_resolution), 3)}


def read_smf(path: str | Path) -> dict:
    """Read an SMF into plain structures (beats), including tempo map, meters, markers, per-track notes and CC."""
    mf = mido.MidiFile(str(path))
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
