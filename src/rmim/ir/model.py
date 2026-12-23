"""Musical Project Intermediate Representation (MPIR) — DAW-independent model.

Times are stored in quarter-note beats (musical) and converted to seconds through the TempoMap
(absolute). Every object carries a stable id that never depends on track order.
"""
from __future__ import annotations

import hashlib
import json
import math
import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0.0"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class TempoPoint(BaseModel):
    beat: float
    bpm: float
    ramp: bool = False  # linear ramp (in beats) to the next point


class TimeSig(BaseModel):
    bar: int  # 1-based bar where it takes effect
    num: int = 4
    den: int = 4


class TempoMap(BaseModel):
    points: list[TempoPoint] = Field(default_factory=lambda: [TempoPoint(beat=0, bpm=120)])
    time_sigs: list[TimeSig] = Field(default_factory=lambda: [TimeSig(bar=1)])

    def _segments(self):
        pts = sorted(self.points, key=lambda p: p.beat)
        for i, p in enumerate(pts):
            nxt = pts[i + 1] if i + 1 < len(pts) else None
            yield p, nxt

    def beats_to_seconds(self, beat: float) -> float:
        t = 0.0
        for p, nxt in self._segments():
            end = nxt.beat if nxt else math.inf
            if beat <= p.beat:
                break
            span = min(beat, end) - p.beat
            if p.ramp and nxt and nxt.bpm != p.bpm:
                b0, b1 = p.bpm, nxt.bpm
                L = nxt.beat - p.beat
                k = (b1 - b0) / L
                # integral of 60/(b0 + k x) dx from 0..span
                t += 60.0 / k * math.log((b0 + k * span) / b0)
            else:
                t += span * 60.0 / p.bpm
            if beat <= end:
                break
        return t

    def seconds_to_beats(self, sec: float, tol: float = 1e-7) -> float:
        lo, hi = 0.0, max(1.0, sec * 10)
        while self.beats_to_seconds(hi) < sec:
            hi *= 2
        for _ in range(100):
            mid = (lo + hi) / 2
            if self.beats_to_seconds(mid) < sec:
                lo = mid
            else:
                hi = mid
            if hi - lo < tol:
                break
        return (lo + hi) / 2

    def bpm_at(self, beat: float) -> float:
        cur = None
        for p, nxt in self._segments():
            if p.beat <= beat:
                cur = (p, nxt)
        if cur is None:
            return self.points[0].bpm
        p, nxt = cur
        if p.ramp and nxt and beat < nxt.beat:
            return p.bpm + (nxt.bpm - p.bpm) * (beat - p.beat) / (nxt.beat - p.beat)
        return p.bpm

    def bar_to_beat(self, bar: float) -> float:
        """1-based (fractional) bar -> beats, honouring time signature changes."""
        sigs = sorted(self.time_sigs, key=lambda s: s.bar)
        beat = 0.0
        for i, s in enumerate(sigs):
            nxt_bar = sigs[i + 1].bar if i + 1 < len(sigs) else math.inf
            bar_len = s.num * 4.0 / s.den
            if bar <= nxt_bar:
                return beat + (bar - s.bar) * bar_len
            beat += (nxt_bar - s.bar) * bar_len
        return beat

    def beat_to_bar(self, beat: float) -> tuple[int, float]:
        sigs = sorted(self.time_sigs, key=lambda s: s.bar)
        acc = 0.0
        for i, s in enumerate(sigs):
            bar_len = s.num * 4.0 / s.den
            nxt_bar = sigs[i + 1].bar if i + 1 < len(sigs) else math.inf
            seg = (nxt_bar - s.bar) * bar_len
            if beat < acc + seg:
                k = (beat - acc) / bar_len
                return s.bar + int(math.floor(k + 1e-9)), round((k - math.floor(k + 1e-9)) * bar_len, 6)
            acc += seg
        return 1, 0.0

    def stepped(self, resolution_beats: float = .25) -> list[TempoPoint]:
        """Approximate ramps with steps (for SMF/DAWs without ramps)."""
        out = []
        for p, nxt in self._segments():
            if p.ramp and nxt:
                b = p.beat
                while b < nxt.beat - 1e-9:
                    mid = min(b + resolution_beats / 2, nxt.beat)
                    out.append(TempoPoint(beat=round(b, 6), bpm=round(self.bpm_at(mid), 4)))
                    b += resolution_beats
            else:
                out.append(TempoPoint(beat=p.beat, bpm=p.bpm))
        return out

    def ramp_approximation_error(self, resolution_beats: float = .25, horizon_beats: float | None = None) -> float:
        """Max |seconds(true) - seconds(stepped)| in ms over the map."""
        if not any(p.ramp for p in self.points):
            return 0.0
        st = TempoMap(points=self.stepped(resolution_beats), time_sigs=self.time_sigs)
        end = horizon_beats or (max(p.beat for p in self.points) + 4)
        err, b = 0.0, 0.0
        while b <= end:
            err = max(err, abs(self.beats_to_seconds(b) - st.beats_to_seconds(b)))
            b += resolution_beats / 4
        return err * 1000


class NoteEv(BaseModel):
    pitch: int = Field(ge=0, le=127)
    start: float = Field(ge=0)  # beats, relative to clip start
    duration: float = Field(gt=0)
    velocity: int = Field(default=80, ge=1, le=127)
    channel: int = Field(default=0, ge=0, le=15)


class CCEv(BaseModel):
    time: float
    controller: int = Field(ge=0, le=127)
    value: int = Field(ge=0, le=127)
    channel: int = 0


class PitchBendEv(BaseModel):
    time: float
    value: int = Field(ge=-8192, le=8191)
    channel: int = 0


class ProgramEv(BaseModel):
    time: float
    program: int = Field(ge=0, le=127)
    channel: int = 0


class AftertouchEv(BaseModel):
    time: float
    value: int = Field(ge=0, le=127)
    pitch: Optional[int] = None  # poly aftertouch when set
    channel: int = 0


class Clip(BaseModel):
    id: str = Field(default_factory=lambda: new_id("clip"))
    name: str = ""
    start: float = 0.0  # beats from project start
    length: float = 4.0
    notes: list[NoteEv] = Field(default_factory=list)
    cc: list[CCEv] = Field(default_factory=list)
    pitch_bend: list[PitchBendEv] = Field(default_factory=list)
    programs: list[ProgramEv] = Field(default_factory=list)
    aftertouch: list[AftertouchEv] = Field(default_factory=list)
    source: Literal["generated", "recorded", "imported", "user", "audio"] = "generated"
    audio_file: Optional[str] = None
    generator: dict[str, Any] = Field(default_factory=dict)  # engine, params, seed
    block_id: Optional[str] = None
    locked: bool = False  # user edited: never regenerate silently
    reaper_item_guid: Optional[str] = None

    def content_hash(self) -> str:
        d = {"n": [n.model_dump() for n in self.notes], "cc": [c.model_dump() for c in self.cc],
             "pb": [p.model_dump() for p in self.pitch_bend], "s": self.start, "l": self.length, "a": self.audio_file}
        for key, events in (("pc", self.programs), ("at", self.aftertouch)):
            if events:  # only when present: hashes in older export manifests stay valid
                d[key] = [e.model_dump() for e in events]
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


class ParamValue(BaseModel):
    index: int
    name: str
    normalized: float
    display: Optional[str] = None
    stable_id: Optional[str] = None  # VST3 ParamID when known


class PluginRef(BaseModel):
    id: str = Field(default_factory=lambda: new_id("fx"))
    name: str
    vendor: Optional[str] = None
    format: Optional[str] = None  # VST3 / VST / CLAP / JS
    version: Optional[str] = None
    ident: Optional[str] = None  # file path or identifier reported by REAPER
    vst3_class_id: Optional[str] = None
    preset_name: Optional[str] = None
    params: list[ParamValue] = Field(default_factory=list)
    state_chunk_b64: Optional[str] = None  # REAPER FX state chunk (NOT a VST3 preset)
    vstpreset_file: Optional[str] = None  # a real .vstpreset when one was saved & verified
    reaper_fx_guid: Optional[str] = None
    timbre_profile_id: Optional[str] = None
    required_libraries: list[str] = Field(default_factory=list)
    bypassed: bool = False


class AutoPoint(BaseModel):
    beat: float
    value: float  # normalized 0..1 (volume uses REAPER fader scaling noted in lane.units)
    display: Optional[str] = None
    shape: Literal["linear", "square", "slow", "fast_start", "fast_end", "bezier"] = "linear"
    tension: float = 0.0


class AutomationLane(BaseModel):
    id: str = Field(default_factory=lambda: new_id("auto"))
    target: Literal["volume", "pan", "width", "send", "plugin_param", "mute"]
    plugin_id: Optional[str] = None
    param_index: Optional[int] = None
    param_name: Optional[str] = None
    param_stable_id: Optional[str] = None
    send_id: Optional[str] = None
    units: str = "normalized"
    points: list[AutoPoint] = Field(default_factory=list)
    purpose: str = ""
    midi_cc: Optional[int] = None  # only when a confirmed CC mapping exists

    def content_hash(self) -> str:
        return hashlib.sha256(json.dumps([p.model_dump() for p in self.points], sort_keys=True).encode()).hexdigest()[:16]


class Send(BaseModel):
    id: str = Field(default_factory=lambda: new_id("send"))
    dest_track_id: str
    level_db: float = -12.0
    pre_fader: bool = False


class Track(BaseModel):
    id: str = Field(default_factory=lambda: new_id("trk"))
    name: str
    role: str = "other"  # lead, counter, pad, drone, bass, drums, perc, arp, sequence, choir, fx, bus, harmony_guide
    kind: Literal["midi", "audio", "bus", "fx_return", "folder"] = "midi"
    color: Optional[str] = None  # #RRGGBB
    parent_id: Optional[str] = None
    instrument: Optional[PluginRef] = None
    fx: list[PluginRef] = Field(default_factory=list)
    clips: list[Clip] = Field(default_factory=list)
    automation: list[AutomationLane] = Field(default_factory=list)
    sends: list[Send] = Field(default_factory=list)
    volume_db: float = 0.0
    pan: float = 0.0
    mute: bool = False
    midi_channel: int = 0
    articulation_map_id: Optional[str] = None
    reaper_guid: Optional[str] = None
    order: int = 0


class ChordEv(BaseModel):
    start: float
    duration: float
    symbol: str
    root_pc: int
    quality: str
    bass_pc: Optional[int] = None
    roman: Optional[str] = None
    function: Optional[str] = None
    voicing: list[int] = Field(default_factory=list)


class ScaleEv(BaseModel):
    start: float
    end: float
    root_pc: int
    mode: str
    name: str
    confidence: Optional[float] = None


class ModulationEv(BaseModel):
    start: float
    end: float
    from_scale: str
    to_scale: str
    strategy: str
    chords: list[str] = Field(default_factory=list)


class Marker(BaseModel):
    id: str = Field(default_factory=lambda: new_id("mrk"))
    beat: float
    name: str
    end_beat: Optional[float] = None  # regions
    color: Optional[str] = None
    reaper_index: Optional[int] = None


class CompositionBlock(BaseModel):
    id: str = Field(default_factory=lambda: new_id("blk"))
    name: str
    function: str = "theme_a"
    level: Literal["composition", "section", "phrase", "motif"] = "section"
    parent_id: Optional[str] = None
    start: float = 0.0
    end: float = 16.0
    tempo: Optional[float] = None
    meter: tuple[int, int] = (4, 4)
    tonal_center: Optional[int] = None
    mode: Optional[str] = None
    melody_track_ids: list[str] = Field(default_factory=list)
    harmony: list[ChordEv] = Field(default_factory=list)
    bass_track_ids: list[str] = Field(default_factory=list)
    counterpoint_track_ids: list[str] = Field(default_factory=list)
    rhythm: dict[str, Any] = Field(default_factory=dict)
    instrumentation: list[str] = Field(default_factory=list)  # track ids active
    timbre_notes: dict[str, Any] = Field(default_factory=dict)
    articulations: dict[str, Any] = Field(default_factory=dict)
    intensity: float = .5
    tension: float = .5
    dissonance: float = .3
    spectral_density: float = .5
    dynamics: str = "mp"
    automation_ids: list[str] = Field(default_factory=list)
    links: list[dict[str, Any]] = Field(default_factory=list)  # {"to": id, "type": "transition"|"variation_of"|...}
    reaper_region_index: Optional[int] = None
    notes: str = ""


class ChangeRecord(BaseModel):
    at: str = Field(default_factory=now_iso)
    op: str
    target_ids: list[str] = Field(default_factory=list)
    summary: str = ""
    reason: str = ""
    verification: Optional[str] = None


class Project(BaseModel):
    schema_version: str = SCHEMA_VERSION
    id: str = Field(default_factory=lambda: new_id("prj"))
    title: str = "Untitled"
    created_at: str = Field(default_factory=now_iso)
    style: dict[str, float] = Field(default_factory=dict)
    style_params: dict[str, float] = Field(default_factory=dict)
    concept: str = ""
    tempo_map: TempoMap = Field(default_factory=TempoMap)
    tracks: list[Track] = Field(default_factory=list)
    blocks: list[CompositionBlock] = Field(default_factory=list)
    harmony: list[ChordEv] = Field(default_factory=list)
    scales: list[ScaleEv] = Field(default_factory=list)
    modulations: list[ModulationEv] = Field(default_factory=list)
    markers: list[Marker] = Field(default_factory=list)
    history: list[ChangeRecord] = Field(default_factory=list)
    reaper_project_path: Optional[str] = None
    version: int = 1

    # ---- helpers
    def track(self, key: str) -> Track:
        for t in self.tracks:
            if key in (t.id, t.name, t.reaper_guid):
                return t
        raise KeyError(f"no track '{key}'")

    def block(self, key: str) -> CompositionBlock:
        for b in self.blocks:
            if key in (b.id, b.name):
                return b
        raise KeyError(f"no block '{key}'")

    def length_beats(self) -> float:
        ends = [c.start + c.length for t in self.tracks for c in t.clips] + [b.end for b in self.blocks] + [0.0]
        return max(ends)

    def record(self, op: str, summary: str, ids: list[str] | None = None, reason: str = "", verification: str | None = None):
        self.history.append(ChangeRecord(op=op, summary=summary, target_ids=ids or [], reason=reason, verification=verification))
        self.version += 1

    def to_json(self) -> str:
        return self.model_dump_json(indent=1)

    @staticmethod
    def from_json(s: str) -> "Project":
        return Project.model_validate_json(s)
