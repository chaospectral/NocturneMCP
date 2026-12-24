"""Refining a project that lives in Cubase.

Cubase has no documented project format, so Nocturne never touches the .cpr. The way there and back:
  Cubase exports MIDI or DAWproject -> read_source() -> Nocturne project + a baseline (what Cubase had)
  -> any Nocturne work -> changes() -> write_changes(): a MIDI file with the changed and new tracks only, under new names,
  so an import adds tracks next to the originals and replaces nothing.
A later export from Cubase is merged three ways (baseline / Cubase / Nocturne) by merge().
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

import mido

from .compose.cubase_rules import CHORDS_ROLE, CHORDS_TRACK_NAME
from .ir.model import (AftertouchEv, CCEv, ChordEv, Clip, CompositionBlock, Marker, NoteEv, PitchBendEv, PluginRef, ProgramEv, Project, ScaleEv,
                       TempoMap, TempoPoint, TimeSig, Track, now_iso)
from .midi import smf
from .midi.channels import DRUM_ROLES, out_channel
from .theory.core import Note

TOL = 4 / smf.PPQ  # Cubase rounds to 480 ticks per quarter
MIN_NOTE = 1 / smf.PPQ
HOW_TO_EXPORT = ("Nocturne cannot read .cpr (no documented format). In Cubase open the project and use File > Export > MIDI File... "
                 "(turn Export Markers on, Export as Type 0 off, unmute the tracks you need); this is the preferred way. "
                 "File > Export > DAWproject... also carries colours, volume, pan and instrument names. Then pass that file here.")
_REV = re.compile(r"^(.*?)\s*\((?:Nocturne|RMIM) (\d+)\)$")
_ROLES = [("rhythm", r"drum|perc|kick|snare|hat|beat|rhythm|groove|удар|барабан|перкус|ритм"), ("bass", r"bass|бас\b|sub\b"),
          ("counter", r"counter|контрап|подголос"), ("choir", r"choir|voice|vocal|vox|хор|голос|вокал"), ("drone", r"drone|дрон"),
          ("arp", r"\barp|арпедж"), ("sequence", r"\bseq|секвен"), ("pad", r"pad|string|chord|пэд|пад\b|струн|аккорд"),
          ("lead", r"lead|melod|theme|solo|лид|мелод|тема|соло")]
_FUNCTIONS = [("intro", r"intro|вступ"), ("outro", r"outro|ending|coda|кода|финал|концовка"), ("climax", r"climax|кульмин|chorus|припев"),
              ("breakdown", r"break|спад"), ("interlude", r"interlude|bridge|интерлюд|бридж|проигрыш"), ("reprise", r"repris|реприз"),
              ("theme_b", r"theme b|verse 2|тема b|тема б"), ("theme_a", r"")]


def _match(table, name: str, default: str) -> str:
    return next((k for k, rx in table if re.search(rx, name, re.I)), default)


def base_name(name: str) -> tuple[str, int]:
    """'Lead (Nocturne 2)' -> ('Lead', 2); a name without the mark has revision 0."""
    m = _REV.match(name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


# ------------------------------------------------------------------------------------------------ reading
def read_source(path: str | Path) -> dict:
    """{format, tempo_map, has_tempo, markers [(beat, name)], tracks [Track], not_imported [..], warnings [..]}"""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in (".mid", ".midi"):
        out = _read_midi(path)
    elif ext == ".dawproject":
        out = _read_dawproject(path)
    else:
        raise ValueError(HOW_TO_EXPORT if ext == ".cpr" else f"'{ext}' is not supported. {HOW_TO_EXPORT}")
    out["tracks"], out["superseded"] = _latest_revisions(out["tracks"])
    if not out["tracks"]:
        raise ValueError(f"no MIDI events in {path.name}. {HOW_TO_EXPORT}")
    for i, t in enumerate(out["tracks"]):
        t.order = i
        chans = {e.channel for c in t.clips for kind in (c.notes, c.cc, c.pitch_bend, c.programs, c.aftertouch) for e in kind}
        nchans = {n.channel for c in t.clips for n in c.notes}
        t.role = _role(t, nchans)
        t.midi_channel = chans.pop() if len(chans) == 1 else -1 if chans else 0  # -1: every event keeps its own channel
        for c in t.clips:
            c.source, c.locked = "imported", True  # generators never overwrite them
    return out


def _role(t: Track, channels: set[int]) -> str:
    if t.name.startswith(CHORDS_TRACK_NAME.split(" (")[0]):
        return CHORDS_ROLE
    return "rhythm" if channels == {9} else _match(_ROLES, t.name, "other")


def _latest_revisions(tracks: list[Track]) -> tuple[list[Track], list[str]]:
    """After an import of Nocturne changes Cubase holds 'Lead' and 'Lead (Nocturne 1)': the highest revision is the current part."""
    top: dict[str, int] = {}
    for t in tracks:
        b, r = base_name(t.name)
        top[b] = max(top.get(b, 0), r)
    keep, old = [], []
    for t in tracks:
        b, r = base_name(t.name)
        if r < top[b]:
            old.append(t.name)
            continue
        t.name = b
        keep.append(t)
    return keep, old


def _bar_map(sigs: list[dict]) -> list[TimeSig]:
    """Time signatures at beats -> at bars."""
    out, bar, last = [], 1, 0.0
    for s in sorted(sigs, key=lambda s: s["beat"]):
        if out:
            bar += max(0, round((s["beat"] - last) / (out[-1].num * 4 / out[-1].den)))
        if out and out[-1].bar == bar:
            out.pop()
        out.append(TimeSig(bar=bar, num=s["num"], den=s["den"]))
        last = s["beat"]
    if not out or out[0].bar != 1 or sigs and min(s["beat"] for s in sigs) > TOL:
        out = [TimeSig(bar=1)] + [s for s in out if s.bar != 1]
    return out


def _tempo(points: list[TempoPoint], sigs: list[dict]) -> TempoMap:
    pts: list[TempoPoint] = []
    for p in sorted(points, key=lambda p: p.beat):
        if pts and abs(pts[-1].beat - p.beat) < 1e-6:
            pts.pop()
        if not pts or pts[-1].ramp or p.ramp or abs(pts[-1].bpm - p.bpm) > 1e-6:
            pts.append(p)
    if not pts or pts[0].beat > 1e-6:
        pts.insert(0, TempoPoint(beat=0, bpm=pts[0].bpm if pts else 120))
    return TempoMap(points=pts, time_sigs=_bar_map(sigs))


def _full_bars(tm: TempoMap, beat: float) -> float:
    bar, rest = tm.beat_to_bar(max(0.0, beat - 1e-6))
    return tm.bar_to_beat(bar + 1)


def _read_midi(path: Path) -> dict:
    d = smf.read_smf(path)
    tm = _tempo([TempoPoint(beat=x["beat"], bpm=x["bpm"]) for x in d["tempo"]], d["time_signatures"])
    kinds = (("notes", NoteEv), ("cc", CCEv), ("pitch_bend", PitchBendEv), ("programs", ProgramEv), ("aftertouch", AftertouchEv))
    tracks, warnings = [], []
    for x in d["tracks"]:
        parts = [(x["name"], x)]
        if d["type"] == 0:  # everything in one track: one Nocturne track per channel
            ch = sorted({e["channel"] for k, _ in kinds for e in x[k]})
            parts = [(f"{x['name']} ch {c + 1}", {k: [e for e in x[k] if e["channel"] == c] for k, _ in kinds}) for c in ch]
        if x["hanging_notes"]:
            warnings.append(f"{x['name']}: {x['hanging_notes']} note(s) without an end were left out")
        for name, src in parts:
            if not any(src[k] for k, _ in kinds):
                continue
            for n in src["notes"]:
                n["duration"] = max(n["duration"], MIN_NOTE)
            ev = {k: [cls(**e) for e in src[k]] for k, cls in kinds}
            end = max([n.start + n.duration for n in ev["notes"]] + [e.time for k, _ in kinds[1:] for e in ev[k]] + [1.0])
            tracks.append(Track(name=name.strip() or f"Track {len(tracks) + 1}", clips=[Clip(name=name, start=0, length=_full_bars(tm, end), **ev)]))
    marks = [(m["beat"], m["text"]) for m in d["markers"] if m["type"] == "marker" and not m["text"].endswith(" END")]
    return {"format": "MIDI", "tempo_map": tm, "has_tempo": bool(d["tempo"]), "markers": marks, "tracks": tracks, "not_imported": [],
            "warnings": warnings}


# ---- DAWproject: clips can be nested, looped, shifted and measured in beats or seconds
class _Daw:
    def __init__(self, root: ET.Element):
        self.root = root
        self.ids = {e.get("id"): e for e in root.iter() if e.get("id")}
        self.skipped: dict[str, int] = {}

    def skip(self, what: str):
        self.skipped[what] = self.skipped.get(what, 0) + 1

    @staticmethod
    def windows(clip: ET.Element, dur: float):
        """(content start, content end, offset in the clip) of every pass through the content, loops unrolled."""
        play = float(clip.get("playStart") or 0)
        ls, le = float(clip.get("loopStart") or 0), clip.get("loopEnd")
        if le is None or float(le) <= ls or dur >= 1e9:
            stop = clip.get("playStop")
            yield play, min(play + dur, float(stop)) if stop else play + dur, 0.0
            return
        pos, done = play, 0.0
        while done < dur - 1e-9:
            step = min(float(le) - pos, dur - done)
            if step <= 1e-9:
                return
            yield pos, pos + step, done
            done += step
            pos = ls

    def content(self, el: ET.Element, lo: float, hi: float, unit: str, bpm: float) -> tuple[list[dict], list[dict]]:
        """Notes and controllers of a timeline inside [lo, hi), times relative to lo. `unit` is the unit of el's times."""
        notes, ccs = [], []
        if el.tag == "Notes":
            for n in el.findall("Note"):
                a, b = float(n.get("time")), float(n.get("time")) + float(n.get("duration"))
                if a < lo - 1e-9 or a >= hi - 1e-9:  # like Cubase: a note that starts before the part is not played
                    continue
                notes.append({"pitch": int(n.get("key")), "start": a - lo, "duration": max(min(b, hi) - a, MIN_NOTE),
                              "velocity": max(1, min(127, round(float(n.get("vel") or .8) * 127))), "channel": max(0, min(15, int(n.get("channel") or 0)))})
        elif el.tag == "Points":
            tg = el.find("Target")
            if tg is not None and tg.get("expression") == "channelController" and tg.get("controller"):
                scale = 127 if el.get("unit") != "percent" else 1.27
                for p in el.findall("RealPoint"):
                    a = float(p.get("time"))
                    if lo - 1e-9 <= a < hi - 1e-9:
                        ccs.append({"time": a - lo, "controller": int(tg.get("controller")), "value": max(0, min(127, round(float(p.get("value")) * scale))),
                                    "channel": int(tg.get("channel") or 0)})
            else:
                self.skip("automation or expression lanes")
        elif el.tag in ("Audio", "Video", "Warps"):
            self.skip("audio clips")
        elif el.tag == "Clips":
            for c in el.findall("Clip"):
                n, k = self.clip(c, unit, bpm)
                a = float(c.get("time"))
                for x in n:
                    s = a + x["start"]
                    if lo - 1e-9 <= s < hi - 1e-9:
                        notes.append({**x, "start": s - lo, "duration": max(min(s + x["duration"], hi) - s, MIN_NOTE)})
                ccs += [{**x, "time": a + x["time"] - lo} for x in k if lo - 1e-9 <= a + x["time"] < hi - 1e-9]
        elif el.tag == "Lanes":
            for sub in el:
                n, k = self.content(sub, lo, hi, unit, bpm)
                notes += n
                ccs += k
        return notes, ccs

    def clip(self, c: ET.Element, unit: str, bpm: float) -> tuple[list[dict], list[dict]]:
        """Notes and controllers of one clip, times relative to its start, in the unit of the clip's own time."""
        if c.get("enable") == "false":
            self.skip("muted clips")
            return [], []
        inner = c.get("contentTimeUnit") or unit
        k = 1.0 if inner == unit else bpm / 60 if inner == "beats" else 60 / bpm  # own unit -> content unit
        body = list(c) or ([self.ids[c.get("reference")]] if c.get("reference") in self.ids else [])
        dur = float(c.get("duration")) * k if c.get("duration") else 1e9
        notes, ccs = [], []
        for el in body:
            for lo, hi, off in self.windows(c, dur):
                n, cc = self.content(el, lo, hi, inner, bpm)
                notes += [{**x, "start": (x["start"] + off) / k, "duration": x["duration"] / k} for x in n]
                ccs += [{**x, "time": (x["time"] + off) / k} for x in cc]
        return notes, ccs


def _read_dawproject(path: Path) -> dict:
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("project.xml"))
    daw = _Daw(root)
    tr, arr = root.find("Transport"), root.find("Arrangement")
    bpm0 = float(tr.find("Tempo").get("value")) if tr is not None and tr.find("Tempo") is not None else 120.0
    ts = tr.find("TimeSignature") if tr is not None else None
    sigs = [{"beat": 0.0, "num": int(ts.get("numerator")), "den": int(ts.get("denominator"))}] if ts is not None else []
    points = [TempoPoint(beat=0, bpm=bpm0)]
    if arr is not None:
        ta, sa = arr.find("TempoAutomation"), arr.find("TimeSignatureAutomation")
        for p in ta.findall("RealPoint") if ta is not None and ta.get("timeUnit") != "seconds" else []:
            points.append(TempoPoint(beat=float(p.get("time")), bpm=float(p.get("value")), ramp=p.get("interpolation") == "linear"))
        for p in sa.findall("TimeSignaturePoint") if sa is not None and sa.get("timeUnit") != "seconds" else []:
            sigs.append({"beat": float(p.get("time")), "num": int(p.get("numerator")), "den": int(p.get("denominator"))})
    tm = _tempo(points, sigs)
    lanes = arr.find("Lanes") if arr is not None else None
    unit = (lanes.get("timeUnit") if lanes is not None else None) or "beats"

    def to_beats(t: float, u: str) -> float:
        return tm.seconds_to_beats(t) if u == "seconds" and t > 0 else t

    by_track: dict[str, list[Clip]] = {}

    def add(tid: str, notes: list[dict], ccs: list[dict], at: float, length: float | None, u: str, name: str):
        """Times are relative to `at`; everything in unit u."""
        if not notes and not ccs:
            return
        start = to_beats(at, u)
        ns = []
        for n in notes:
            a, b = to_beats(at + n["start"], u), to_beats(at + n["start"] + n["duration"], u)
            ns.append(NoteEv(**{**n, "start": round(max(0.0, a - start), 6), "duration": round(max(b - a, MIN_NOTE), 6)}))
        cc = [CCEv(**{**c, "time": round(max(0.0, to_beats(at + c["time"], u) - start), 6)}) for c in ccs]
        end = to_beats(at + length, u) - start if length else _full_bars(tm, start + max([n.start + n.duration for n in ns] + [c.time for c in cc])) - start
        by_track.setdefault(tid, []).append(Clip(name=name, start=round(start, 6), length=round(end, 6), notes=ns, cc=cc))

    def walk(el: ET.Element, tid: str | None, u: str):
        tid, u = el.get("track") or tid, el.get("timeUnit") or u
        if el.tag == "Clips":
            for c in el.findall("Clip"):
                at = float(c.get("time"))
                n, k = daw.clip(c, u, tm.bpm_at(to_beats(at, u)))
                add(tid, n, k, at, float(c.get("duration")) if c.get("duration") else None, u, c.get("name") or "")
        elif el.tag == "Lanes":
            for sub in el:
                walk(sub, tid, u)
        elif el.tag in ("Notes", "Points"):
            n, k = daw.content(el, 0.0, 1e9, u, bpm0)
            add(tid, n, k, 0.0, None, u, "")
    if lanes is not None:
        walk(lanes, None, unit)

    tracks, silent = [], []
    for t in root.find("Structure").iter("Track") if root.find("Structure") is not None else []:
        clips = by_track.get(t.get("id"))
        if not clips:
            if "audio" in (t.get("contentType") or "") and t.find("Channel") is not None and t.find("Channel").get("role") == "regular":
                silent.append(t.get("name") or "?")
            continue
        o = Track(name=(t.get("name") or f"Track {len(tracks) + 1}").strip(), clips=sorted(clips, key=lambda c: c.start))
        if re.match(r"#[0-9a-fA-F]{6}", t.get("color") or ""):
            o.color = t.get("color")[:7].upper()
        ch = t.find("Channel")
        if ch is not None:
            v, pan, mute = ch.find("Volume"), ch.find("Pan"), ch.find("Mute")
            if v is not None and v.get("unit") == "linear":
                o.volume_db = round(20 * math.log10(max(float(v.get("value")), 1e-5)), 2)
            if pan is not None:
                lo, hi = float(pan.get("min") or 0), float(pan.get("max") or 1)
                o.pan = round((float(pan.get("value")) - lo) / ((hi - lo) or 1) * 2 - 1, 4)
            o.mute = mute is not None and mute.get("value") == "true"
            dev = next((x for x in ch.iterfind("Devices/*") if x.get("deviceRole") == "instrument"), None)
            if dev is not None:
                o.instrument = PluginRef(name=dev.get("deviceName"), vendor=dev.get("deviceVendor"), vst3_class_id=dev.get("deviceID"),
                                         format="VST3" if dev.tag == "Vst3Plugin" else dev.tag)
        tracks.append(o)
    marks = [(to_beats(float(m.get("time")), unit), m.get("name") or "") for m in root.iterfind("Arrangement/Markers/Marker")]
    lost = [f"{v} x {k}" for k, v in daw.skipped.items()] + ([f"audio tracks: {', '.join(silent)}"] if silent else [])
    return {"format": "DAWproject", "tempo_map": tm, "has_tempo": True, "markers": marks, "tracks": tracks, "not_imported": lost, "warnings": []}


# ------------------------------------------------------------------------------------------------ a new project
def _sounding(tracks: list[Track], a: float, b: float) -> list[dict]:
    return [n for t in tracks if t.role not in DRUM_ROLES and not t.mute for n in smf.window_notes(t.clips, (a, b))]


def build_project(src: dict, title: str, style: str, sections: list[dict] | None = None) -> tuple[Project, dict]:
    """Project with sections (given, or from the markers), detected scales and chords. Detected values carry a confidence."""
    from .theory.analysis import detect_modes
    tm: TempoMap = src["tempo_map"]
    p = Project(title=title, style={style: 1.0}, tempo_map=tm, tracks=src["tracks"], concept="Imported from Cubase")
    end = _full_bars(tm, max(c.start + n.start + n.duration for t in p.tracks for c in t.clips for n in c.notes) if any(
        c.notes for t in p.tracks for c in t.clips) else p.length_beats())
    if sections:
        starts, bar = [], 1
        for s in sections:
            bar = int(s.get("bar", bar))
            starts.append((tm.bar_to_beat(bar), s["name"]))
            bar += int(s.get("bars", 0))
        if sections[-1].get("bars"):
            end = max(end, tm.bar_to_beat(bar))
    else:
        starts = [(b, n) for b, n in src["markers"] if b < end - 1e-6]
    starts = sorted({round(b, 6): n for b, n in reversed(starts)}.items()) or [(0.0, "Song")]
    if starts[0][0] > 1e-6:
        starts.insert(0, (0.0, "Start"))
    meter = (tm.time_sigs[0].num, tm.time_sigs[0].den)
    found = []
    for i, (a, name) in enumerate(starts):
        z = starts[i + 1][0] if i + 1 < len(starts) else end
        name = re.sub(r"^(?:Nocturne|RMIM): ", "", name).strip() or f"Part {i + 1}"
        b = CompositionBlock(name=name, function=_match(_FUNCTIONS, name, "theme_a"), start=a, end=z, meter=meter)
        ns = _sounding(p.tracks, a, z)
        if ns:
            h = detect_modes([Note(n["pitch"], n["start"], n["duration"], n["velocity"]) for n in ns], meter[0], top=1)[0]
            b.tonal_center, b.mode = h.root, h.mode
            p.scales.append(ScaleEv(start=a, end=z, root_pc=h.root, mode=h.mode, name=h.scale.name(), confidence=round(h.confidence, 3)))
            found.append({"section": name, "scale": h.scale.name(), "confidence": round(h.confidence, 2)})
        p.blocks.append(b)
        p.markers.append(Marker(beat=a, name=name, end_beat=z))
    chord_track = next((t for t in p.tracks if t.role == CHORDS_ROLE), None) or next(
        (t for t in p.tracks if re.search(r"chord|harmon|аккорд|гармон", t.name, re.I)), None)
    p.harmony = _chords(p, [chord_track] if chord_track else [t for t in p.tracks if not t.mute], end)
    for b in p.blocks:
        b.harmony = [h for h in p.harmony if b.start - 1e-6 <= h.start < b.end - 1e-6]
    return p, {"scales": found, "chords_from": chord_track.name if chord_track else "estimated per bar from all melodic tracks"}


def _chords(p: Project, tracks: list[Track], end: float) -> list[ChordEv]:
    """One chord per bar: the longest-sounding pitch classes that form a known chord."""
    from .theory.core import CHORD_TEMPLATES, identify_chord
    notes = [n for t in tracks if t.role not in DRUM_ROLES for n in smf.window_notes(t.clips)]
    edges = sorted({b.start for b in p.blocks} | {p.tempo_map.bar_to_beat(i) for i in range(1, p.tempo_map.beat_to_bar(max(0.0, end - 1e-6))[0] + 2)})
    out: list[ChordEv] = []
    for a, z in zip(edges, edges[1:]):
        if a >= end - 1e-6:
            break
        weight: dict[int, float] = {}
        inside = [(n, min(n["start"] + n["duration"], z) - max(n["start"], a)) for n in notes if n["start"] < z - 1e-6 and n["start"] + n["duration"] > a + 1e-6]
        for n, d in inside:
            weight[n["pitch"] % 12] = weight.get(n["pitch"] % 12, 0) + d
        if len(weight) < 3:
            continue
        order = sorted(weight, key=weight.get, reverse=True)
        if len(order) > 3 and weight[order[3]] < .5 * weight[order[2]]:
            order = order[:3]  # a passing note is not a chord tone
        bass = min(inside, key=lambda x: x[0]["pitch"])[0]["pitch"] % 12
        hit = None
        for k in (4, 3):
            pcs = set(order[:k])
            c = identify_chord(pcs, bass if bass in pcs else None) if len(pcs) == k else None
            if c and set(c.pcs) == pcs and c.quality in CHORD_TEMPLATES and c.quality != "cluster":
                hit = c
                break
        if not hit:
            continue
        if out and out[-1].symbol == hit.symbol() and abs(out[-1].start + out[-1].duration - a) < 1e-6 and not any(abs(b.start - a) < 1e-6 for b in p.blocks):
            out[-1].duration += z - a
        else:
            out.append(ChordEv(start=a, duration=z - a, symbol=hit.symbol(), root_pc=hit.root, quality=hit.quality, bass_pc=hit.bass))
    return out


# ------------------------------------------------------------------------------------------------ comparing
def _events(t: Track, bounds: set[float]) -> dict:
    """What the track plays, independent of clips: a note cut only because a part ends there counts as one note,
    a controller repeated with the same value counts once."""
    from .midi.channels import dedupe_overlaps
    ch = out_channel(t)
    notes, last = [], {}
    for n in sorted(dedupe_overlaps(smf.window_notes(t.clips, None, ch)), key=lambda n: (n["start"], n["pitch"])):
        k = (n["pitch"], n["channel"])
        prev = last.get(k)
        if prev and prev["velocity"] == n["velocity"] and abs(prev["start"] + prev["duration"] - n["start"]) < TOL and any(abs(n["start"] - b) < TOL for b in bounds):
            prev["duration"] = n["start"] + n["duration"] - prev["start"]
            continue
        last[k] = dict(n)
        notes.append(last[k])
    ctl = []
    for kind, key, val in (("cc", lambda e: e.controller, lambda e: e.value), ("pitch_bend", lambda e: 0, lambda e: e.value),
                           ("programs", lambda e: 0, lambda e: e.program), ("aftertouch", lambda e: -1 if e.pitch is None else e.pitch, lambda e: e.value)):
        state: dict = {}
        for time, e in sorted(((c.start + e.time, e) for c in t.clips for e in getattr(c, kind)), key=lambda x: x[0]):
            k = (kind, key(e), e.channel if ch is None else ch)
            if state.get(k) != val(e):
                state[k] = val(e)
                ctl.append((*k, val(e), time))
    return {"notes": notes, "ctl": sorted(ctl)}


def same(a: Track, b: Track, bounds: set[float] = frozenset()) -> bool:
    x, y = _events(a, bounds), _events(b, bounds)
    return (smf.compare_notes(x["notes"], y["notes"], tol_beats=TOL)["exact"] and len(x["ctl"]) == len(y["ctl"])
            and all(p[:4] == q[:4] and abs(p[4] - q[4]) <= TOL for p, q in zip(x["ctl"], y["ctl"])))


def _bounds(p: Project) -> set[float]:
    return {b.start for b in p.blocks} | {b.end for b in p.blocks}


def _bars(p: Project, was: Track | None, now: Track) -> tuple[list[list[int]], int, int]:
    """Changed bars as ranges, notes added, notes removed."""
    def keys(t):
        return {(n["pitch"], round(n["start"] * 48), round(n["duration"] * 48), n["velocity"]): n["start"] for n in _events(t, _bounds(p))["notes"]} if t else {}
    a, b = keys(was), keys(now)
    diff = sorted({p.tempo_map.beat_to_bar(x[k] + TOL)[0] for x, y in ((a, b), (b, a)) for k in x if k not in y})
    out: list[list[int]] = []
    for bar in diff:
        if out and bar == out[-1][1] + 1:
            out[-1][1] = bar
        else:
            out.append([bar, bar])
    return out, len([k for k in b if k not in a]), len([k for k in a if k not in b])


# ------------------------------------------------------------------------------------------------ baseline on disk
class State:
    """What Cubase holds as far as Nocturne knows: workspace/cubase/<project id>/state.json. The project database is not changed."""

    def __init__(self, ws: Path, prj: Project):
        self.dir = ws / "cubase" / prj.id
        self.file = self.dir / "state.json"
        d = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        self.known = bool(d)
        self.source, self.revision = d.get("source"), d.get("revision", 0)
        self.cpr = d.get("cpr")  # the project file, when it is refined live
        self.tempo = TempoMap.model_validate(d["tempo"]) if d.get("tempo") else None
        self.tracks = {k: Track.model_validate(v) for k, v in d.get("tracks", {}).items()}

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps({"source": self.source, "revision": self.revision, "cpr": self.cpr, "tempo": self.tempo.model_dump() if self.tempo else None,
                                   "tracks": {k: t.model_dump() for k, t in self.tracks.items()}}, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.file)


def source_info(path: Path, src: dict) -> dict:
    return {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "format": src["format"], "read_at": now_iso()}


def as_exported(prj: Project) -> dict[str, Track]:
    """The project the way cubase_export_project writes it: the baseline when Cubase got it from Nocturne."""
    from .compose import cubase_rules
    p = prj.model_copy(deep=True)
    if p.harmony and p.blocks:
        cubase_rules.apply_all(p)
    return {t.id: t for t in p.tracks if t.kind == "midi"}


def _own_guide(t: Track) -> bool:
    """Nocturne's generated chords track, rebuilt at every push and export (an imported or hand-written one is locked)."""
    return t.role == CHORDS_ROLE and not any(c.locked for c in t.clips)


def merge(prj: Project, src: dict, state: State, on_conflict: str = "report") -> dict:
    """Bring the edits made in Cubase into the project. Baseline = last known Cubase state. Tracks are matched by name.
    Changed on both sides: 'report' keeps the Nocturne version and says so, 'cubase' takes the Cubase version, 'nocturne' keeps Nocturne's for good."""
    base = state.tracks if state.known else as_exported(prj)
    edges = _bounds(prj)
    key = lambda name: base_name(name)[0].strip()[:48]  # noqa: E731
    mine: dict[str, list[Track]] = {}
    for t in prj.tracks:
        if t.kind == "midi":
            mine.setdefault(CHORDS_ROLE if t.role == CHORDS_ROLE else key(t.name), []).append(t)  # the guide track has a fixed role, not a fixed name
    out = {"updated_from_cubase": [], "new_from_cubase": [], "conflicts": [], "kept_nocturne_changes": [], "unchanged": [], "missing_in_cubase": []}
    seen, new_base = set(), dict(base)
    for f in src["tracks"]:
        group = mine.get(CHORDS_ROLE if f.role == CHORDS_ROLE else key(f.name), [])
        t = group.pop(0) if group else None
        if t is None:
            f.order = max([x.order for x in prj.tracks] + [-1]) + 1
            prj.tracks.append(f)
            new_base[f.id] = f.model_copy(deep=True)
            seen.add(f.id)
            out["new_from_cubase"].append(f.name)
            continue
        seen.add(t.id)
        b = base.get(t.id)
        f.role = t.role  # the role decides about the channel: compare like with like
        there, here = b is None or not same(f, b, edges), b is None or not same(t, b, edges)
        if same(f, t, edges):
            out["unchanged"].append(t.name)
        elif not there:
            if not _own_guide(t):
                out["kept_nocturne_changes"].append(t.name)
        elif here and on_conflict != "cubase":
            bars = _bars(prj, t, f)[0]
            out["conflicts"].append({"track": t.name, "bars": bars, "kept": "Nocturne"})
            if on_conflict == "report":
                continue  # the old baseline stays: the conflict is reported again until it is decided
        else:
            bars = _bars(prj, t, f)[0]
            t.clips, t.midi_channel = f.model_copy(deep=True).clips, f.midi_channel
            out["updated_from_cubase"].append({"track": t.name, "bars": bars})
        new_base[t.id] = f.model_copy(deep=True, update={"id": t.id})
    out["missing_in_cubase"] = [t.name for t in prj.tracks if t.kind == "midi" and t.id not in seen and t.role != CHORDS_ROLE and any(c.notes for c in t.clips)]
    # The baseline of a missing track stays: a muted or unselected track may be absent from an export, that does not make it new.
    if src["has_tempo"]:
        def flat(tm):
            return [(round(x.beat, 2), round(x.bpm, 2)) for x in _tempo(tm.stepped(), []).points], [(s.bar, s.num, s.den) for s in tm.time_sigs]
        if flat(src["tempo_map"]) != flat(prj.tempo_map):
            prj.tempo_map = src["tempo_map"]
            out["tempo"] = "taken from Cubase"
        state.tempo = src["tempo_map"].model_copy(deep=True)
    state.tracks = new_base
    return out


# ------------------------------------------------------------------------------------------------ the way back
def changes(prj: Project, state: State) -> dict:
    edges = _bounds(prj)
    out = {"changed": [], "new": [], "unchanged": [], "not_in_nocturne": []}
    ids = set()
    for t in sorted(prj.tracks, key=lambda t: t.order):
        if t.kind != "midi":
            continue
        ids.add(t.id)
        b = state.tracks.get(t.id)
        if not any(c.notes or c.cc or c.pitch_bend or c.programs or c.aftertouch for c in t.clips) and b is None:
            continue
        if _own_guide(t):
            continue  # part of the full export, not a change of the music
        if b is not None and same(t, b, edges):
            out["unchanged"].append(t.name)
            continue
        bars, plus, minus = _bars(prj, b, t)
        out["new" if b is None else "changed"].append({"id": t.id, "track": t.name, "bars": bars, "notes_added": plus, "notes_removed": minus,
                                                       "controllers_changed": b is not None and _events(t, edges)["ctl"] != _events(b, edges)["ctl"]})
    out["not_in_nocturne"] = [t.name for k, t in state.tracks.items() if k not in ids]
    out["tempo_changed"] = state.tempo is not None and state.tempo.model_dump() != prj.tempo_map.model_dump()
    return out


def _range(bars: list[list[int]]) -> str:
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in bars) or "—"


def write_changes(prj: Project, state: State, out_root: Path, only: list[str] | None = None) -> dict:
    """New folder with Nocturne_Changes.mid, Changes.json and Cubase_Steps.md. Raises ValueError when there is nothing to hand over."""
    from .export.cubase import safe
    diff = changes(prj, state)
    items = [(k, x) for k in ("changed", "new") for x in diff[k] if not only or x["track"] in only or x["id"] in only]
    if only:
        unknown = [n for n in only if n not in {t.name for t in prj.tracks} | {t.id for t in prj.tracks}]
        if unknown:
            raise ValueError(f"no such track(s): {unknown}")
    if not items:
        raise ValueError("nothing to export: every track is the same as in the last file from Cubase" + (" (tempo differs)" if diff["tempo_changed"] else ""))
    rev = state.revision + 1
    root = out_root / f"{safe(prj.title)}_Cubase_Changes_{rev:02d}_{datetime.now():%Y%m%d-%H%M%S}"
    root.mkdir(parents=True)
    mf = mido.MidiFile(type=1, ticks_per_beat=smf.PPQ, charset="utf-8")
    # On purpose no tempo, meter or markers: the import must not change those of the open Cubase project.
    mf.tracks.append(mido.MidiTrack([mido.MetaMessage("track_name", name=f"{prj.title[:40]} changes"), mido.MetaMessage("end_of_track")]))
    planned = []
    for kind, x in items:
        t = prj.track(x["id"])
        x["name_in_cubase"] = f"{base_name(t.name)[0].strip()[:48]} (Nocturne {rev})"
        mt, _ = smf.clips_to_track(x["name_in_cubase"], t.clips, out_channel(t))
        mf.tracks.append(mt)
        planned.append((x, t))
    mid = root / "Nocturne_Changes.mid"
    mf.save(mid)
    back = smf.read_smf(mid)
    wrong = []
    for (x, t), r in zip(planned, back["tracks"][1:]):
        from .midi.channels import dedupe_overlaps
        if r["name"] != x["name_in_cubase"] or not smf.compare_notes(dedupe_overlaps(smf.window_notes(t.clips, None, out_channel(t))), r["notes"])["exact"]:
            wrong.append(x["track"])
    ok = not wrong and len(back["tracks"]) == len(items) + 1 and not back["tempo"]
    report = {"project": prj.title, "revision": rev, "source": state.source, "changed": [x for k, x in items if k == "changed"],
              "new": [x for k, x in items if k == "new"], "unchanged": diff["unchanged"], "tempo_changed": diff["tempo_changed"],
              "file_verified": ok, "wrong_tracks": wrong}
    (root / "Changes.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    (root / "Cubase_Steps.md").write_text(_steps(prj, report), encoding="utf-8", newline="\n")
    state.revision = rev
    return {"root": str(root), "midi": str(mid), "steps": str(root / "Cubase_Steps.md"), **report}


def _steps(prj: Project, r: dict) -> str:
    L = [f"# {prj.title}: правки Nocturne {r['revision']} для Cubase", "",
         "Файл `Nocturne_Changes.mid` содержит только изменённые и новые дорожки. Проект `.cpr` Nocturne не открывает и не меняет.", "",
         "1. Откройте проект в Cubase и сохраните его под новым именем: *File › Save New Version*.",
         "2. *File › Import › MIDI File…* → `Nocturne_Changes.mid`. Если Cubase спросит, создать ли новый проект, ответьте «нет».",
         "   Дорожки должны начаться с такта 1. Если они сдвинуты, поставьте левый локатор на 1.1.1.0 и импортируйте снова.",
         "   Темпа, размера и маркеров в файле нет, поэтому ваши не изменятся.", ""]
    if r["changed"]:
        L += ["3. Для изменённых дорожек перетащите новые партии на дорожку с вашим инструментом (или направьте новую дорожку на него),",
              "   затем заглушите старые партии. Удаляйте их, только когда результат устроит.", "",
              "| Дорожка в проекте | Новая дорожка | Изменены такты | Нот добавлено / убрано |", "|---|---|---|---|"]
        L += [f"| {x['track']} | {x['name_in_cubase']} | {_range(x['bars'])}{' (контроллеры)' if x['controllers_changed'] else ''} | {x['notes_added']} / {x['notes_removed']} |"
              for x in r["changed"]] + [""]
    if r["new"]:
        L += ["4. Новым дорожкам назначьте инструмент:" if r["changed"] else "3. Новым дорожкам назначьте инструмент:", ""]
        L += [f"- {x['name_in_cubase']}: такты {_range(x['bars'])}" for x in r["new"]] + [""]
    if r["tempo_changed"]:
        L += ["В Nocturne изменён темп или размер. Внесите это в Tempo Track вручную:", ""]
        L += [f"- такт {prj.tempo_map.beat_to_bar(x.beat)[0]}: {x.bpm:g} BPM{' (плавно)' if x.ramp else ''}" for x in prj.tempo_map.points]
        L += [f"- такт {s.bar}: размер {s.num}/{s.den}" for s in prj.tempo_map.time_sigs] + [""]
    L += ["Чтобы продолжить после правок в Cubase, снова экспортируйте MIDI и скажите Nocturne «обнови проект из Cubase».",
          "Пометку `(Nocturne N)` в имени дорожки сохраните: по ней Nocturne узнаёт свою версию партии.", ""]
    return "\n".join(L)
