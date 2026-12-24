"""An in-memory Scaler 3 behind the worker protocol: same names, menus, dialogs and MIDI export as the real 3.4.0 (measured 2026-12-23).
With a DAW as its process it behaves like the plug-in in Cubase 16 (measured too): its window exists only while the DAW is active, Play can be
bound to the DAW, and a take begins a little late, so that a note sent exactly on the start is lost.

It is stricter than friendly: clicks work only in front, menus only offer what the real ones offer, dialogs write real files."""
from __future__ import annotations

import json
from pathlib import Path

import mido
import numpy as np
import soundfile as sf

from nocturne.scaler.adapter import H, PAGES, SOUNDS, NotAvailable, ScalerError, SyncLost
from nocturne.scaler.midi_io import read_midi, write_midi
from nocturne.theory.core import Note


class FakePlayer:
    def __init__(self, scaler, ports=("MusicAI Keys",)):
        self.s, self.available = scaler, list(ports)
        self.spoil = 0  # that many takes lose a note
        self.late_ms, self.leads = 0.0, []  # the machine is that much slower than usual; Scaler puts every note on the nearest 1/16

    def ports(self):
        return {"inputs": [], "outputs": [f"{p} {i}" for i, p in enumerate(self.available)]}

    def prepare(self, port, bpm, lead, notes):
        if port not in self.available:
            raise NotAvailable(f"MIDI port '{port}' not found")
        s, me, ns = self.s, self, list(notes)
        self.leads.append((bpm, round((lead - 4) * 60000 / bpm, 3)))
        late = max(0, int(((lead - 4) * 60000 / bpm + self.late_ms) / (15000 / bpm) + .5)) / 4
        if s.daw and (lead - 4) * 60000 / bpm + self.late_ms < 4:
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
                            t["notes"] += [Note(n.pitch, round(n.start * 4) / 4 + late, max(n.duration - .02, n.duration * .8), n.velocity) for n in got]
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
        self.menu_items, self.path, self.dialog_, self.alert, self.export = [], [], None, None, None
        self.midi_in, self.daw_sync, self.dead, self.hidden_ui = True, False, False, False
        self.chords_selected = False
        self.section = "sketch"  # of the Create page; Scaler remembers the last one
        self.daw, self.swallow_play, self.tempo_locked = process.startswith("Cubase"), 0, False
        self.mixer, self.steal_focus_after, self.calls = True, None, []
        self.combos = {"Export Range": "Loop", "MIDI File Format": "Single Track"}
        self.states: dict[str, dict] = {}
        self.menu_target = None
        self.pointer_away = False  # on another monitor: no menu opens
        self.sounds = None  # panel "Sounds": {"track", "group", "paged"}
        self.audio_range, self.audio_exports, self.audio_fails = "Loop", 0, False  # the audio tab remembers its own range
        self.wrong_sounds = False  # another version of Scaler with another order of the rows
        self.channels_locked = False  # the menu closes, the channel stays
        self.scrolled = 0  # the User Tracks scroll under the pinned Main Track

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

    def _pointer(self):
        moved, self.pointer_away = self.pointer_away, False
        return {"moved": moved}

    def _menu(self):
        return {"items": list(self.menu_items)}

    def _menu_checked(self):
        ch = self.tracks[self.menu_target[1]].get("channel", 1) if isinstance(self.menu_target, tuple) and self.menu_target[0] == "track" else None
        return {"checked": {n: (True if n == "DAW Sync" and self.daw_sync or n == f"Midi Ch: {ch}" else None) for n in self.menu_items}}

    def _menu_close(self):
        """One Escape: a submenu first, then its parent; with no menu open it closes the plug-in window in Cubase (seen 2026-12-24)."""
        if not self.menu_items and self.daw:
            self.dead = True
        elif "Midi Ch: 1" in self.menu_items and "Select All" in self.menu_items:
            self.menu_items = [n for n in self.menu_items if not n.startswith("Midi Ch: ")]
        else:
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
        add("CheckBox", "", H["piano"], (812, 1516, 85, 81), on=True)
        if self.page == "browse":
            add("Text", "Detect MIDI", rect=(1139, 486, 273, 21))
            add("Text", "Detect", rect=(891, 481, 200, 33))
            add("Button", "", H["detect_file"], (1335, 474))
            add("CheckBox", "", "Play current Chord Set", (1468, 464, 66, 66))
            add("Button", "", H["detect_clear"], (2865, 457, 77, 77))
            for i, v in enumerate(self.detected[:9]):
                add("Text", self.name(v), rect=(1580 + i * 140, 455, 116, 24))
        elif self.page == "create" and self.section != "sketch":
            add("Text", "Circle Of Fifths Chords", rect=(1700, 860, 260, 30))
        elif self.page == "create":
            for j in range(1, 8):
                y = 520 + j * 106
                add("CheckBox", "", H["sketch_play"], (1470, y, 65, 65))
                add("CheckBox", "", H["sketch_bind"], (2633, y - 5, 74, 75))
                add("Button", "", H["sketch_menu"], (2807, y + 7, 52, 52))
                for i, n in enumerate(self.sketch[j]):
                    if n:  # a cell can be taken and still show no name
                        add("Text", n, rect=(1570 + i * 132, y - 2, 110, 24))
                if len(self.sketch[j]) < 8:
                    add("Button", "Add Chord", H["sketch_add"], (1553 + len(self.sketch[j]) * 132, y - 11, 134, 89))
        else:
            add("Button", "", H["motions"], (1040, 434, 77, 77))
            add("Text", "D Phrygian scale", rect=(1174, 455, 273, 38))
            add("CheckBox", "", H["preview"], (1146, 920, 56, 56))
            if self.chords_selected:
                add("Button", "Auto Voice Leading", rect=(860, 1040, 250, 46))
            for i, t in enumerate(self.tracks[:13]):  # the real one exposes no more rows
                y = 595 if i == 0 else 707 + (i - 1) * 96 - self.scrolled
                add("Button", "", H["menu"], (1031, y, 52, 52))
                if i:
                    add("CheckBox", "", H["arm"], (926, y + 42, 52, 52), on=t["armed"])
                add("CheckBox", "", H["solo"], (985, y + 42, 52, 52), on=t.get("solo", False))
                add("CheckBox", "", H["mute"], (1036, y + 42, 52, 52), on=t.get("mute", False))
            for i, t in enumerate(self.tracks[:13]):
                if self.mixer and i < 7:
                    add("Text", t["name"], rect=(1293 + i * 261, 990, 261, 42))
                    x = 1293 + i * 261
                    add("Slider", "", H["volume"], (x + 142, 1036, 49, 196), value=f"{t.get('volume', 0.0):.1f}dB")
                    add("Slider", "", H["pan"], (x + 55, 1165, 52, 52), value=f"{t.get('pan', 0)}%")
                    add("CheckBox", "", H["sound_on"], (x + 23, 1255, 42, 47), on=True)
                    add("Text", t.get("sound", "Felt Piano"), rect=(x + 67, 1268, 120, 23))
                    add("CheckBox", "", "Enable/disable track's insert FX slot plugin", (x + 23, 1315, 42, 47), on=True)
                    add("Text", "None", rect=(x + 67, 1328, 120, 23))
                    add("CheckBox", "", H["solo"], (x + 43, 1040, 52, 52), on=t.get("solo", False))  # the same switches again
                    add("CheckBox", "", H["mute"], (x + 43, 1092, 52, 52), on=t.get("mute", False))
            for i, s in enumerate(sorted({n.start for n in self.tracks[0]["notes"]})[:14]):
                v = tuple(sorted(n.pitch for n in self.tracks[0]["notes"] if n.start == s))
                add("Text", self.name(v), rect=(1141 + i * 140, 614, 116, 24))
        if self.export is not None:
            add("Text", "Export", rect=(1225, 623, 1400, 116))
            add("Button", ["Export Audio", "Export MIDI", "Export Main Track Chord Set", "Export Current User Preset"][self.export], rect=(1876, 1404, 448, 56))
            if self.export == 0:
                add("Text", "Export Range", rect=(1656, 1152, 210, 52))
                add("ComboBox", self.audio_range, rect=(2282, 1152, 262, 52))
            if self.export == 1:
                for i, (k, v) in enumerate(self.combos.items()):
                    add("Text", k, rect=(1656, 1006 + 79 * i, 210, 52))
                    add("ComboBox", v, rect=(2282, 1006 + 79 * i, 262, 52))
        if self.sounds:
            add("Text", "Sounds", rect=(1169, 586, 1350, 113))
            add("Button", "Close", rect=(2412, 618, 49, 49))
            add("ListItem", "Row 20", rect=(-1630, 696, 434, 76))  # a hidden list
            for x, n, paged in ((1194, 5, 0), (1626, len(SOUNDS), 0), (2058, len(SOUNDS[self.sounds["group"]]), self.sounds["paged"])):
                for i in range(n):
                    add("ListItem", f"Row {i + 1}", rect=(x, 696 + 74 * i - paged, 434, 76))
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
        if self.sounds:
            row = int((y - 696 + (self.sounds["paged"] if x >= 2058 else 0)) // 74)
            groups = list(SOUNDS)
            if 1626 <= x < 2058 and row < len(groups):
                self.sounds.update(group=groups[row], paged=0 if groups[row] != self.sounds["group"] else self.sounds["paged"])
            elif 2470 < x < 2492 and (y > 1100 or y < 740) and len(SOUNDS[self.sounds["group"]]) > 10:
                self.sounds["paged"] = 714 if y > 1100 else 0
            elif 2058 <= x < 2400 and row < len(SOUNDS[self.sounds["group"]]) and y < 1460:
                self.tracks[self.sounds["track"]]["sound"] = SOUNDS[self.sounds["group"]][row - self.wrong_sounds]
                self.sounds = None
            return {}
        if self.page == "arrange" and self.mixer and 1262 < y < 1300 and x > 1350 and not right:
            t = int((x - 1293) // 261)
            now = self.tracks[t].get("sound", "Felt Piano")
            g = next((g for g, v in SOUNDS.items() if now in v), "Piano")
            self.sounds = {"track": t, "group": g, "paged": 714 if now in SOUNDS[g][10:] else 0}  # opens at the present sound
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
        elif self.page == "create" and near(892, 1310, 60):
            self.section = "sketch"
        return {}

    def _open(self, target, items):
        if self.pointer_away:
            return
        self.menu_target, self.menu_items = target, items

    def _invoke(self, help=None, name=None, type=None, nth=0):
        if self.alert:
            if name == "OK":
                self.tracks[self.alert["index"]]["name"] = self.alert["text"]
            self.alert = None
        elif name == "Close" and self.sounds:
            self.sounds = None
        elif help == H["export"]:
            self.export = 0
        elif help == H["motions"]:
            self.menu_target = "motions"
        elif help == H["menu"]:
            self._open(("track", nth), [*(["Clear Track"] if nth == 0 else ["Rename Track", "Delete Track"]), "Select All", "MIDI Output Channel"])
        elif help == H["sketch_menu"]:
            self._open(("row", nth), ["Select All", "Delete All"])
        elif help == H["arm"]:
            self.tracks[nth + 1]["armed"] = not self.tracks[nth + 1]["armed"]
        elif help in (H["solo"], H["mute"]):
            k, n = "solo" if help == H["solo"] else "mute", len(self.tracks[:13])
            t = self.tracks[nth if nth < n else nth - n]
            t[k] = not t.get(k, False)
        elif name == "Export Audio":
            self.dialog_ = ("", self._save_audio)
        elif help == H["detect_file"]:
            self.dialog_ = ("Select a file", self._detect)
        elif name == "Options":
            self._open("options", ["Audio/MIDI Settings...", "Save current state...", "Load a saved state..."])
        elif name == "Auto Voice Leading":  # any change will do: the second chord is inverted
            ns, t = self.tracks[0]["notes"], sorted({n.start for n in self.tracks[0]["notes"]})[1]
            low = min((n for n in ns if n.start == t), key=lambda n: n.pitch)
            ns[ns.index(low)] = Note(low.pitch + 12, low.start, low.duration, low.velocity)
        elif name == "Export MIDI":
            self.dialog_ = ("Save MIDI location:", self._save_midi)
        elif name == "Export Main Track Chord Set":
            self.dialog_ = ("Please select the location to save the chord set", lambda p: Path(p).write_text("<CHORDSET/>"))
        elif type == "ComboBox":
            if self.export == 0:
                self._open("audio range", ["Loop", "Arrangement"])
                return {}
            k = next(k for k, v in self.combos.items() if v == name)
            self._open(("combo", k), ["Loop", "Arrangement"] if k == "Export Range" else ["Single Track", "Multi Track"])
        return {}

    def _pick(self, name, expand=False):
        if name not in self.menu_items:
            raise NotAvailable(f"NOTFOUND: menu item '{name}'")
        t = self.menu_target
        if expand and name == "MIDI Output Channel":  # the submenu opens beside its parent, both are exposed
            self.menu_items = [*self.menu_items, *[f"Midi Ch: {i}" for i in range(1, 17)]]
            return {}
        if expand:
            self.menu_items = ["Append", "Insert at Playhead Position", "Replace at Playhead Position"] if "Main" in name else [f"Add To Sketch: Sketch {i}" for i in range(1, 8)]
            return {}
        self.menu_items, self.menu_target = [], None
        main = self.tracks[0]
        if t == "detected" and name == "Append":
            t0 = max((n.start for n in main["notes"]), default=-4) + 4
            main["notes"] += [Note(p, t0 + i * 4.0, 3.999, 110) for i, v in enumerate(self.detected) for p in v]
        elif isinstance(t, tuple) and t[0] == "row" and name == "Delete All":
            self.sketch[t[1] + 1] = []
        elif t == "detected" and name.startswith("Add To Sketch"):
            n = int(name.split()[-1])
            self.sketch[n] = (self.sketch[n] + [self.name(v) for v in self.detected])[:8]
        elif t == "clip" and name == "Select All":
            self.chords_selected = True
        elif t == "clip" and name.endswith("Length"):
            f = 2 if name.startswith("Double") else .5
            main["notes"] = [Note(n.pitch, n.start * f, n.duration * f, n.velocity) for n in main["notes"]]
        elif t == "play":
            self.daw_sync = not self.daw_sync
        elif t == "audio range":
            self.audio_range = name
        elif isinstance(t, tuple) and t[0] == "combo":
            self.combos[t[1]] = name
        elif isinstance(t, tuple) and t[0] == "track":
            if name.startswith("Midi Ch: "):
                if not self.channels_locked:
                    self.tracks[t[1]]["channel"] = int(name.split()[-1])
            elif name == "Clear Track":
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

    def _setrange(self, help, value, nth=0):
        if help in (H["volume"], H["pan"]):
            self.tracks[nth]["volume" if help == H["volume"] else "pan"] = value
        elif not self.tempo_locked:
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

    def _save_audio(self, path):
        """The sounds as measured in the real one: Felt Piano is weak and dies away at once, Ethereal Wonders throbs, the others hold."""
        if self.audio_fails:
            return
        self.audio_exports += 1
        assert self.audio_range == "Arrangement"
        sr, k = 8000, 60 / self.tempo
        x = np.zeros((int((max((n.end for t in self.tracks for n in t["notes"]), default=0) * k + 2) * sr), 2), np.float32)
        solo = any(t.get("solo") for t in self.tracks)
        for t in self.tracks:
            if (solo and not t.get("solo")) or (not solo and t.get("mute")):
                continue
            sound, gain, pan = t.get("sound", "Felt Piano"), 10 ** (t.get("volume", 0.0) / 20), t.get("pan", 0) / 100
            for n in t["notes"]:
                s = np.arange(int(n.duration * k * sr)) / sr
                w = .05 * (n.velocity / 110) ** 1.5 * sum(np.sin(2 * np.pi * h * 440 * 2 ** ((n.pitch - 69) / 12) * s) / h for h in (1, 2, 3, 4))
                w = w * (.5 * np.exp(-s / .3) if sound == "Felt Piano" else (.1 + (np.sin(2 * np.pi * 1.1 * s) > 0)) if sound == "Ethereal Wonders" else np.minimum(1, s / .05))
                a = int(n.start * k * sr)
                x[a:a + len(w)] += (w * gain)[:, None] * np.array([1 - max(0, pan), 1 + min(0, pan)])
        sf.write(path, x, sr, subtype="PCM_24", format="WAV")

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
