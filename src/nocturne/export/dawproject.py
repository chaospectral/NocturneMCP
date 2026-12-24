"""DAWproject 1.0 writer (Bitwig open format, MIT schema) — NATIVE_INTERCHANGE candidate for Cubase 14.0.20+.

Written as instrument tracks with notes (Cubase does not import plain MIDI-only tracks from DAWproject
reliably), track colours, volume/pan, markers, tempo and time signature. Validated against the bundled
Project.xsd. Cubase-side compatibility must be confirmed by an import test before NATIVE_INTERCHANGE is
reported as verified.
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from .. import __version__
from ..ir.model import Project
from ..midi.channels import out_channel

XSD = Path(__file__).with_name("Project.xsd")


class _Ids:
    def __init__(self):
        self.n = 0

    def __call__(self) -> str:
        self.n += 1
        return f"id{self.n}"


def build_xml(prj: Project, app_version: str = __version__) -> ET.Element:
    nid = _Ids()
    root = ET.Element("Project", version="1.0")
    ET.SubElement(root, "Application", name="Nocturne", version=app_version)
    tr = ET.SubElement(root, "Transport")
    bpm = prj.tempo_map.points[0].bpm
    ET.SubElement(tr, "Tempo", unit="bpm", value=f"{bpm:g}", min="20", max="666", id=nid(), name="Tempo")
    ts = prj.tempo_map.time_sigs[0]
    ET.SubElement(tr, "TimeSignature", numerator=str(ts.num), denominator=str(ts.den), id=nid())
    st = ET.SubElement(root, "Structure")
    master_track_id, master_ch_id = nid(), nid()
    track_ids = {}
    for t in sorted(prj.tracks, key=lambda x: x.order):
        if t.kind != "midi":
            continue
        tid, cid = nid(), nid()
        track_ids[t.id] = tid
        attrs = {"contentType": "notes", "loaded": "true", "id": tid, "name": t.name}
        if t.color:
            attrs["color"] = t.color
        te = ET.SubElement(st, "Track", **attrs)
        ch = ET.SubElement(te, "Channel", audioChannels="2", destination=master_ch_id, role="regular", solo="false", id=cid)
        ET.SubElement(ch, "Mute", value="true" if t.mute else "false", id=nid(), name="Mute")
        ET.SubElement(ch, "Pan", max="1", min="0", unit="normalized", value=f"{(t.pan + 1) / 2:.4f}", id=nid(), name="Pan")
        ET.SubElement(ch, "Volume", max="2", min="0", unit="linear", value=f"{10 ** (t.volume_db / 20):.5f}", id=nid(), name="Volume")
    mt = ET.SubElement(st, "Track", contentType="audio notes", loaded="true", id=master_track_id, name="Master")
    mch = ET.SubElement(mt, "Channel", audioChannels="2", role="master", solo="false", id=master_ch_id)
    ET.SubElement(mch, "Mute", value="false", id=nid(), name="Mute")
    ET.SubElement(mch, "Pan", max="1", min="0", unit="normalized", value="0.5", id=nid(), name="Pan")
    ET.SubElement(mch, "Volume", max="2", min="0", unit="linear", value="1", id=nid(), name="Volume")
    arr = ET.SubElement(root, "Arrangement", id=nid())
    lanes = ET.SubElement(arr, "Lanes", timeUnit="beats", id=nid())
    for t in sorted(prj.tracks, key=lambda x: x.order):
        if t.id not in track_ids:
            continue
        tl = ET.SubElement(lanes, "Lanes", track=track_ids[t.id], id=nid())
        clips = ET.SubElement(tl, "Clips", id=nid())
        for c in t.clips:
            ce = ET.SubElement(clips, "Clip", time=f"{c.start:g}", duration=f"{c.length:g}", playStart="0", name=c.name[:60])
            notes = ET.SubElement(ce, "Notes", id=nid())
            fixed = out_channel(t)
            for n in c.notes:
                ET.SubElement(notes, "Note", time=f"{n.start:.6g}", duration=f"{n.duration:.6g}", channel=str(n.channel if fixed is None else fixed), key=str(n.pitch),
                              vel=f"{n.velocity / 127:.4f}", rel="0.5")
    if prj.markers:
        mk = ET.SubElement(arr, "Markers")
        for m in prj.markers:
            ET.SubElement(mk, "Marker", time=f"{m.beat:g}", name=m.name)
    if len(prj.tempo_map.points) > 1:
        ta = ET.SubElement(arr, "TempoAutomation", unit="bpm", id=nid())
        for p in prj.tempo_map.points:
            ET.SubElement(ta, "RealPoint", time=f"{p.beat:g}", value=f"{p.bpm:g}", interpolation="linear" if p.ramp else "hold")
    return root


def write(prj: Project, path: str | Path) -> dict:
    path = Path(path)
    root = build_xml(prj)
    ET.indent(root)
    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    meta = ET.Element("MetaData")
    ET.SubElement(meta, "Title").text = prj.title
    ET.SubElement(meta, "Comment").text = f"Exported by Nocturne from project {prj.id} (version {prj.version})"
    mxml = ET.tostring(meta, encoding="utf-8", xml_declaration=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.xml", xml)
        z.writestr("metadata.xml", mxml)
    return {"path": str(path), "validation": validate(xml)}


def validate(xml_bytes: bytes) -> dict:
    try:
        from lxml import etree
    except ImportError:
        return {"valid": None, "reason": "lxml not installed; XSD validation skipped"}
    schema = etree.XMLSchema(etree.parse(str(XSD)))
    doc = etree.fromstring(xml_bytes)
    ok = schema.validate(doc)
    return {"valid": bool(ok), "errors": [str(e) for e in schema.error_log][:10]}


def read_notes(path: str | Path) -> dict[str, list[dict]]:
    """Parse notes back per track name (for round-trip verification)."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("project.xml"))
    names = {t.get("id"): t.get("name") for t in root.iter("Track")}
    out: dict[str, list[dict]] = {}
    for lane in root.iter("Lanes"):
        tid = lane.get("track")
        if not tid:
            continue
        for clip in lane.iter("Clip"):
            t0 = float(clip.get("time"))
            for n in clip.iter("Note"):
                out.setdefault(names[tid], []).append({"pitch": int(n.get("key")), "start": round(t0 + float(n.get("time")), 6),
                                                       "duration": float(n.get("duration")), "velocity": round(float(n.get("vel")) * 127),
                                                       "channel": int(n.get("channel"))})
    return out
