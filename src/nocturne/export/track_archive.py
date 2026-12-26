"""Track archives of Cubase (File > Export > Selected Tracks, .xml): what stands in them, and new curves, patterns and notes in a copy.

The bridge can neither write automation nor make patterns; an archive that Cubase wrote itself carries both, and File > Import > Track Archive brings a changed copy back.
Seen in archives of Cubase Pro 16.0.5 and used on a real song on 2026-12-26 (no published format: whatever is unknown here is refused, not guessed):
* 480 ticks to the beat. An object is written out where it appears first, later places hold only its ID;
* an automation lane is known by its parameter tag and the name of its device; points are MParamEvent {Start, Value 0..1} with straight lines between them;
* a melodic pattern has lanes from the highest to the lowest tone of its scale. Key range 48..60, resolution, length 1.0 are left out where they have their default value. A step without State is switched off;
* a muted event has 2 in its Flags; the bus of an Instrument Stack stands inside the folder track of the same name;
* a scale is a mask whose upper bits follow no rule found here: only masks that Cubase itself wrote are used;
* Cubase crashes on import if an empty <member> or <list> closes itself (<member ... />): they need an open and a close tag."""
from __future__ import annotations

import bisect
import copy
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence

from ..compose import cubase_rules
from ..theory.core import Note, mode_intervals, pc as to_pc

TICKS = 480
VOLUME = ("1025", "")
KEYS = (48, 60)  # key range of a pattern when the archive names none
RESOLUTION = {"0": 2.0, "1": 1.0, "2": .5, "3": .25, "4": .125, "7": 2 / 3, "8": 1 / 3, "9": 1 / 6}  # code -> beats of a step
MASKS = {0x5AB: -77941333, 0x5AD: -2435667, 0x56B: -608917}  # Phrygian, Natural Minor, Locrian as Cubase writes them
# dB of a fader or send -> value of its curve, read from Cubase in 28 steps
FADER = [(-90.0, 0.0), *((d, i / 28) for i, d in enumerate((-54.2, -42.1, -35.1, -30.1, -26.2, -23.0, -20.3, -18.0, -16.0, -14.2, -12.5, -11.0, -9.59, -8.31, -7.11, -5.98, -4.67, -3.53, -2.53, -1.63, -.81, 0.0, 1.24, 2.43, 3.48, 4.41, 5.25, 6.02), 1))]


def fader(db: float) -> float:
    if db <= FADER[0][0]:
        return 0.0
    if db > FADER[-1][0]:
        raise ValueError(f"{db} dB: a fader ends at +6.02 dB")
    i = max(1, bisect.bisect_left([d for d, _ in FADER], db))
    (a, u), (b, w) = FADER[i - 1], FADER[i]
    return u + (w - u) * (db - a) / (b - a)


def _g(o, name: str):
    return o.find(f"./*[@name='{name}']")


def _kids(o) -> list:
    return list(o) if o is not None else []


def _val(o, name: str, default: str | None = None) -> str | None:
    x = _g(o, name) if o is not None else None
    return x.get("value") if x is not None and x.get("value") is not None else default


def _full(o) -> bool:
    return o.get("class") is not None or len(o) > 0


class Archive:
    def __init__(self, path: Path | str, meter: int = 4):
        try:
            self.tree = ET.parse(str(path))
        except ET.ParseError as e:
            raise ValueError(f"{Path(path).name} is no readable XML: {e}") from e
        self.root, self.bar = self.tree.getroot(), meter * TICKS
        top = self.root.find("./list[@name='track']")
        if self.root.tag != "tracklist2" or top is None:
            raise ValueError("this is no track archive. In Cubase: select the tracks, File > Export > Selected Tracks")
        self.rng, self.used = random.Random(9), {o.get("ID") for o in self.root.iter() if o.get("ID")}
        self._index()
        self.tracks: dict[str, ET.Element] = {}
        self.twice: set[str] = set()
        for o in top.iter("obj"):  # tracks inside folders and stacks too
            if (o.get("class") or "").endswith(("TrackEvent", "FolderTrack")) and o.get("class") != "MAutomationTrackEvent" and (n := self._name(o)) is not None:
                if o.get("name") == "GroupTrackEvent":
                    continue  # the bus of an Instrument Stack: it belongs to the folder of the same name
                if n in self.tracks:
                    self.twice.add(n)
                else:
                    self.tracks[n] = o

    # ---------------------------------------------------------------- helpers
    def _index(self) -> None:
        self.ids = {o.get("ID"): o for o in self.root.iter() if o.get("ID") and _full(o)}

    def _new(self) -> str:
        while True:
            x = str(self.rng.randrange(3 * 10 ** 10, 4 * 10 ** 10))
            if x not in self.used:
                self.used.add(x)
                return x

    def _node(self, o):
        n = _g(o, "Node")
        return self.ids.get(n.get("ID"), n) if n is not None else None

    def _name(self, o) -> str | None:
        n = self._node(o)
        q = n.find("./string[@name='Name']") if n is not None else None
        return q.get("value") if q is not None else None

    def track(self, name: str):
        if name not in self.tracks:
            raise ValueError(f"no track '{name}' in the archive; there are {sorted(self.tracks)}")
        if name in self.twice:
            raise ValueError(f"two tracks of the archive are called '{name}': rename one in Cubase and export again")
        return self.tracks[name]

    def bar_of(self, ticks: float) -> float:
        return round(ticks / self.bar + 1, 4)

    # ---------------------------------------------------------------- reading
    def lanes(self, name: str) -> dict[tuple[str, str], ET.Element]:
        a = next((e for e in self.track(name).iter("obj") if e.get("class") == "MAutomationNode"), None)
        out = {}
        for lane in _kids(a.find("./list[@name='Tracks']") if a is not None else None):
            d = _g(lane, "Track Device")
            d = self.ids.get(d.get("ID")) if d is not None else None
            out.setdefault((_val(lane, "Tag", ""), _val(d, "Device Name", "") if d is not None else ""), lane)
        return out

    @staticmethod
    def label(key: tuple[str, str]) -> str | None:
        tag, dev = key
        if key == VOLUME:
            return "volume"
        if dev == "Panner":
            return "pan" if tag == "4201" else None
        if tag == "4097" and dev.startswith("Sends\\Slot"):
            return f"send {dev[len('Sends' + chr(92) + 'Slot'):].strip() or 1}"
        return None

    def curve(self, name: str, key: tuple[str, str]) -> list[tuple[float, float]]:
        lane = self.lanes(name).get(key)
        n = self._node(lane) if lane is not None else None
        return [(self.bar_of(float(_val(e, "Start", "0"))), round(float(_val(e, "Value", "0")), 6)) for e in _kids(n.find("./list[@name='Events']") if n is not None else None)]

    def curves(self, name: str) -> list[dict]:
        out = []
        for key in self.lanes(name):
            p = self.curve(name, key)
            if p:
                out.append({"lane": self.label(key) or f"parameter {key[0]}", "tag": key[0], "device": key[1], "moves": len({v for _, v in p}) > 1, "points": p})
        return out

    def _scale(self, info) -> tuple[int, int, list[int]]:
        root, low, high = int(_val(info, "rootKey", "0")), int(_val(info, "lowerKeyRange", str(KEYS[0]))), int(_val(info, "upperKeyRange", str(KEYS[1])))
        m = int(_val(info, "mask", "-1"))
        return root, m, [k for k in range(high, low - 1, -1) if m >> ((k - root) % 12) & 1]

    def patterns(self, name: str) -> list[dict]:
        out = []
        for q in _kids(_g(_g(self.track(name), "PatternEditorModel"), "Patterns") if _g(self.track(name), "PatternEditorModel") is not None else None):
            info, lanes = _g(q, "ScaleInfo"), _kids(_g(q, "MelLanes"))
            if info is None or not lanes:
                out.append(None)  # a drum pattern, or the empty first one
                continue
            root, mask, keys = self._scale(info)
            code = _val(q, "StepResolution", "0")
            steps = []
            for lane in lanes:
                i = int(lane.get("name"))
                got, tied = {int(w.get("name")): w for w in _kids(_g(lane, "Steps"))}, 0
                for k in sorted(got):
                    if k < tied or _val(got[k], "State", "0") != "1":
                        continue
                    n = int(_val(got[k], "Tie", "1"))
                    tied = k + n
                    steps.append((k, keys[i] if i < len(keys) else None, n, round(float(_val(got[k], "Velocity", "0")) * 126 + 1), float(_val(got.get(k + n - 1, got[k]), "Length", "1"))))
            known = len(lanes) == len(keys) and code in RESOLUTION
            out.append({"name": _val(q, "Name", ""), "count": int(_val(q, "NrOfSteps", "16")), "step_beats": RESOLUTION.get(code), "root": root, "mask": mask, "steps": sorted(steps) if known else [], "known": known})
        return out

    def notes(self, name: str) -> tuple[list[Note], list[str]]:
        """What the parts and pattern events of a track play, without the muted ones, and what could not be read."""
        out, odd, pats = [], [], self.patterns(name)
        n = self._node(self.track(name))
        for e in _kids(n.find("./list[@name='Events']") if n is not None else None):
            a, length = float(_val(e, "Start", "0")), float(_val(e, "Length", "0"))
            if int(_val(e, "Flags", "0")) & 2:  # muted
                continue
            if e.get("class") == "MPatternEvent":
                nr = int(_val(e, "patternNr", "0"))
                p = pats[nr] if nr < len(pats) else None
                if not p or not p["known"]:
                    odd.append(f"pattern event at bar {self.bar_of(a):g} cannot be read")
                    continue
                loop, t = p["count"] * p["step_beats"], 0.0
                while t < length / TICKS - 1e-6:
                    for k, pitch, size, vel, gate in p["steps"]:
                        s = t + k * p["step_beats"]
                        if s < length / TICKS - 1e-6:
                            out.append(Note(pitch, a / TICKS + s, (size - 1 + gate) * p["step_beats"], vel))
                    t += loop
            elif e.get("class") == "MMidiPartEvent":
                part, off = self._node(e), float(_val(e, "Offset", "0"))
                for m in _kids(part.find("./list[@name='Events']") if part is not None else None):
                    if m.get("class") == "MMidiNote" and 0 <= (s := float(_val(m, "Start", "0")) - off) < length and float(_val(m, "Length", "0")) > 0:
                        out.append(Note(int(_val(m, "Data1", "0")), (a + s) / TICKS, float(_val(m, "Length", "0")) / TICKS, max(1, int(_val(m, "Data2", "1")))))
        return sorted(out, key=lambda x: (x.start, x.pitch)), odd

    def plugins(self) -> dict[str, list[str]]:
        """Plug-ins below the track object that stands nearest; those of a stack belong to its tracks."""
        up, out = {c: p for p in self.root.iter() for c in p}, {}
        names = {id(o): n for n, o in self.tracks.items()}
        for p in self.root.iter("string"):
            if p.get("name") == "Plugin Name":
                e = up[p]
                nm = _val(e, "Original Plugin Name") or p.get("value")
                while e in up and id(e) not in names:
                    e = up[e]
                if id(e) in names and nm not in ("Input Filter", "Standard Panner", "Stereo Combined Panner", "EQ", "MixerRouting", "VST Multitrack"):
                    out.setdefault(names[id(e)], []).append(nm)
        return out

    def faults(self) -> dict:
        full, twice = set(), 0
        for o in self.root.iter():
            if o.get("ID") and _full(o):
                twice += o.get("ID") in full
                full.add(o.get("ID"))
        return {"lost_references": sorted({o.get("ID") for o in self.root.iter("obj") if o.get("ID") and o.get("ID") != "0" and not _full(o) and o.get("ID") not in full}), "ids_used_twice": twice}

    # ---------------------------------------------------------------- writing
    def rename(self, name: str, new: str) -> None:
        o = self.track(name)
        if new in self.tracks:
            raise ValueError(f"the archive already has a track '{new}'")
        for q in (o, _g(o, "GroupTrackEvent")):
            if q is not None and self._name(q) is not None:
                self._node(q).find("./string[@name='Name']").set("value", new)
        self.tracks[new] = self.tracks.pop(name)

    def set_curve(self, name: str, key: tuple[str, str], points: Sequence[tuple[float, float]], whole: bool = True) -> None:
        """points = (bar, value 0..1). whole=False keeps the points outside the first and last bar given."""
        pts = sorted((float(b), float(v)) for b, v in points)
        if not pts or pts[0][0] < 1 or any(not 0 <= v <= 1 for _, v in pts) or len({b for b, _ in pts}) < len(pts):
            raise ValueError(f"'{name}': points need bars from 1 on, each once, and values 0..1")
        r = self.lanes(name)
        lane = r.get(key)
        if lane is None:
            src = next((x for k, x in r.items() if k[1] == key[1] and _g(x, "Node") is not None and _full(_g(x, "Node"))), None)
            if src is None:
                raise ValueError(f"'{name}' has no lane of '{key[1] or 'volume'}' to take as a model: open this parameter once as an automation lane in Cubase and export the archive again. There are {sorted(r)}")
            lane = copy.deepcopy(src)
            lane.set("ID", self._new())
            n = _g(lane, "Node")
            n.set("ID", self._new())
            for q in n.findall("./list[@name='Events']"):
                n.remove(q)
            d = _g(lane, "Track Device")
            i = list(lane).index(d)
            lane.remove(d)
            lane.insert(i, ET.Element("obj", {"name": "Track Device", "ID": d.get("ID")}))
            _g(lane, "Tag").set("value", key[0])
            next(e for e in self.track(name).iter("obj") if e.get("class") == "MAutomationNode").find("./list[@name='Tracks']").append(lane)
            self._index()
        if not whole:
            pts = sorted([p for p in self.curve(name, key) if p[0] < pts[0][0] - 1e-3 or p[0] > pts[-1][0] + 1e-3] + pts)
        n = self._node(lane)
        ev = n.find("./list[@name='Events']")
        if ev is None:
            ev = ET.SubElement(n, "list", {"name": "Events", "type": "obj"})
        for e in list(ev):
            ev.remove(e)
        for b, v in pts:
            e = ET.SubElement(ev, "obj", {"class": "MParamEvent", "ID": self._new()})
            ET.SubElement(e, "float", {"name": "Start", "value": repr((b - 1) * self.bar)})
            ET.SubElement(e, "float", {"name": "Value", "value": repr(v)})
        self._index()

    def _mask(self, scale: str) -> int:
        mode = next((m for m, lab in cubase_rules.CUBASE_SCALE.items() if lab == scale), None)
        if mode is None:
            raise ValueError("a pattern without a scale cannot be written into an archive: give the plan its scales")
        want = sum(1 << i % 12 for i in mode_intervals(mode))
        seen = {int(m.get("value")) for m in self.root.iter("int") if m.get("name") == "mask"}
        got = MASKS.get(want) or next((m for m in seen if m & 0xFFF == want), None)
        if got is None:
            raise ValueError(f"how Cubase writes the scale '{scale}' is not known: make one empty pattern with it on any track and export the archive again")
        return got

    def set_patterns(self, name: str, plan: Sequence[dict]) -> None:
        """plan = the patterns of cubase_patterns.plan; they replace everything on the track."""
        o = self.track(name)
        model, ev = _g(o, "PatternEditorModel"), self._node(o).find("./list[@name='Events']")
        tpl = next((e for e in self.root.iter("obj") if e.get("class") == "MPatternEvent" and _g(e, "patternNr") is not None), None)
        if model is None or ev is None or tpl is None or _g(model, "Patterns") is None:
            raise ValueError(f"'{name}' holds no pattern event yet: set its Event Type to Pattern Event, draw one with one step, export the archive again")
        if not plan:
            raise ValueError("the plan has no patterns")
        code = {round(v, 6): k for k, v in RESOLUTION.items()}
        tpl, box, nr = copy.deepcopy(tpl), _g(model, "Patterns"), {}
        if (f := _g(tpl, "Flags")) is not None:
            tpl.remove(f)
        for x in (box, ev):
            for e in list(x):
                x.remove(e)
        if _g(model, "ActivePattern") is not None:
            _g(model, "ActivePattern").set("value", "0")

        def put(parent, key, v, kind="int"):
            return ET.SubElement(parent, kind, {"name": key, "value": str(v)})
        for p in plan:
            if p["outside_scale"]:
                raise ValueError(f"'{p['name']}': {p['outside_scale']} lie outside {p['root']} {p['scale']}; Cubase has no lane for them")
            if round(p["step_beats"], 6) not in code:
                raise ValueError(f"'{p['name']}': the code of the resolution {p['resolution']} is not known")
            i = nr.get(p.get("same_as"))
            if i is None:
                i = nr[p["name"]] = len(box)
                root, used = to_pc(p["root"]) if p["root"] else 0, [s["pitch"] for s in p["steps"] if s]
                low, high = min(used), max(max(used), min(used) + 12)
                q = ET.SubElement(box, "member", {"name": str(i)})
                put(q, "Name", p["name"], "string").set("wide", "true")
                put(q, "Swing", 0, "float")
                put(q, "NrOfSteps", p["count"])
                put(q, "StepResolution", code[round(p["step_beats"], 6)])
                info = ET.SubElement(q, "member", {"name": "ScaleInfo"})
                for k, v in (("rootKey", root), ("lowerKeyRange", low), ("upperKeyRange", high), ("mask", self._mask(p["scale"]))):
                    put(info, k, v)
                box2 = ET.SubElement(q, "member", {"name": "MelLanes"})
                for j, key in enumerate(self._scale(info)[2]):
                    lane = ET.SubElement(box2, "member", {"name": str(j)})
                    put(lane, "NrOfSteps", p["count"])
                    st = ET.SubElement(lane, "member", {"name": "Steps"})
                    for k, s in enumerate(p["steps"]):
                        for u in range(s["steps"] if s and s["pitch"] == key else 0):
                            w = ET.SubElement(st, "member", {"name": str(k + u)})
                            put(w, "State", 1)
                            put(w, "Velocity", repr((s["velocity"] - 1) / 126), "float")
                            put(w, "Length", repr(s["gate"] / 100), "float")
                            if u == 0 and s["steps"] > 1:
                                put(w, "Tie", s["steps"])
            e = copy.deepcopy(tpl)
            e.set("ID", self._new())
            _g(e, "Start").set("value", repr(float(p["start"] * TICKS)))
            _g(e, "Length").set("value", repr(float((p["end"] - p["start"]) * TICKS)))
            _g(e, "patternNr").set("value", str(i))
            ev.append(e)
        _g(o, "Length").set("value", repr(float(max(p["end"] for p in plan) * TICKS)))
        self._index()

    def set_notes(self, name: str, notes: Sequence[Note]) -> None:
        """One new MIDI part of whole bars around the notes; it replaces everything on the track."""
        if not notes:
            raise ValueError(f"no notes for '{name}'")
        o = self.track(name)
        ev = self._node(o).find("./list[@name='Events']")
        tpl = next((x for x in self.root.iter("obj") if x.get("class") == "MMidiPartEvent" and _g(x, "Node") is not None and _full(_g(x, "Node")) and x.find(".//obj[@class='MMidiNote']") is not None), None)
        if ev is None or tpl is None:
            raise ValueError(f"no MIDI part with a note to take as a model{'' if tpl is None else f', or no events on {name!r}'}: draw one note in Cubase and export the archive again")
        tpl = copy.deepcopy(tpl)
        note = copy.deepcopy(tpl.find(".//obj[@class='MMidiNote']"))
        a = int(min(n.start for n in notes) * TICKS // self.bar) * self.bar
        z = -int(-max(n.end for n in notes) * TICKS // self.bar) * self.bar
        for q in (tpl.find("./*[@name='Offset']"), tpl.find("./*[@name='Flags']")):
            if q is not None:
                tpl.remove(q)
        _g(tpl, "Start").set("value", repr(float(a)))
        _g(tpl, "Length").set("value", repr(float(z - a)))
        part = _g(tpl, "Node")
        if _g(part, "Name") is not None:
            _g(part, "Name").set("value", name)
        box = part.find("./list[@name='Events']")
        for x in (box, ev):
            for e in list(x):
                x.remove(e)
        for q in tpl.iter("obj"):
            if q.get("class") and q.get("ID"):
                q.set("ID", self._new())
        for n in sorted(notes, key=lambda n: (n.start, n.pitch)):
            e = copy.deepcopy(note)
            for q in e.iter("obj"):
                if q.get("class") and q.get("ID"):
                    q.set("ID", self._new())
            for k, v in (("Start", repr(round(n.start * TICKS - a, 3))), ("Length", repr(round(n.duration * TICKS, 3))), ("Data1", n.pitch), ("Data2", n.velocity), ("HrData", repr(n.velocity / 128))):
                if _g(e, k) is not None:
                    _g(e, k).set("value", str(v))
                elif k != "HrData":
                    ET.SubElement(e, "int" if k.startswith("Data") else "float", {"name": k, "value": str(v)})
            box.append(e)
        ev.append(tpl)
        _g(o, "Length").set("value", repr(float(z)))
        self._index()

    def write(self, path: Path) -> None:
        for q in self.root.iter():
            if q.tag in ("member", "list") and not len(q) and not q.text:
                q.text = "\n"  # never <member ... />: it crashes Cubase
        self.tree.write(str(path), encoding="utf-8", xml_declaration=True)
