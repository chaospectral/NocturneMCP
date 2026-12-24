"""Drives an already open Scaler 3 through what it really offers: UI Automation elements, its own menus and file dialogs, and a MIDI port.

Scaler has no public scripting API. Every position is derived at run time from a NAMED element of the interface and scaled by its
current size; after every action the interface is read again, and a step whose effect is not seen raises SyncLost - nothing is
clicked "in the hope" that it worked. What was written is proved only by Scaler's own MIDI export (see session.py)."""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Callable, Sequence

from ..theory.core import Note

HERE = Path(__file__).parent
ANCHOR = "Open Scaler's Export window"
H = {
    "export": ANCHOR,
    "detect": "Open Scaler's detect window",
    "detect_file": "Detect chords from a MIDI or audio file",
    "detect_clear": "Delete all detected chords",
    "favourite": "Add current preset to favorites",
    "play": "Play Main Track sequencer - right click for DAW sync on/off",
    "rewind": "Rewind Arrange Page sequencer to start position",
    "loop": "Activate loop region on Arrange Page sequencer",
    "tempo": "Scaler's global tempo",
    "motions": "Open Motion browser to create new track",
    "menu": "Open the track menu for additional options",
    "arm": "Arm user track to capture incoming MIDI",
    "bind": "Bind Incoming MIDI notes to the Main Track chords",
    "preview": "Enable/disable MIDI note audio preview",
    "panic": "Stop all active MIDI notes",
    "piano": "Display Scaler's Instrument Panel as a piano/keyboard",
    "sketch_play": "Play the Sketch row of chords sequentially",
    "sketch_add": "Add an empty chord and edit it in Suggest Variations",
    "sketch_menu": "Open the row menu: options apply to all chords of the row",
    "sketch_bind": "Bind Incoming MIDI notes to the row of chords",
    "motion_main": "Enable/disable Motion for Main Track chords",
    "humanize": "Enable/disable humanisation for Main Track Motion",
    "keys_lock": "Enable Keys Lock to map keyboard notes to scale or chord notes",
    "voice_grouping": "Enable Voice Grouping for the Main Track",
    "volume": "Adjust track volume",
    "pan": "Adjust track's stereo positioning",
    "solo": "Solo track",
    "mute": "Mute track",
    "sound_on": "Enable/disable track's internal sound or instrument plugin",
}
# Panel "Sounds" > Internal Sounds of Scaler 3.4.0. To UI Automation its rows are only "Row 3", so the order is kept here; what was really chosen is read back from the mixer.
SOUNDS = {
    "Piano": ("Digital Piano", "Electric Piano", "Felt Piano", "Grand Piano", "Soft Piano", "Vintage Keys"),
    "Synth": ("Celestial Existence", "Detroit", "Distance", "Dream On", "Dusty Nostalgia", "Ethereal Wonders", "Heavy Hitter", "Housey", "Lofi", "Marimba", "Old Swells", "Pluckity", "Simple FM",
              "Simple Pulse", "Sine", "Square Saw", "Substantial", "Super Saw", "Wide Pad", "Wide Pluck"),
    "Guitar": ("Acoustic Guitar", "Alternative Guitar", "Electric Guitar", "Retro Electric", "Six Strings", "Steel Acoustic"),
    "Hybrid": ("Hybrid Keys", "Hybrid Orchestra", "Hybrid Staccato"),
    "Orchestra": ("Brass Ensemble", "Choir", "Staccato Strings", "String Ensemble", "Wood Ensemble"),
    "Bass": ("808 Bass", "Bass Guitar", "Chorus Bass", "FM Bass", "Jazz Bass", "Orchestral Bass", "Retro Bass", "Saw Bass", "Slap Bass", "Tight Bass"),
}
PAGES = {"browse": 0, "create": 1, "arrange": 2}
PAGE_MARK = {"browse": H["detect_file"], "create": H["sketch_play"], "arrange": H["motions"]}
PROCESSES = r"^(Scaler 3|Cubase.*|reaper|Scaler3.*)$"
SKETCHES = 7
SKETCH_CHORDS = 8
MAX_CHORD_NOTES = 8
MAX_TRACKS = 13  # rows of the Arrange page that UI Automation can see, Main Track included (measured with 14 tracks)


class ScalerError(RuntimeError):
    """Something could not be done; nothing is claimed about the state."""


class SyncLost(ScalerError):
    """The interface did not react as expected, or the user took over. Automation has stopped."""


class NothingExported(SyncLost):
    """Scaler took the file name and wrote no file. It does that when the arrangement holds no notes."""


class NotAvailable(ScalerError):
    """No Scaler window, or its interface does not expose what is needed."""


class Ambiguous(ScalerError):
    """Several Scaler instances: the user has to choose."""


# -------------------------------------------------------------------------------------------------- worker processes
class UiaWorker:
    """Persistent PowerShell process with .NET UI Automation: no extra packages, no mouse movement."""

    def __init__(self, timeout: float = 25.0):
        self.timeout = timeout
        self._p: subprocess.Popen | None = None
        self._lock = threading.RLock()

    def _start(self):
        if os.name != "nt":
            raise NotAvailable("UI Automation exists only on Windows")
        self._p = subprocess.Popen(["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(HERE / "uia_worker.ps1")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def call(self, op: str, **args) -> dict:
        with self._lock:
            if self._p is None or self._p.poll() is not None:
                self._start()
            p = self._p
            box: list[str] = []
            p.stdin.write(json.dumps({"op": op, "args": args}, ensure_ascii=True) + "\n")
            p.stdin.flush()
            t = threading.Thread(target=lambda: box.append(p.stdout.readline()), daemon=True)
            t.start()
            t.join(self.timeout)
            if t.is_alive() or not box or not box[0]:
                self.close()
                raise SyncLost(f"the UI worker did not answer to '{op}' within {self.timeout:g} s")
        r = json.loads(box[0])
        if r["ok"]:
            return r.get("result") or {}
        e = r["error"]
        for key, cls in (("NOTFRONT", SyncLost), ("LOST", SyncLost), ("NOFOCUS", SyncLost), ("MISMATCH", SyncLost), ("OUTSIDE", SyncLost), ("NOTFOUND", NotAvailable), ("NOPATTERN", NotAvailable)):
            if key in e:
                raise cls(e)
        raise ScalerError(e)

    def close(self):
        p, self._p = self._p, None
        if p and p.poll() is None:
            try:
                p.stdin.write('{"op":"quit"}\n')
                p.stdin.flush()
                p.wait(2)
            except Exception:
                p.kill()


class MidiPlayer:
    """Plays notes into a (virtual) MIDI port from the Python that owns python-rtmidi."""

    def __init__(self, python: str | None):
        self.python = python

    def _run(self, *lines) -> subprocess.Popen:
        if not self.python or not Path(self.python).exists():
            raise NotAvailable("no Python with python-rtmidi configured (config cubase_bridge_python)")
        p = subprocess.Popen([self.python, str(HERE / "midi_worker.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for ln in lines:
            p.stdin.write(json.dumps(ln) + "\n")
        p.stdin.flush()
        return p

    def ports(self) -> dict:
        out, err = self._run({"list": True}).communicate(timeout=20)
        if not out.strip():
            raise NotAvailable(f"MIDI ports cannot be listed: {err.strip()[-200:]}")
        return json.loads(out.splitlines()[-1])

    def prepare(self, port: str, bpm: float, lead: float, notes: Sequence[Note]) -> "PreparedTake":
        p = self._run({"port": port, "bpm": bpm, "lead": lead, "notes": [[n.pitch, n.start, n.duration, n.velocity, 0] for n in notes]})
        first = p.stdout.readline().strip()
        if first != "ready":
            p.kill()
            raise NotAvailable(json.loads(first).get("error", first) if first.startswith("{") else f"MIDI worker failed: {p.stderr.read()[-200:]}")
        return PreparedTake(p, (max((n.end for n in notes), default=0) + lead) * 60 / bpm)


class PreparedTake:
    def __init__(self, p: subprocess.Popen, seconds: float):
        self.p, self.seconds = p, seconds

    def go(self):
        self.p.stdin.write("go\n")
        self.p.stdin.flush()

    def wait(self) -> dict:
        try:
            out, _ = self.p.communicate(timeout=self.seconds + 15)
        except subprocess.TimeoutExpired:
            self.p.kill()
            raise SyncLost("the MIDI player did not finish")
        last = out.strip().splitlines()[-1] if out.strip() else ""
        if not last.startswith("{"):
            raise SyncLost("the MIDI port was lost while playing")
        return json.loads(last)

    def cancel(self):
        if self.p.poll() is None:
            self.p.kill()


# -------------------------------------------------------------------------------------------------- adapter
class ScalerAdapter:
    def __init__(self, worker=None, player: MidiPlayer | None = None, sleep: Callable[[float], None] = time.sleep):
        self.w = worker or UiaWorker()
        self.player = player
        self.sleep = sleep
        self.target: dict | None = None
        self._front = 0

    # ---- finding and reading
    def instances(self, deep: bool = False) -> dict:
        """Open Scaler windows. Cubase hides plug-in windows while another program is active: those carry hidden=True."""
        r = self.w.call("list", processes=PROCESSES, deep=deep)
        return {**r, "instances": list(r["instances"]) + list(r.get("hidden") or [])}

    def attach(self, pid: int | None = None, hwnd: int | None = None) -> dict:
        found = self.instances()
        inst = [i for i in found["instances"] if (pid is None or i["pid"] == pid) and (hwnd is None or i["hwnd"] == hwnd)]
        if not inst:
            if found.get("blocked"):
                b = found["blocked"][0]
                raise SyncLost(f"the window '{b['title']}' is open but its controls are hidden: Scaler is probably waiting for an answer to a question, or is still loading; answer it and try again")
            hosts = [h["process"] for h in found["hosts"]]
            raise NotAvailable("no open Scaler window found" + (f" (running: {', '.join(sorted(set(hosts)))}; open the Scaler plug-in window)" if hosts else "; open Scaler 3 first"))
        if len(inst) > 1:
            raise Ambiguous("several Scaler windows are open, choose one by hwnd: " + "; ".join(f"{i['hwnd']} = {i['process']} '{i['title']}'" for i in inst))
        if inst[0].get("iconic"):
            raise NotAvailable("the Scaler window is minimised; restore it first")
        i = inst[0]
        self.target = {**i, "standalone": i["process"].lower().startswith("scaler")}
        try:
            if not self.target["standalone"]:
                self.w.call("target", hwnd=i["hwnd"], pid=i["pid"], force=True)  # the interface exists only once the window is shown
            with self.awake():
                self.wait("the Scaler interface becomes readable", lambda: self._bind(i), 5)
        except ScalerError:
            self.target = None
            raise
        return self.target

    def _bind(self, i: dict) -> bool:
        try:
            self.w.call("target", hwnd=i["hwnd"], pid=i["pid"])
            return True
        except NotAvailable:
            return False

    def awake(self):
        """In a DAW the interface can be read only while the DAW is active; the standalone Scaler can be read in the background."""
        return nullcontext() if self.target and self.target["standalone"] else self.front()

    def detach(self):
        self.target = None
        self.w.close()

    def elements(self) -> list[dict]:
        if not self.target:
            raise NotAvailable("not connected; call scaler_connect first")
        with self.awake():
            return self.w.call("tree")["elements"]

    @staticmethod
    def pick(els: list[dict], help: str | None = None, name: str | None = None, type: str | None = None) -> list[dict]:
        return [e for e in els if (help is None or e.get("help") == help) and (name is None or e.get("name") == name) and (type is None or e["type"] == type)]

    def one(self, key: str, els: list[dict] | None = None, n: int = 0) -> dict:
        r = self.pick(els if els is not None else self.elements(), help=H.get(key, key))
        if len(r) <= n:
            raise NotAvailable(f"Scaler does not show '{H.get(key, key)}'")
        return r[n]

    def scale(self, els: list[dict]) -> float:
        """Interface zoom relative to the layout these offsets were measured in (the Export button is 49 px wide there)."""
        return self.one("export", els)["rect"][2] / 49.0

    def page(self, els: list[dict] | None = None) -> str:
        els = els if els is not None else self.elements()
        for p, mark in PAGE_MARK.items():
            if len(self.pick(els, help=mark)) >= (SKETCHES if p == "create" else 1):  # one alone can belong to the strip below, which may show a lane on any section
                return p
        return "unknown"

    def wait(self, what: str, cond: Callable[[], object], timeout: float = 4.0):
        t0 = time.monotonic()
        while True:
            r = cond()
            if r:
                return r
            if time.monotonic() - t0 >= timeout:
                raise SyncLost(f"Scaler did not react as expected: {what}")
            self.sleep(.08)

    @contextmanager
    def front(self):
        """Scaler reacts to clicks only while its window is active; the previous window comes back afterwards."""
        self._front += 1
        try:
            if self._front == 1 and not self.w.call("front").get("front"):
                raise SyncLost("the Scaler window cannot be brought to the front")
            yield
        finally:
            self._front -= 1
            if self._front == 0:
                try:
                    self.w.call("restore")
                except ScalerError:
                    pass

    def click(self, x: float, y: float, right: bool = False):
        self.w.call("click", x=round(x), y=round(y), right=right)

    def click_until(self, what: str, x: float, y: float, cond: Callable[[], object], tries: int = 4):
        """For harmless, repeatable clicks (tabs): a panel that is still opening may swallow the first one."""
        for i in range(tries):
            self.click(x, y)
            try:
                return self.wait(what, cond, 1.0)
            except SyncLost:
                if i == tries - 1:
                    raise

    def click_el(self, e: dict, right: bool = False):
        x, y, w, h = e["rect"]
        self.click(x + w / 2, y + h / 2, right)

    def state(self) -> dict:
        with self.awake():
            return self._state()

    def _state(self) -> dict:
        els = self.elements()
        page = self.page(els)
        tempo = self.one("tempo", els).get("value")
        out = {"page": page, "tempo": float(tempo) if tempo else None, "ui_scale": round(self.scale(els), 3), "overlay": self.overlay(els), "dialogs": self.w.call("dialogs")["dialogs"]}
        scale = [e["name"] for e in els if e["type"] == "Text" and e["name"].lower().endswith((" scale", " mode"))]
        out["scale"] = scale[0] if scale else None
        for k in ("motion_main", "humanize", "keys_lock", "voice_grouping", "loop"):
            e = self.pick(els, help=H[k])
            out[k] = e[0].get("on") if e else None
        if page == "arrange":
            out["tracks"] = self.tracks(els)
            out["visible_main_chords"] = [e["name"] for e in self._main_clips(els)]
        elif page == "create":
            out["sketches"] = self._sketch_lanes(els)
        return out

    def overlay(self, els: list[dict]) -> str | None:
        if self.is_alert(els):
            return "question (OK / Cancel)"
        for n in ("Export", "Motions"):
            if any(e["type"] == "Text" for e in self.pick(els, name=n)):
                return n
        if self.pick(els, name="Sounds", type="Text") and self.pick(els, name="Close", type="Button"):
            return "Sounds"
        return None

    def is_alert(self, els: list[dict]) -> bool:
        """A modal question of Scaler: while it is open, nothing else of the interface is exposed."""
        return bool(self.pick(els, name="OK", type="Button") and self.pick(els, name="Cancel", type="Button"))

    def _rows(self, els: list[dict]) -> list[dict]:
        """Main Track first, as in Scaler's own order: it is pinned while the User Tracks scroll under it, so scrolled ones can lie higher on the screen (seen 2026-12-24)."""
        r = self.pick(els, help=H["menu"])
        return r[:1] + sorted(r[1:], key=lambda e: e["rect"][1])

    def tracks(self, els: list[dict] | None = None) -> list[dict]:
        els = els if els is not None else self.elements()
        rows = self._rows(els)
        k = self.scale(els)
        main = [e for e in self.pick(els, name="Main Track", type="Text")]
        names = []
        if main:
            y = main[0]["rect"][1]
            names = [e["name"] for e in sorted((e for e in els if e["type"] == "Text" and e.get("rect") and abs(e["rect"][1] - y) < 6 * k), key=lambda e: e["rect"][0])]
            names = names[:names.index("Master")] if "Master" in names else names
        arms = self.pick(els, help=H["arm"])
        out = []
        for i, r in enumerate(rows):
            y0 = r["rect"][1]
            arm = next((a for a in arms if 0 <= a["rect"][1] - y0 < 60 * k), None) if i else None
            out.append({"index": i, "name": names[i] if i < len(names) else None, "kind": "main" if i == 0 else "user" if arm else "motion", "armed": arm.get("on") if arm else None})
        return out

    def _main_clips(self, els: list[dict]) -> list[dict]:
        rows = self._rows(els)
        if not rows:
            return []
        k = self.scale(els)
        x0, y0 = rows[0]["rect"][0] + rows[0]["rect"][2], rows[0]["rect"][1]
        return sorted((e for e in els if e["type"] == "Text" and e.get("rect") and e["rect"][0] > x0 and -10 * k < e["rect"][1] - y0 < 60 * k), key=lambda e: e["rect"][0])

    def _sketch_lanes(self, els: list[dict]) -> list[dict]:
        k, mid = self.scale(els), lambda e: e["rect"][1] + e["rect"][3] / 2
        out = []
        for i, p in enumerate(sorted(self.pick(els, help=H["sketch_play"]), key=mid)[:SKETCHES]):  # an eighth one belongs to the strip below
            x0 = p["rect"][0] + p["rect"][2]
            row = [e for e in els if e.get("rect") and e["rect"][0] >= x0 and abs(mid(e) - mid(p)) < 46 * k]
            bind = min((e["rect"][0] for e in self.pick(row, help=H["sketch_bind"])), default=float("inf"))
            names = [e["name"] for e in sorted((e for e in row if e["type"] == "Text" and e["name"] and e["rect"][0] < bind), key=lambda e: e["rect"][0])]
            first = any(e["rect"][0] - x0 < 60 * k for e in self.pick(row, help=H["sketch_add"]))
            out.append({"lane": i + 1, "chords": names, "empty": not names and first})
        return out

    # ---- moving about
    def goto(self, page: str) -> list[dict]:
        els = self.elements()
        self.require_clear(els)
        if self.page(els) != page:
            k = self.scale(els)
            f = self.one("favourite", els)["rect"]
            tab = (f[0] - (103 + (2 - PAGES[page]) * 77) * k, f[1] + 24 * k)
            if page == "create":
                self._open_sketch(*tab)
            else:
                self.click_until(f"page '{page}' opens", *tab, lambda: self.page() == page)
            els = self.elements()
        return els

    def _open_sketch(self, x: float, y: float):
        """The Create page comes back with the section used last (Circle Of Fifths, Colors ...); only Sketch has the lanes, and it is the lowest section."""
        seen = lambda: self.page() == "create"
        self.click(x, y)
        try:
            self.wait("page 'create' opens", seen, 1.5)
        except SyncLost:
            els = self.elements()
            k, p = self.scale(els), self.one("piano", els)["rect"]
            self.click_until("section 'Sketch' of the page 'create' opens", p[0] + p[2] / 2 + 38 * k, p[1] + p[3] / 2 - 246 * k, seen)

    def require_clear(self, els: list[dict] | None = None):
        d = self.w.call("dialogs")["dialogs"]
        if d:
            raise SyncLost(f"a dialog is open in Scaler: '{d[0]['title']}'; close it first")
        o = self.overlay(els if els is not None else self.elements())
        if o:
            raise SyncLost(f"the Scaler panel '{o}' is open; close it first")

    def menu(self, open_it: Callable[[], None], *must: str) -> list[str]:
        self.w.call("pointer")  # Scaler opens no menu at all while the mouse pointer is on another monitor (measured with 100 % and 175 %)
        open_it()
        return self.wait(f"menu with '{must[0]}'", lambda: (lambda m: m if any(x in m for x in must) else None)(self.w.call("menu")["items"]))

    def track_menu(self, els: list[dict], index: int, must: str):
        """Opened through the button's own Invoke action, so it also works for tracks scrolled out of sight."""
        rows = self.pick(els, help=H["menu"])
        nth = rows.index(self._rows(els)[index])
        items = self.menu(lambda: self.w.call("invoke", help=H["menu"], nth=nth), "Rename Track", "Clear Track")
        if ("Rename Track" in items) != bool(index) or must not in items:  # only the Main Track cannot be renamed
            self._close_menu()
            raise SyncLost(f"the menu that opened does not belong to track {index}, or it has no '{must}'; nothing was chosen")
        return items

    def choose(self, *path: str):
        for i, name in enumerate(path):
            last = i == len(path) - 1
            self.wait(f"menu item '{name}'", lambda: name in self.w.call("menu")["items"])
            self.w.call("pick", name=name, expand=not last)
        self.wait("the menu closes", lambda: not self.w.call("menu")["items"])

    def dialog(self, title_part: str, timeout: float = 6.0) -> dict:
        return self.wait(f"dialog '{title_part}'", lambda: next((d for d in self.w.call("dialogs")["dialogs"] if title_part.lower() in d["title"].lower()), None), timeout)

    def file_dialog(self, title_part: str, path: Path):
        d = self.dialog(title_part)
        self.w.call("dialog_submit", hwnd=d["hwnd"], path=str(path))
        try:
            self.wait("the file dialog closes", lambda: not self.w.call("dialogs")["dialogs"], 6)
        except SyncLost:
            for x in self.w.call("dialogs")["dialogs"]:  # e.g. "file exists" or "not found": answer No and give up
                self.w.call("dialog_cancel", hwnd=x["hwnd"])
            raise

    # ---- reading out
    def _export(self, tab: int, button: str, title: str, path: Path, combos: dict[str, str] | None = None, patient: bool = True, done: Callable[[], object] | None = None, limit: float = 8) -> Path:
        path = Path(path).resolve()
        if path.exists():
            raise ScalerError(f"{path} exists; exports never overwrite")
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.front():
            self.require_clear()
            self.w.call("invoke", help=H["export"])
            t = self.wait("the Export panel opens", lambda: next(iter(self.pick(self.elements(), name="Export", type="Text")), None))["rect"]
            els = self.elements()
            k = self.scale(els)
            try:
                self.click_until(f"export tab with '{button}'", t[0] + 175 * k, t[1] + t[3] + (37 + tab * 77) * k, lambda: self.pick(self.elements(), name=button, type="Button"))
                for label, want in (combos or {}).items():
                    self._combo(label, want)
                self.w.call("invoke", name=button, type="Button")
                self.file_dialog(title, path)
                try:
                    self.wait("the exported file appears", done or (lambda: path.exists() and path.stat().st_size > 0), limit if patient else 3)
                except SyncLost:
                    raise NothingExported("the exported file did not appear: Scaler wrote no file, so either its tracks are all empty (no MIDI arrived?) or the export failed")
            finally:
                self._close_export()
        return path

    def _combo(self, label: str, want: str):
        els = self.elements()
        lab = self.pick(els, name=label, type="Text")
        if not lab:
            raise NotAvailable(f"the export panel has no '{label}'")
        y = lab[0]["rect"][1]
        box = next((e for e in els if e["type"] == "ComboBox" and abs(e["rect"][1] - y) < e["rect"][3] / 2), None)
        if not box:
            raise NotAvailable(f"no selector next to '{label}'")
        if box["name"] == want:
            return
        self.menu(lambda: self.w.call("invoke", name=box["name"], type="ComboBox"), want)
        self.choose(want)
        self.wait(f"'{label}' = {want}", lambda: self.pick(self.elements(), name=want, type="ComboBox"))

    def _close_export(self):
        try:
            for _ in range(2):
                els = self.elements()
                t = self.pick(els, name="Export", type="Text")
                if not t or self.w.call("dialogs")["dialogs"]:
                    return
                k, r = self.scale(els), t[0]["rect"]
                self.click(r[0] + r[2] - 85 * k, r[1] + 57 * k)
                self.sleep(.4)
        except ScalerError:
            pass

    def export_midi(self, path: Path, scope: str = "Arrangement", patient: bool = True) -> Path:
        return self._export(1, "Export MIDI", "MIDI location", path, {"Export Range": scope, "MIDI File Format": "Multi Track"}, patient)

    def export_audio(self, path: Path, scope: str = "Arrangement") -> Path:
        """WAV as Scaler plays it, sounds, faders, Solo and Mute included. Faster than real time (measured: 4:40 in 11 s)."""
        path, seen = Path(path).resolve(), [0]

        def complete():  # the header holds the length only when the file is finished
            try:
                size = path.stat().st_size
                with path.open("rb") as f:
                    head = f.read(8)
            except OSError:
                return False
            before, seen[0] = seen[0], size
            return size > 1000 and size == before and (head[:4] != b"RIFF" or int.from_bytes(head[4:], "little") + 8 >= size)
        return self._export(0, "Export Audio", "", path, {"Export Range": scope}, done=complete, limit=240)

    # ---- Solo and Mute
    def _switches(self, key: str) -> tuple[list[int], list[bool]]:
        """Places and states of the switch in the track rows, in the order of `named_tracks`. The mixer shows the same switches a second time."""
        els = self.elements()
        k, every = self.scale(els), self.pick(els, help=H[key])
        rows = [i for i, e in enumerate(every) if abs(e["rect"][0] - every[0]["rect"][0]) < 8 * k]
        return rows, [bool(every[i].get("on")) for i in rows]

    def switches(self, key: str) -> list[bool]:
        self.show_mixer()
        return self._switches(key)[1]

    def set_switches(self, key: str, want: list[bool]):
        with self.front():
            self.show_mixer()
            rows, now = self._switches(key)
            if len(now) != len(want):
                raise NotAvailable(f"Scaler shows {len(now)} '{H[key]}' switches for {len(want)} tracks")
            for i, (place, a, b) in enumerate(zip(rows, now, want)):
                if a != b:
                    self.w.call("invoke", help=H[key], nth=place)
                    self.wait(f"'{H[key]}' of track {i + 1} changes", lambda: self._switches(key)[1][i] == b)

    def export_chord_set(self, path: Path) -> Path:
        return self._export(2, "Export Main Track Chord Set", "chord set", path)

    def save_state(self, path: Path) -> Path:
        """Complete state file. Only the standalone application has this; in a DAW the project itself holds the plug-in state."""
        self._standalone()
        path = Path(path).resolve()
        if self._state_file(path):
            raise ScalerError(f"{path} exists")
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.front():
            self.require_clear()
            self.menu(lambda: self.w.call("invoke", name="Options", type="Button"), "Save current state...")
            self.choose("Save current state...")
            self.file_dialog("", path)
            self.wait("the state file appears", lambda: self._state_file(path), 8)
        return self._state_file(path)

    @staticmethod
    def _state_file(path: Path) -> Path | None:
        """Scaler may append its own extension; never mistake another file of the session for the state."""
        return next((p for p in sorted(path.parent.glob(path.name + "*")) if p.stat().st_size > 0), None)

    def load_state(self, path: Path):
        self._standalone()
        if not Path(path).is_file():
            raise ScalerError(f"no state file {path}")
        with self.front():
            self.require_clear()
            self.menu(lambda: self.w.call("invoke", name="Options", type="Button"), "Load a saved state...")
            self.choose("Load a saved state...")
            self.file_dialog("", Path(path).resolve())
            self.sleep(1.0)

    def _standalone(self):
        if not self.target or not self.target.get("standalone"):
            raise NotAvailable("state files exist only in the standalone Scaler; in a DAW use the project's own versions")

    # ---- writing
    def set_tempo(self, bpm: float) -> float:
        with self.awake():
            self.w.call("setrange", help=H["tempo"], value=float(bpm))
            try:
                self.wait("the tempo changes", lambda: abs(float(self.one("tempo").get("value") or 0) - bpm) < .06, 1.5)
            except SyncLost:
                raise NotAvailable("Scaler does not accept a tempo: with DAW Sync on, the DAW sets it")
        return bpm

    def detect_file(self, midi: Path) -> None:
        """Import chords of a MIDI file into Section A. This replaces Scaler's list of detected chords (Scaler keeps a history of it)."""
        with self.front():
            els = self.goto("browse")
            if not self.pick(els, name="Detect MIDI"):
                self.w.call("invoke", help=H["detect"])
                self.wait("the detect section opens", lambda: self.pick(self.elements(), name="Detect MIDI"))
            before = self._detected_names()
            self.w.call("invoke", help=H["detect_file"])
            self.file_dialog("Select a file", midi)
            self.wait("detected chords appear", lambda: self._detected_names() and (self._detected_names() != before or before), 10)
            last = None  # long files fill the list step by step
            for _ in range(60):
                now = self._detected_names()
                if now == last:
                    break
                last = now
                self.sleep(.35)

    def _detected_names(self) -> list[str]:
        return [e["name"] for e in self._detected(self.elements())]

    def _detected(self, els: list[dict]) -> list[dict]:
        b, p = self.pick(els, help=H["detect_clear"]), self.pick(els, name="Detect MIDI")
        if not b or not p:
            return []
        x1, y0, h = b[0]["rect"][0], b[0]["rect"][1], b[0]["rect"][3]
        return [e for e in els if e["type"] == "Text" and e.get("rect") and abs(e["rect"][1] - y0) < h * .5 and e["rect"][0] + e["rect"][2] < x1 and not e.get("help") and e["name"] not in ("Detect", "Detect MIDI")]

    def _section_a(self, *path: str):
        """Context menu of the detected chords."""
        els = self.elements()
        k = self.scale(els)
        left, right = self.one("Play current Chord Set", els)["rect"], self.one("detect_clear", els)["rect"]
        clip = next((e["rect"] for e in self._detected(els) if e["rect"][0] >= left[0] + left[2] and e["rect"][0] + e["rect"][2] < right[0]), None)
        if clip is None:
            raise NotAvailable("no detected chord is visible in Section A")
        x, y = clip[0] + 20 * k, clip[1] + 50 * k
        self.menu(lambda: self.click(x, y, right=True), path[0])
        self.choose(*path)

    def detected_to_main(self, how: str = "Append"):
        if how not in ("Append", "Insert at Playhead Position", "Replace at Playhead Position"):
            raise ValueError(how)
        with self.front():
            self.goto("browse")
            self._section_a("Select All")
            self._section_a("Add to Main Track ...", how)

    def detected_to_sketch(self, n: int):
        if not 1 <= n <= SKETCHES:
            raise ValueError(f"Scaler has Sketch 1..{SKETCHES}")
        with self.front():
            self.goto("browse")
            self._section_a("Select All")
            self._section_a("Add to Sketch ...", f"Add To Sketch: Sketch {n}")

    def sketches(self) -> list[dict]:
        """All seven lanes as the section Sketch shows them. A lane counts as empty only when it has no names AND its Add button stands in the first cell: chords without a name leave no text."""
        with self.front():
            return self._sketch_lanes(self.goto("create"))

    def clear_sketch(self, lane: int, expect: Sequence[str]) -> list[dict]:
        """Only a lane that shows exactly the expected chord names is cleared."""
        with self.front():
            els = self.goto("create")
            before = self._sketch_lanes(els)
            if not expect or before[lane - 1]["chords"] != list(expect):
                raise SyncLost(f"Sketch {lane} does not hold the expected chords; nothing was deleted")
            rows = self.pick(els, help=H["sketch_menu"])
            nth = rows.index(sorted(rows, key=lambda e: e["rect"][1])[lane - 1])
            self.menu(lambda: self.w.call("invoke", help=H["sketch_menu"], nth=nth), "Delete All")
            self.choose("Delete All")
            self.wait(f"Sketch {lane} is empty", lambda: self._sketch_lanes(self.elements())[lane - 1]["empty"])
            after = self._sketch_lanes(self.elements())
            if any(x != y for x, y in zip(before, after) if x["lane"] != lane):
                raise SyncLost(f"another lane changed while Sketch {lane} was cleared")
            return after

    def show_mixer(self) -> list[dict]:
        """Track names are readable only in the mixer strips."""
        els = self.goto("arrange")
        strips = lambda: self.pick(self.elements(), help=H["volume"])
        if not strips():
            k, r = self.scale(els), self.one("preview", els)["rect"]
            self.click_until("the mixer opens", r[0] + 68 * k, r[1] + 334 * k, strips)
            els = self.elements()
        return els

    def strips(self) -> list[dict]:
        """Mixer strips that are completely in view (about six): sound or plug-in, volume in dB, stereo position in %."""
        with self.front():
            els = self.show_mixer()
            k, main = self.scale(els), self.pick(els, name="Main Track", type="Text")
            if not main:
                return []
            y, num, out = main[0]["rect"][1], lambda e: float((re.search(r"-?\d+(\.\d+)?", e.get("value") or "") or ["0"])[0]), []
            for i, h in enumerate(sorted((e for e in els if e["type"] == "Text" and e.get("rect") and abs(e["rect"][1] - y) < 6 * k), key=lambda e: e["rect"][0])):
                if h["name"] == "Master":
                    break
                x0, x1 = h["rect"][0] - 2 * k, h["rect"][0] + h["rect"][2] + 2 * k
                own = [e for e in els if e.get("rect") and x0 <= e["rect"][0] and e["rect"][0] + e["rect"][2] <= x1 and y < e["rect"][1] < y + 330 * k]
                on, vol, pan = (self.pick(own, help=H[n]) for n in ("sound_on", "volume", "pan"))
                mid = lambda e: e["rect"][1] + e["rect"][3] / 2
                label = [e for e in own if on and e["type"] == "Text" and abs(mid(e) - mid(on[0])) < 14 * k]
                if label and vol and pan:
                    out.append({"index": i, "name": h["name"], "sound": label[0]["name"], "volume_db": num(vol[0]), "pan": num(pan[0]),
                                "at": label[0]["rect"], "nth": {n: [e is x for e in self.pick(els, help=H[n])].index(True) for n, x in (("volume", vol[0]), ("pan", pan[0]))}})
            return out

    def strip(self, name: str) -> dict:
        r = next((s for s in self.strips() if s["name"] == name), None)
        if not r:
            raise NotAvailable(f"the mixer strip of '{name}' is not in view; Scaler shows about six strips to other programs")
        return r

    def set_sound(self, name: str, sound: str) -> dict:
        """One of Scaler's internal sounds, chosen in the panel 'Sounds' and proved by the name in the mixer."""
        group = next((g for g, v in SOUNDS.items() if sound in v), None)
        if not group:
            raise NotAvailable(f"'{sound}' is not one of Scaler's internal sounds: {', '.join(x for v in SOUNDS.values() for x in v)}")
        with self.front():
            s = self.strip(name)
            if s["sound"] == sound:
                return s
            self.require_clear()
            x, y, w, h = s["at"]
            self.click(x + w / 2, y + h / 2)
            is_open = lambda: self.overlay(self.elements()) == "Sounds"
            self.wait("the panel 'Sounds' opens", is_open)
            try:
                for column, row in ((0, 2), (1, list(SOUNDS).index(group)), (2, SOUNDS[group].index(sound))):
                    self._sound_row(column, row)
                    self.sleep(.45)  # the next column is filled anew
            finally:
                if is_open():  # it closes by itself only after a sound was chosen
                    self.w.call("invoke", name="Close", type="Button")
                    self.wait("the panel 'Sounds' closes", lambda: not is_open())
            self.wait(f"'{name}' plays '{sound}'", lambda: self.strip(name)["sound"] == sound)
            return self.strip(name)

    def _sound_row(self, column: int, row: int):
        """Click a row by its number. Ten rows fit; the longer list is paged with its scroll bar, the only way that works (measured)."""
        def look():
            els = self.elements()
            k, t = self.scale(els), self.pick(els, name="Sounds", type="Text")[0]["rect"]
            rows = [e for e in els if e["type"] == "ListItem" and e.get("rect") and t[0] <= e["rect"][0] < t[0] + t[2]]  # a hidden list lies outside the panel
            xs = sorted({e["rect"][0] for e in rows})
            top = min((e["rect"][1] for e in rows if e["rect"][0] == xs[0]), default=0)
            r = next((e["rect"] for e in rows if len(xs) > column and e["rect"][0] == xs[column] and e["name"] == f"Row {row + 1}"), None)
            return k, top, r, r is not None and top - 2 <= r[1] and r[1] + r[3] / 2 < top + 757 * k
        self.wait(f"row {row + 1} of column {column + 1} exists", lambda: look()[2] or row > 9)
        k, top, r, visible = look()
        for _ in range(3):  # the list opens where the present sound is, so the row can lie above or below
            if visible:
                break
            right = max(e["rect"][0] + e["rect"][2] for e in self.elements() if e["type"] == "ListItem" and e.get("rect"))
            up = r is not None and r[1] < top
            self.click(right - 12 * k, top + (20 if up else 735) * k)
            try:
                self.wait(f"row {row + 1} comes into view", lambda: look()[3], 1.5)
            except SyncLost:
                pass
            k, top, r, visible = look()
        if not visible:
            raise SyncLost(f"Scaler did not react as expected: row {row + 1} of the sound list comes into view")
        self.click(r[0] + r[2] * .3, r[1] + r[3] / 2)

    def set_level(self, name: str, volume_db: float | None = None, pan: float | None = None) -> dict:
        """Fader (-96..12 dB) and stereo position (-100..100 %) of one strip, proved by reading them again."""
        with self.front():
            s = self.strip(name)
            for key, field_, want, tol in (("volume", "volume_db", volume_db, .11), ("pan", "pan", pan, 1.01)):
                if want is None or abs(s[field_] - want) < tol / 2:
                    continue
                self.w.call("setrange", help=H[key], nth=s["nth"][key], value=float(want))
                self.wait(f"{key} of '{name}' becomes {want}", lambda: abs(self.strip(name)[field_] - want) < tol)
            return self.strip(name)

    def clip_menu(self, *path: str):
        """Context menu of the first Main Track chord."""
        els = self.goto("arrange")
        clips = self._main_clips(els)
        if not clips:
            els = self.view_to_start()
            clips = self._main_clips(els)
        if not clips:
            raise NotAvailable("the Main Track has no visible chords")
        k, r = self.scale(els), clips[0]["rect"]
        self.menu(lambda: self.click(r[0] + 20 * k, r[1] + 50 * k, right=True), path[0])
        self.choose(*path)

    def main_lengths(self, factor: float):
        """All Main Track chords ×2, ×4 or ×0.5 (Scaler's Double / Half Length)."""
        steps = {.25: ("Half Length", 2), .5: ("Half Length", 1), 1: ("", 0), 2: ("Double Length", 1), 4: ("Double Length", 2), 8: ("Double Length", 3)}
        if factor not in steps:
            raise ValueError(f"chord length factor {factor}")
        name, n = steps[factor]
        with self.front():
            for _ in range(n):
                self.clip_menu("Select All")
                self.clip_menu(name)
                self.sleep(.25)

    def auto_voice_leading(self):
        """Scaler's own Auto Voice Leading on all Main Track chords. It changes them: only on material that can be rolled back."""
        with self.front():
            self.clip_menu("Select All")
            self.wait("the chord editor opens", lambda: self.pick(self.elements(), name="Auto Voice Leading"))
            self.w.call("invoke", name="Auto Voice Leading")
            self.sleep(.6)

    def clear_main(self):
        with self.front():
            els = self.goto("arrange")
            self.track_menu(els, 0, "Clear Track")
            self.choose("Clear Track")
            self.wait("the Main Track is empty", lambda: not self._main_clips(self.elements()))

    def view_to_start(self) -> list[dict]:
        """The timeline scrolls only with the playhead: rewind and run the transport for a moment."""
        self.stop()
        self.rewind()
        self._press_play()
        self.sleep(.35)
        self.stop()
        self.rewind()
        self.sleep(.2)
        return self.elements()

    def rewind(self):
        with self.awake():
            self.w.call("invoke", help=H["rewind"])
        self.sleep(.15)

    def create_user_track(self, name: str) -> dict:
        name = name[:28]
        with self.front():
            els = self.goto("arrange")
            els = self.show_mixer()
            before = len(self._rows(els))
            self.w.call("invoke", help=H["motions"])
            t = self.wait("the Motions panel opens", lambda: next((e for e in self.pick(self.elements(), name="Motions", type="Text")), None))["rect"]
            k = self.scale(els)
            self.sleep(.3)
            self.click(t[0] + 175 * k, t[1] + t[3] + (37 + 6 * 77) * k)
            self.wait("a new track appears", lambda: len(self._rows(self.elements())) == before + 1)
            tr = self.tracks()
            if tr[-1]["kind"] != "user":
                raise SyncLost("the new track is not a User Track")
            self.rename_track(len(tr) - 1, name)
            return {**self.tracks()[-1], "name": name}

    def named_tracks(self) -> list[dict]:
        """All tracks with names. Strips outside the mixer's view are not exposed: those names are read from the rename question, which is cancelled."""
        with self.front():
            els = self.show_mixer()
            tr = self.tracks(els)
            for t in tr:
                if t["name"] is None and t["index"] == 0:
                    t["name"] = "Main Track"
                elif t["name"] is None:
                    self.track_menu(self.elements(), t["index"], "Rename Track")
                    self.choose("Rename Track")
                    self.wait("the rename panel opens", lambda: self.is_alert(self.elements()))
                    f = self.w.call("fields")["fields"]
                    self.w.call("invoke", name="Cancel", type="Button")
                    self.wait("the rename panel closes", lambda: self.page() == "arrange")
                    t["name"] = f[0] if f else None
            return tr

    def rename_track(self, index: int, name: str):
        with self.front():
            els = self.show_mixer()
            self.track_menu(els, index, "Rename Track")
            self.choose("Rename Track")
            self.wait("the rename panel opens", lambda: self.is_alert(self.elements()))
            try:
                now = self.w.call("fields")["fields"]
                if not now:
                    raise SyncLost("the name field cannot be read")
                self.w.call("settext", current=now[0], text=name)
            except ScalerError:
                self.w.call("invoke", name="Cancel", type="Button")
                raise
            self.w.call("invoke", name="OK", type="Button")
            self.wait("the rename panel closes", lambda: self.page() == "arrange")
            got = self.tracks()[index]["name"]
            if got is not None and got != name:
                raise SyncLost(f"the track is called '{got}', not '{name}'")

    def delete_track(self, index: int, expect_name: str):
        """Only a track whose name is exactly the expected one is deleted."""
        with self.front():
            tr = self.named_tracks()
            els = self.elements()
            if index <= 0 or index >= len(tr) or tr[index]["name"] != expect_name:
                raise SyncLost(f"track {index} is not '{expect_name}'; nothing was deleted")
            self.track_menu(els, index, "Delete Track")
            self.choose("Delete Track")
            self.wait("the track disappears", lambda: len(self._rows(self.elements())) == len(tr) - 1)

    def arm(self, index: int, on: bool = True):
        """Arm exactly one User Track."""
        with self.awake():
            self._arm(index, on)

    def _arm(self, index: int, on: bool):
        els = self.elements()
        k = self.scale(els)
        y = self._rows(els)[index]["rect"][1]
        arms = self.pick(els, help=H["arm"])
        for n, a in enumerate(arms):
            want = on and 0 <= a["rect"][1] - y < 60 * k
            if bool(a.get("on")) != want:
                self.w.call("invoke", help=H["arm"], nth=n)
        self.wait("the track is armed" if on else "the track is disarmed", lambda: [bool(t["armed"]) for t in self.tracks()][index] is on and sum(bool(t["armed"]) for t in self.tracks()) == int(on))

    def daw_sync(self, want: bool | None = None) -> bool | None:
        """Read, and if asked set, DAW Sync (menu of the Play button). None in the standalone Scaler, which has no such thing."""
        if not self.target or self.target["standalone"]:
            return None
        with self.front():
            self.menu(lambda: self.click_el(self.one("play"), right=True), "DAW Sync")
            # a ticked item says On, an unticked one has no tick state at all (both measured in Cubase 16)
            now = self.w.call("menu_checked")["checked"].get("DAW Sync") is True
            if want is None or now == want:
                self._close_menu()
                return now
            self.choose("DAW Sync")
            self.menu(lambda: self.click_el(self.one("play"), right=True), "DAW Sync")
            now = self.w.call("menu_checked")["checked"].get("DAW Sync") is True
            self._close_menu()
            if now is not want:
                raise SyncLost("DAW Sync did not change")
            return now

    def _close_menu(self, settle: float = 0.0):
        """Escape goes out only while a menu is really there: without one it closes the plug-in window in Cubase (seen 2026-12-24).
        settle = seconds a menu may take to vanish by itself after something was chosen."""
        gone = lambda: not self.w.call("menu")["items"]
        for _ in range(5):
            try:
                self.wait("the menu closes", gone, settle)
                return
            except SyncLost:
                self.w.call("menu_close")  # a submenu goes first, its parent with the next one
            settle = max(settle, .5)
        self.wait("the menu closes", gone)

    def midi_channel(self, index: int, want: int | None = None) -> int:
        """MIDI output channel (1..16) of one track, from the ticks of its menu; set if asked, and read again."""
        if want is not None and not 1 <= want <= 16:
            raise ValueError(f"MIDI channel {want} is not in 1..16")

        def look() -> int:
            self.track_menu(self.elements(), index, "MIDI Output Channel")
            self.w.call("pick", name="MIDI Output Channel", expand=True)
            seen = self.wait("the list of channels opens", lambda: (lambda c: c if any(k.startswith("Midi Ch: ") for k in c) else None)(self.w.call("menu_checked")["checked"]))
            on = [int(k.rsplit(" ", 1)[1]) for k, v in seen.items() if v and k.startswith("Midi Ch: ")]
            if len(on) != 1:
                self._close_menu()
                raise SyncLost(f"the MIDI channel of track {index} cannot be read: {on}")
            return on[0]
        with self.front():
            self.goto("arrange")
            now = look()
            if want is None or now == want:
                self._close_menu()
                return now
            self.w.call("pick", name=f"Midi Ch: {want}")
            self._close_menu(1.0)
            now = look()
            self._close_menu()
            if now != want:
                raise SyncLost(f"track {index} stayed on MIDI channel {now}")
            return now

    def playing(self) -> bool:
        """Seen on the Play button itself. The button is a toggle, so nothing is pressed without knowing this first."""
        p = None
        with self.awake():
            for i in range(6):  # the symbol fades while the button changes
                p = self.w.call("playing", help=H["play"]).get("playing")
                if p is not None:
                    break
                self.sleep(.06)
        if p is None:
            raise NotAvailable("it cannot be seen whether Scaler is playing")
        return bool(p)

    def _press_play(self):
        """Scaler takes this only as a click while its window is active; its Invoke action does nothing (measured)."""
        with self.front():
            self.click_el(self.one("play"))

    def stop(self, tries: int = 4):
        """Until Scaler is seen standing still: a click may be swallowed."""
        for i in range(tries):
            try:
                with self.front():
                    if not self.playing():
                        return
                    self._press_play()
                    self.wait("Scaler stops", lambda: not self.playing(), 1.5)
                return
            except SyncLost:
                if i == tries - 1:
                    raise
                self.sleep(1.0)

    def record(self, index: int, notes: Sequence[Note], port: str, bpm: float, lead_ms: float = 0.0) -> dict:
        """Play the notes into the armed User Track; Scaler may stay in the background meanwhile. Success is decided later by the readback, not here."""
        if not self.player:
            raise NotAvailable("no MIDI player configured")
        take = self.player.prepare(port, bpm, 4 + lead_ms * bpm / 60000, notes)
        try:
            with self.awake():
                if self.page() != "arrange":
                    with self.front():
                        self.goto("arrange")
                self.stop()
                self.arm(index)
                self.rewind()
                with self.front():  # nothing may come between the click and the first note, not even giving the focus back
                    self._press_play()
                    take.go()
                self.wait("Scaler starts", self.playing, 1.5)
            r = take.wait()  # Scaler records in the background: the window in front is needed only for the two clicks
            self.sleep(4 * 60 / bpm)
            self.stop()
            self.sleep(.3)
            self.arm(index, False)
        except Exception:
            take.cancel()
            try:
                with self.awake():
                    self.stop()
                    self.arm(index, False)  # whatever is still running, nothing more is recorded
                    self.w.call("invoke", help=H["panic"])
            except ScalerError:
                pass
            raise
        return r

    def shot(self, path: Path) -> Path:
        self.w.call("shot", path=str(path))
        return Path(path)
