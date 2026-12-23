"""An in-memory Scaler 3 behind the worker protocol: same names, menus, dialogs and MIDI export as the real 3.4.0 (measured 2026-12-23).
With a DAW as its process it behaves like the plug-in in Cubase 16 (measured too): its window exists only while the DAW is active, Play can be
bound to the DAW, and a take begins a little late, so that a note sent exactly on the start is lost.

It is stricter than friendly: clicks work only in front, menus only offer what the real ones offer, dialogs write real files."""
from __future__ import annotations

import json
from pathlib import Path

import mido

from rmim.scaler.adapter import H, PAGES, NotAvailable, ScalerError, SyncLost
from rmim.scaler.midi_io import read_midi, write_midi
from rmim.theory.core import Note


class FakePlayer:
    def __init__(self, scaler, ports=("MusicAI Keys",)):
        self.s, self.available = scaler, list(ports)
        self.spoil = 0  # that many takes lose a note

    def ports(self):
        return {"inputs": [], "outputs": [f"{p} {i}" for i, p in enumerate(self.available)]}

    def prepare(self, port, bpm, lead, notes):
        if port not in self.available:
            raise NotAvailable(f"MIDI port '{port}' not found")
        s, me, ns = self.s, self, list(notes)
        if s.daw and (lead - 4) * 60000 / bpm < 4:
            ns = [n for n in ns if n.start > 0]

        class Take:
            def go(self):
                pass

            def wait(self):
                if s.playing and s.midi_in:
                    got = ns[1:] if me.spoil > 0 else ns
                    me.spoil -= 1
                    for t in s.tracks[1:]:
                        if t["armed"]:
                            t["notes"] += [Note(n.pitch, round(n.start * 4) / 4, max(n.duration - .02, n.duration * .8), n.velocity) for n in got]
                return {"done": True}

            def cancel(self):
                pass
        return Take()


class FakeScaler:
    def __init__(self, process="Scaler 3", scale=1.0, instances=1):
        self.process, self.k, self.n = process, scale, instances
        self.tracks = [{"name": "Main Track", "notes": [], "armed": None}]
        self.page, self.tempo, self.fronted, self.playing = "arrange", 100.0, False, False
        self.detected: list[tuple[int, ...]] = []
        self.sketch: dict[int, list[str]] = {i: [] for i in range(1, 8)}
        self.lane, self.menu_items, self.path, self.dialog_, self.alert, self.export = 1, [], [], None, None, None
        self.midi_in, self.daw_sync, self.dead, self.hidden_ui = True, False, False, False
        self.daw, self.swallow_play, self.tempo_locked = process.startswith("Cubase"), 0, False
        self.mixer, self.steal_focus_after, self.calls = True, None, []
        self.combos = {"Export Range": "Loop", "MIDI File Format": "Single Track"}
        self.states: dict[str, dict] = {}
        self.menu_target = None

    # ------------------------------------------------------------------ protocol
    def call(self, op, **a):
        self.calls.append((op, a))
        if op == "list":
            if self.hidden_ui:
                return {"instances": [], "hosts": [{"process": self.process, "pid": 1}], "blocked": [{"pid": 1, "hwnd": 10, "title": "Scaler 3", "process": self.process}]}
            if self.daw and not self.fronted:
                return {"instances": [], "hosts": [{"process": self.process, "pid": 1}], "blocked": [], "hidden": [{"pid": 1, "hwnd": 10, "title": "01 - Scaler 3", "process": self.process, "iconic": False, "hidden": True}]}
            return {"instances": [{"pid": 1 + i, "hwnd": 10 + i, "title": "Scaler", "process": self.process, "iconic": False} for i in range(self.n)], "hosts": [{"process": self.process, "pid": 1}] if self.n else [], "blocked": []}
        if self.dead:
            raise SyncLost("LOST: the Scaler window is gone")
        return getattr(self, "_" + op)(**a)

    def close(self):
        pass

    def _target(self, hwnd, pid, force=False):
        if self.daw and not self.fronted and not force:
            raise NotAvailable("NOTFOUND: no Scaler interface in this window")
        self.targeted = True
        return {}

    def _alive(self):
        return {"alive": True}

    def _front(self):
        if not getattr(self, "targeted", False):
            return {"front": False}
        self.fronted = True
        return {"front": True}

    def _restore(self):
        self.fronted = False
        return {"restored": True}

    def _dialogs(self):
        return {"dialogs": [{"hwnd": 99, "title": self.dialog_[0]}] if self.dialog_ else []}

    def _fields(self):
        return {"fields": [self.alert["text"]] if self.alert else []}

    def _menu(self):
        return {"items": list(self.menu_items)}

    def _menu_checked(self):
        return {"checked": {n: (True if n == "DAW Sync" and self.daw_sync else None) for n in self.menu_items}}

    def _menu_close(self):
        self.menu_items, self.menu_target = [], None
        return {}

    def _playing(self, help):
        if self.daw and not self.fronted:
            raise NotAvailable("NOTFOUND: play")
        return {"playing": self.playing}

    def _find(self, **a):
        return {"elements": []}

    # ------------------------------------------------------------------ interface
    def _r(self, x, y, w=49, h=49):
        return [round(v * self.k) for v in (x, y, w, h)]

    def _tree(self):
        o = []

        def add(type_, name="", help="", rect=None, **kw):
            o.append({"type": type_, "name": name, "help": help, "rect": self._r(*rect), **kw})
        if self.daw and not self.fronted:
            return {"elements": o}
        if self.alert:
            add("Button", "OK", rect=(2100, 1230, 180, 38))
            add("Button", "Cancel", rect=(1900, 1230, 180, 38))
            return {"elements": o}
        add("Button", "Options", rect=(802, 250, 105, 32))
        add("CheckBox", "", H["favourite"], (1335, 362), on=False)
        add("Slider", "", H["tempo"], (2306, 360, 121, 54), value=f"{self.tempo:.2f}")
        add("Button", "", H["rewind"], (1780, 364))
        add("CheckBox", "", H["play"], (1836, 364))
        add("CheckBox", "", H["detect"], (1892, 364))
        add("Button", "", H["panic"], (2462, 364))
        add("Button", "", H["export"], (2550, 364))
        if self.page == "browse":
            add("Text", "Detect MIDI", rect=(1139, 486, 273, 21))
            add("Text", "Detect", rect=(891, 481, 200, 33))
            add("Button", "", H["detect_file"], (1335, 474))
            add("CheckBox", "", "Play current Chord Set", (1468, 464, 66, 66))
            add("Button", "", H["detect_clear"], (2865, 457, 77, 77))
            for i, v in enumerate(self.detected[:9]):
                add("Text", self.name(v), rect=(1580 + i * 140, 455, 116, 24))
        elif self.page == "create":
            add("CheckBox", "", H["sketch_play"], (1433, 1488, 66, 66))
            add("Button", "", H["sketch_suggest"], (2692, 1482, 91, 77))
            for i, n in enumerate(self.sketch[self.lane]):
                add("Text", n, rect=(1528 + i * 140, 1486, 116, 24))
        else:
            add("Button", "", H["motions"], (1040, 434, 77, 77))
            add("Text", "D Phrygian scale", rect=(1174, 455, 273, 38))
            add("CheckBox", "", H["preview"], (1146, 920, 56, 56))
            for i, t in enumerate(self.tracks[:13]):  # the real one exposes no more rows
                y = 595 if i == 0 else 707 + (i - 1) * 96
                add("Button", "", H["menu"], (1031, y, 52, 52))
                if i:
                    add("CheckBox", "", H["arm"], (926, y + 42, 52, 52), on=t["armed"])
                if self.mixer and i < 7:
                    add("Text", t["name"], rect=(1293 + i * 261, 990, 261, 42))
                    add("Slider", "", "Adjust track volume", (1435 + i * 261, 1036, 49, 196))
            for i, s in enumerate(sorted({n.start for n in self.tracks[0]["notes"]})[:14]):
                v = tuple(sorted(n.pitch for n in self.tracks[0]["notes"] if n.start == s))
                add("Text", self.name(v), rect=(1141 + i * 140, 614, 116, 24))
        if self.export is not None:
            add("Text", "Export", rect=(1225, 623, 1400, 116))
            add("Button", ["Export Audio", "Export MIDI", "Export Main Track Chord Set", "Export Current User Preset"][self.export], rect=(1876, 1404, 448, 56))
            if self.export == 1:
                for i, (k, v) in enumerate(self.combos.items()):
                    add("Text", k, rect=(1656, 1006 + 79 * i, 210, 52))
                    add("ComboBox", v, rect=(2282, 1006 + 79 * i, 262, 52))
        if self.page == "motions":
            pass
        if self.menu_target == "motions":
            add("Text", "Motions", rect=(1000, 480, 270, 80))
        return {"elements": o}

    @staticmethod
    def name(v):
        return "chord " + "-".join(map(str, v))

    def _need_front(self):
        if self.steal_focus_after is not None:
            self.steal_focus_after -= 1
            if self.steal_focus_after < 0:
                self.fronted = False
        if not self.fronted:
            raise SyncLost("NOTFRONT: another window became active")

    def _click(self, x, y, right=False):
        self._need_front()
        x, y = x / self.k, y / self.k
        near = lambda cx, cy, d=30: abs(x - cx) < d and abs(y - cy) < d
        if self.export is not None:
            for i in range(4):
                if near(1400, 776 + i * 77):
                    self.export = i
            if near(2540, 680):
                self.export = None
            return {}
        for p, i in PAGES.items():
            if near(1335 - 103 - (2 - i) * 77, 386):
                self.page = p
                return {}
        if self.menu_target == "motions" and near(1175, 480 + 80 + 37 + 6 * 77):
            self.tracks.append({"name": "User Track", "notes": [], "armed": False})
            self.menu_target = None
        elif near(1861, 389) and right:
            if self.daw:
                self._open("play", ["DAW Sync"])
        elif near(1861, 389):
            if self.swallow_play > 0 and self.playing:
                self.swallow_play -= 1
            else:
                self.playing = not self.playing
        elif near(1214, 1254):
            self.mixer = True
        elif right and self.page == "browse" and self.detected and 1534 < x < 2865 and 455 < y < 560 and x < 1560 + 140 * len(self.detected[:9]):
            self._open("detected", ["Select All", "Add to Main Track ...", "Add to Sketch ..."])
        elif right and self.page == "arrange" and self.tracks[0]["notes"] and 1100 < x and 595 < y < 720:
            self.mixer = False
            self._open("clip", ["Select All", "Double Length", "Half Length"])
        elif self.page == "create" and near(1001, 1521, 60):
            self._open("lane", [f"Sketch {i}" for i in range(1, 8)])
        return {}

    def _open(self, target, items):
        self.menu_target, self.menu_items = target, items

    def _invoke(self, help=None, name=None, type=None, nth=0):
        if self.alert:
            if name == "OK":
                self.tracks[self.alert["index"]]["name"] = self.alert["text"]
            self.alert = None
        elif help == H["export"]:
            self.export = 0
        elif help == H["motions"]:
            self.menu_target = "motions"
        elif help == H["menu"]:
            self._open(("track", nth), ["Clear Track", "Select All"] if nth == 0 else ["Rename Track", "Delete Track", "Select All"])
        elif help == H["arm"]:
            self.tracks[nth + 1]["armed"] = not self.tracks[nth + 1]["armed"]
        elif help == H["detect_file"]:
            self.dialog_ = ("Select a file", self._detect)
        elif name == "Options":
            self._open("options", ["Audio/MIDI Settings...", "Save current state...", "Load a saved state..."])
        elif name == "Export MIDI":
            self.dialog_ = ("Save MIDI location:", self._save_midi)
        elif name == "Export Main Track Chord Set":
            self.dialog_ = ("Please select the location to save the chord set", lambda p: Path(p).write_text("<CHORDSET/>"))
        elif type == "ComboBox":
            k = next(k for k, v in self.combos.items() if v == name)
            self._open(("combo", k), ["Loop", "Arrangement"] if k == "Export Range" else ["Single Track", "Multi Track"])
        return {}

    def _pick(self, name, expand=False):
        if name not in self.menu_items:
            raise NotAvailable(f"NOTFOUND: menu item '{name}'")
        t = self.menu_target
        if expand:
            self.menu_items = ["Append", "Insert at Playhead Position", "Replace at Playhead Position"] if "Main" in name else [f"Add To Sketch: Sketch {i}" for i in range(1, 8)]
            return {}
        self.menu_items, self.menu_target = [], None
        main = self.tracks[0]
        if t == "detected" and name == "Append":
            t0 = max((n.start for n in main["notes"]), default=-4) + 4
            main["notes"] += [Note(p, t0 + i * 4.0, 3.999, 110) for i, v in enumerate(self.detected) for p in v]
        elif t == "detected" and name.startswith("Add To Sketch"):
            n = int(name.split()[-1])
            self.sketch[n] = (self.sketch[n] + [self.name(v) for v in self.detected])[:8]
        elif t == "clip" and name.endswith("Length"):
            f = 2 if name.startswith("Double") else .5
            main["notes"] = [Note(n.pitch, n.start * f, n.duration * f, n.velocity) for n in main["notes"]]
        elif t == "play":
            self.daw_sync = not self.daw_sync
        elif t == "lane":
            self.lane = int(name.split()[-1])
        elif isinstance(t, tuple) and t[0] == "combo":
            self.combos[t[1]] = name
        elif isinstance(t, tuple) and t[0] == "track":
            if name == "Clear Track":
                main["notes"] = []
            elif name == "Delete Track":
                del self.tracks[t[1]]
            elif name == "Rename Track":
                self.alert = {"index": t[1], "text": self.tracks[t[1]]["name"]}
        elif t == "options" and name.startswith("Save"):
            self.dialog_ = ("Save current state", self._save_state)
        elif t == "options" and name.startswith("Load"):
            self.dialog_ = ("Load a saved state", self._load_state)
        return {}

    def _settext(self, current, text):
        if not self.alert or self.alert["text"] != current:
            raise NotAvailable("NOTFOUND: text field")
        self.alert["text"] = text
        return {"text": text}

    def _setrange(self, help, value):
        if not self.tempo_locked:
            self.tempo = value
        return {}

    def _dialog_submit(self, hwnd, path):
        f, self.dialog_ = self.dialog_[1], None
        f(path)
        return {}

    def _dialog_cancel(self, hwnd):
        self.dialog_ = None
        return {"closed": True}

    def _shot(self, path):
        return {}

    # ------------------------------------------------------------------ files
    def _detect(self, path):
        ns = [n for t in read_midi(Path(path)) for n in t]
        self.detected = [tuple(sorted({n.pitch for n in ns if n.start == s})) for s in sorted({n.start for n in ns})]

    def _save_midi(self, path):
        if not any(t["notes"] for t in self.tracks):
            return  # the real one accepts the name and writes nothing
        write_midi(Path(path), {t["name"]: t["notes"] for t in self.tracks})
        f = mido.MidiFile(path)
        f.tracks = f.tracks[1:]  # the real export has no separate tempo track
        f.save(path)

    def _save_state(self, path):
        d = {"tempo": self.tempo, "tracks": [{"name": t["name"], "armed": t["armed"], "notes": [n.as_dict() for n in t["notes"]]} for t in self.tracks]}
        Path(path + ".mid").write_text(json.dumps(d))  # Scaler appends the extension it used last

    def _load_state(self, path):
        d = json.loads(Path(path).read_text())
        self.tempo = d["tempo"]
        self.tracks = [{"name": t["name"], "armed": t["armed"], "notes": [Note(n["pitch"], n["start"], n["duration"], n["velocity"]) for n in t["notes"]]} for t in d["tracks"]]

    # ------------------------------------------------------------------ helpers for tests
    def user_track(self, name, notes):
        self.tracks.append({"name": name, "notes": list(notes), "armed": False})


__all__ = ["FakeScaler", "FakePlayer", "ScalerError"]
