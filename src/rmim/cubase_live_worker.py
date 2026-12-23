"""Works on the project that is open in Cubase, through the NeoCP bridge (Steinberg MIDI Remote API + loopMIDI ports).

Runs as its own process with the Python of the bridge (`Config.cubase_bridge_python`), so it must not import rmim.
One JSON job on stdin, one JSON answer on the last line of stdout.

Facts measured on Cubase 16.0.5 (2026-12-23) that shape this code:
* the API cannot insert notes: they are recorded in real time. Record starts 0.1-0.5 s late, never the same: so a take goes behind
  the end of the song, is read back, cut exactly at the bars and pasted where it belongs;
* only SysEx is safe. The default NRPN way loses the high part of the address now and then, so "record" (slot 2) mutes channel 5 (slot 258)
  or selects channel 7 (slot 386); and `bridge.command()` fires twice;
* selection and position are confirmed up to a few seconds late, and a value the bridge believes to be set already is ignored by Cubase:
  every one is waited for, a track is selected by way of its neighbour;
* "Write MIDI File to Project Folder" never overwrites and leaves muted tracks out;
* "Split at Cursor" and "Split Loop" cut held notes on EVERY track, whatever is selected. A range (Range Tool)
  reaches over all tracks once it did so, nothing resets it. So a part is edited in the empty space behind the project, see rewrite();
* recorded controllers come back as a smoothed curve, a few steps off, never event by event.
"""
from __future__ import annotations

import io
import json
import os
import re
import statistics
import sys
import time

PPQ = 480
LAG = 2.0  # seconds after which the state reported by the bridge can be trusted
START_TOL, LEN_TOL = .03, .07  # beats; a real-time take is exact to about 0.005


class LiveError(RuntimeError):
    pass


def position(bar: int, rest: float, den: int = 4) -> str:
    """Bars+Beats string of Cubase: bar.beat.sixteenth.tick (120 ticks per sixteenth)."""
    ticks = int(round(rest * PPQ))
    beat, r = divmod(ticks, PPQ * 4 // den)
    six, tick = divmod(r, PPQ // 4)
    return f"{bar}.{beat + 1}.{six + 1}.{tick}"


def parse_position(s: str | None) -> tuple[int, ...] | None:
    m = re.match(r"\s*(-?\d+)\.\s*(\d+)\.\s*(\d+)\.\s*(\d+)\s*$", s or "")
    return tuple(int(x) for x in m.groups()) if m else None


def parse_tracks(data: bytes) -> dict[str, dict]:
    """name -> {"notes": [(pitch, start, dur, vel, ch)], "ctl": [(time, type, a, b, ch)], "raw": exact events}"""
    import mido
    mf = mido.MidiFile(file=io.BytesIO(data), charset="latin-1")
    out: dict[str, dict] = {}
    for t in mf.tracks:
        at, notes, ctl, raw, on = 0, [], [], [], {}
        for m in t:
            at += m.time
            if m.is_meta:
                continue
            raw.append((at, str(m.copy(time=0))))
            x = at / mf.ticks_per_beat
            if m.type == "note_on" and m.velocity:
                on.setdefault((m.channel, m.note), []).append((x, m.velocity))
            elif m.type in ("note_on", "note_off"):
                if on.get((m.channel, m.note)):
                    s, v = on[(m.channel, m.note)].pop(0)
                    notes.append((m.note, s, x - s, v, m.channel))
            elif m.type != "sysex":
                ctl.append((x, *control_key(m), m.channel))
        name = _text(t.name)
        if name and (notes or ctl):
            while name in out:
                name += "'"
            out[name] = {"notes": sorted(notes, key=lambda n: (n[1], n[0])), "ctl": sorted(ctl), "raw": sorted(raw)}
    return out


def _text(s: str) -> str:
    raw = s.encode("latin-1", "replace")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp1251", "replace") if re.search(r"[\u00c0-\u00ff]{3}", s) else s


def control_key(m) -> tuple[str, int, int]:
    if m.type == "control_change":
        return "cc", m.control, m.value
    if m.type == "pitchwheel":
        return "pb", 0, m.pitch
    if m.type == "program_change":
        return "pc", 0, m.program
    return ("at", m.note, m.value) if m.type == "polytouch" else ("at", -1, m.value)


def compare_notes(want: list, got: list, start_tol: float = START_TOL, len_tol: float = LEN_TOL) -> dict:
    """want/got: (pitch, start, dur, vel, ch); each found note is used once."""
    left = list(got)
    missing, worst = [], 0.0
    for w in want:
        hit = min((g for g in left if g[0] == w[0] and g[3] == w[3] and g[4] == w[4] and abs(g[1] - w[1]) <= start_tol and abs(g[2] - w[2]) <= len_tol),
                  key=lambda g: abs(g[1] - w[1]), default=None)
        if hit is None:
            missing.append(list(w))
            continue
        worst = max(worst, abs(hit[1] - w[1]))
        left.remove(hit)
    return {"ok": not missing and not left, "missing": missing[:8], "extra": [list(x) for x in left[:8]], "worst_start_beats": round(worst, 4)}


def compare_controllers(want: list, got: list, old: list, ranges: list) -> dict:
    """Outside the ranges nothing may differ; inside the curve is compared (0..127), Cubase smooths what it records."""
    def inside(t):
        return any(r["start"] - .004 <= t < r["end"] - .004 for r in ranges)

    def rest(c):
        return sorted((round(x[0] * PPQ), *x[1:]) for x in c if not inside(x[0]))
    worst, planned = 0.0, [x for x in want if inside(x[0])]
    for t, kind, num, val, ch in planned:
        same = [x for x in got if (x[1], x[2], x[4]) == (kind, num, ch) and x[0] <= t + .03]
        if not any(x[1:3] == [kind, num] and x[4] == ch and t < x[0] < t + .04 for x in map(list, planned)):
            worst = max(worst, abs(max(same)[3] - val) / (64 if kind == "pb" else 1) if same else 999)
    if {(x[1], x[2], x[4]) for x in got if inside(x[0])} - {(x[1], x[2], x[4]) for x in planned}:
        worst = 999
    kept = rest(got) == rest(old)
    return {"controllers_ok": kept and worst <= 6, "controllers_max_deviation": round(worst, 1), "controllers_elsewhere_untouched": kept}


def take_start(events: list, take: dict, e0: float) -> float:
    """Beats from the free bar e0 to beat 0 of the take. No event of beat 0 may lie before it, or the cut would lose it."""
    want = sorted((x[1], x[2], x[3]) for x in events if x[0] == "note")
    got = sorted((n[1], n[0], n[3]) for n in take["notes"] if n[1] >= e0 - .01)
    ctl = [(x[0], x[2], x[3], x[1]) for x in events if x[0] != "note"]
    late = [c for c in take["ctl"] if c[0] >= e0 - .01]
    if sorted(g[1:] for g in got) != sorted(x[1:] for x in want) or (ctl and not late):
        raise LiveError(f"the take has {len(got)} notes instead of {len(want)}, {len(late)} controller events: "
                        "check that the track input is 'All MIDI Inputs' or 'NeoCP Notes'")
    if want:
        first = got[0][0] - want[0][0]
        offs = []
        for g in got:
            hit = min((g[0] - x[0] for x in want if x[1:] == g[1:]), key=lambda o: abs(o - first))
            if abs(hit - first) < .05:
                offs.append((hit, g[0]))
        zero = statistics.median(o for o, _ in offs)
        early = [t for o, t in offs if t - zero < .02]
    else:
        zero, early = late[0][0] - min(x[3] for x in ctl), []
    early += [c[0] for c in late if abs(c[0] - zero) < .02]
    z = int((min([zero, *early]) - e0) * PPQ + 1e-6) / PPQ - 1 / PPQ  # Cubase keeps finer positions than the file shows
    if z < .1:
        raise LiveError("the take started too early to be cut")
    return z


class Live:
    def __init__(self, bridge, folder: str, stem: str, sleep=time.sleep, now=time.perf_counter):
        self.b, self.sleep, self.now = bridge, sleep, now
        bridge.write_mode = "sysex"
        self.folder = folder
        self.mid = os.path.join(folder, stem + ".mid") if stem else ""
        self.undoable = 0

    # ---- reading
    def wait(self, pred, timeout: float, what: str):
        if not self.b.wait_for(pred, timeout):
            raise LiveError(f"Cubase did not confirm: {what}")

    def names(self) -> list[str]:
        return [c["name"] for c in self.b.bank_channels()]

    def state(self) -> dict:
        t = self.b.transport
        tr = [{"name": n, **{k: bool(self.b.value(f"ch{i}.{k}")) for k in ("mute", "solo", "rec")}} for i, n in enumerate(self.names())]
        return {"tempo": t.get("tempo"), "cursor": t.get("cursor"), "cursor_format": t.get("cursor_format"), "tracks": tr,
                "playing": bool(self.b.value("transport.play")), "recording": bool(self.b.value("transport.record")),
                "cycle": bool(self.b.value("transport.cycle")), "more_tracks_than_mirrored": len(tr) >= self.b.bank_size}

    def read_midi(self) -> bytes:
        """What Cubase plays now. A file of that name that was there before is put back untouched."""
        if not os.path.isdir(self.folder):
            raise LiveError(f"no such project folder: {self.folder}")
        keep = None
        if os.path.exists(self.mid):
            keep = self.mid + f".rmim-keep-{os.getpid()}"
            os.rename(self.mid, keep)
        try:
            for _ in range(3):  # Cubase drops the command while it is still finishing a recording
                self.command("File", "Write MIDI File to Project Folder", undo=False)
                end = self.now() + 7
                while self.now() < end:
                    self.sleep(.25)
                    try:
                        if os.path.getsize(self.mid):
                            with open(self.mid, "rb") as f:
                                data = f.read()
                            parse_tracks(data)
                            os.remove(self.mid)
                            return data
                    except (OSError, EOFError, ValueError):
                        pass  # still being written
            raise LiveError(f"Cubase wrote no '{os.path.basename(self.mid)}' into {self.folder}. Is this project the active one, "
                            "and does the folder belong to it?")
        finally:
            if keep:
                if os.path.exists(self.mid):
                    os.remove(self.mid)
                os.rename(keep, self.mid)

    # ---- small steps, each confirmed
    def command(self, category: str, name: str, undo: bool = True):
        self.b.request("cmd", category=category, command=name)
        self.undoable += undo
        self.sleep(.35)

    def locate(self, which: str, pos: str):
        want = parse_position(pos)
        self.b.request("time", locator=which, value=pos)
        self.wait(lambda: parse_position(self.b.transport.get(which)) == want, 8, f"{which} at {pos}")

    def select(self, name: str) -> int:
        names = self.names()
        if names.count(name) != 1:
            raise LiveError(f"{names.count(name)} tracks named '{name}' in Cubase, exactly one is needed" +
                            ("" if name in names else f". Tracks: {names}"))
        i = names.index(name)
        for k in ([i + 1 if i + 1 < len(names) else i - 1] if len(names) > 1 else []) + [i]:
            self.b.set(f"ch{k}.selected", 1.0)
            self.sleep(LAG)
        self.wait(lambda: self.selected(names) == [i] and self.b.channel_title("sel") == name, 10, f"only '{name}' is selected")
        return i

    def selected(self, names: list[str]) -> list[int]:
        return [k for k in range(len(names)) if self.b.value(f"ch{k}.selected")]

    def stop(self):
        self.b.set("transport.stop", 1.0)
        self.sleep(.1)
        self.b.set("transport.stop", 0.0)
        self.b.set("transport.record", 0.0)
        self.sleep(.4)

    # ---- the take
    def record(self, ch: int, events: list, length: float, rec: float):
        """Play the events into the armed track behind the end of the song. No clock is shared with Cubase: see take_start()."""
        import mido
        self.locate("cursor", self.at(rec))
        self.sleep(.5)
        tempo = float(self.b.transport.get("tempo") or 120)
        spb = 60.0 / tempo
        names = self.names()
        self.b.set_and_wait(f"ch{ch}.rec", 1.0)
        self.sleep(LAG)
        armed = [k for k in range(len(names)) if self.b.value(f"ch{k}.rec")]
        if armed != [ch] or self.selected(names) != [ch]:
            raise LiveError(f"armed for recording: {[names[k] for k in armed]}, selected: {[names[k] for k in self.selected(names)]}; "
                            f"only '{names[ch]}' may be. Nothing was recorded")
        start = parse_position(self.at(rec + .25))
        msgs = []
        for x in events:
            kind, at, a, v, c = x[:5]
            if kind == "note":
                msgs += [(at, 2, mido.Message("note_on", note=a, velocity=v, channel=c)),
                         (at + x[5], 0, mido.Message("note_off", note=a, velocity=64, channel=c))]
            elif kind == "cc":
                msgs.append((at, 1, mido.Message("control_change", control=a, value=v, channel=c)))
            elif kind == "pb":
                msgs.append((at, 1, mido.Message("pitchwheel", pitch=v, channel=c)))
            elif kind == "pc":
                msgs.append((at, 1, mido.Message("program_change", program=v, channel=c)))
            elif kind == "at":
                msgs.append((at, 1, mido.Message("aftertouch", value=v, channel=c) if a < 0 else mido.Message("polytouch", note=a, value=v, channel=c)))
        self.undoable += 1
        self.b.set("transport.record", 1.0)
        try:
            self.wait(lambda: (parse_position(self.b.transport.get("cursor")) or (0,)) >= start, 12, "recording is running (is Precount on?)")
            self.sleep(.3)
            if (armed := [k for k in range(len(names)) if self.b.value(f"ch{k}.rec")]) != [ch]:
                raise LiveError(f"Cubase armed {[names[k] for k in armed]} when the recording started, nothing was played")
            t0 = self.now()
            sounding = set()
            try:
                for at, _, m in sorted(msgs, key=lambda e: e[:2]):
                    while (left := t0 + at * spb - self.now()) > 0:
                        self.sleep(left - .002 if left > .004 else .0002)
                    self.b.link.notes.send(m)
                    if m.type == "note_on":
                        sounding.add((m.channel, m.note))
                    elif m.type == "note_off":
                        sounding.discard((m.channel, m.note))
            finally:
                for c, n in sounding:
                    self.b.link.notes.send(mido.Message("note_off", note=n, channel=c))
            while (left := t0 + (length + .6) * spb - self.now()) > 0:
                self.sleep(min(left, .2))
        finally:
            self.stop()
            self.b.set_and_wait(f"ch{ch}.rec", 0.0)
        self.sleep(.4)

    def at(self, beat: float) -> str:
        """Bars+Beats string of a beat of the timeline (self.sigs: [bar, beat, beats per bar, denominator])."""
        t = round(beat * PPQ)
        bar, b0, per, den = [x for x in self.sigs if round(x[1] * PPQ) <= t][-1]
        n, rest = divmod(t - round(b0 * PPQ), round(per * PPQ))
        return position(bar + n, rest / PPQ, den)

    def beat(self, pos: str) -> float:
        p = parse_position(pos)
        bar, b0, per, den = [x for x in self.sigs if x[0] <= p[0]][-1]
        return b0 + (p[0] - bar) * per + (p[1] - 1) * 4 / den + (p[2] - 1) / 4 + p[3] / PPQ

    def edge(self, which: str) -> float:
        """Beat where the selected events begin ("Locate Selection") or end ("Locate Selection End")."""
        self.locate("cursor", self.last)
        self.command("Transport", which, undo=False)
        self.wait(lambda: parse_position(self.b.transport.get("cursor")) != parse_position(self.last), 8, "the selected events were found")
        self.sleep(.6)
        return self.beat(self.b.transport["cursor"])

    def window(self, a: float, z: float, how: str):
        """Delete or Cut everything between two beats. Only for the free space: it works on all tracks."""
        self.command("Edit", "Select None", undo=False)
        self.locate("left", self.at(a))
        self.locate("right", self.at(z))
        self.command("Edit", "Split Loop")
        self.command("Edit", "Select in Loop", undo=False)
        self.command("Edit", how)
        self.command("Edit", "Select None", undo=False)

    def move(self, shift: float):
        """Move all events of the selected track by so many beats."""
        self.command("Edit", "Select None", undo=False)
        self.command("Edit", "Select All on Tracks", undo=False)
        start = self.edge("Locate Selection")
        self.command("Edit", "Cut")
        self.locate("cursor", self.at(start + shift))
        self.command("Edit", "Paste")

    def rewrite(self, name: str, ch: int, job: dict, has_old: bool):
        """The part is carried into the empty space behind the project, gets its new bars there and is carried back: no command that
        can cut a note of another track is ever used where other tracks have events."""
        self.sigs = job["sigs"]
        self.command("Tool", "Object Selection Tool: Normal Sizing", undo=False)
        self.b.request("time", locator="cursor", value="9999.1.1.0")  # Cubase stops at the end of the project
        self.sleep(LAG)
        self.last = "{}.{}.{}.{}".format(*parse_position(self.b.transport["cursor"]))
        self.command("Edit", "Select All", undo=False)
        used = max([self.edge("Locate Selection End")] + [r["end"] for r in job["ranges"]])
        per = self.sigs[-1][2]
        free = self.beat(self.at(used + 3 * per - .01).split(".")[0] + ".1.1.0")  # song beat x is carried to free + x
        rec = self.beat(self.at(free + used + 3 * per - .01).split(".")[0] + ".1.1.0")
        need = rec + max(r["end"] - r["start"] for r in job["ranges"]) + 6 * per
        if need > self.beat(self.last):
            raise LiveError(f"the project is too short to work behind its music: set Project > Project Setup > Duration to at least "
                            f"{self.at(need).split('.')[0]} bars (now {self.last.split('.')[0]}), then repeat")
        if has_old:
            self.move(free)
        for rg in job["ranges"]:
            if has_old:
                self.window(free + rg["start"], free + rg["end"], "Delete")
            if rg["events"]:
                length = rg["end"] - rg["start"]
                self.record(ch, rg["events"], length, rec)
                z = rec + take_start(rg["events"], parse_tracks(self.read_midi()).get(name) or {"notes": [], "ctl": []}, rec)
                self.window(z, z + length, "Cut")
                self.locate("cursor", self.at(free + rg["start"]))
                self.command("Edit", "Paste")
                self.window(rec, min(rec + length + 40, self.beat(self.last)), "Delete")  # lead-in and tail of the take
        if job["want"] or job["want_ctl"]:
            self.move(-free)
        else:
            self.command("Edit", "Select All on Tracks", undo=False)
            self.command("Edit", "Delete")

    def rollback(self, before: dict) -> bool:
        """Undo one step at a time and stop as soon as the music is back: some of our steps may not be in the history, and one Undo
        too many would take away the user's own work. An empty split or an extra track version may remain."""
        raw = {n: t["raw"] for n, t in before.items()}
        for i in range(self.undoable + 1):
            if {k: t["raw"] for k, t in parse_tracks(self.read_midi()).items()} == raw:
                return True
            if i < self.undoable:
                self.command("Edit", "Undo", undo=False)
        return False

    def apply(self, job: dict) -> dict:
        self.sleep(LAG)
        st = self.state()
        chosen = self.selected(self.names())
        if parse_position(st["cursor"]) is None:
            raise LiveError("set the primary time format of the Cubase transport to Bars+Beats")
        if st["playing"] or st["recording"]:
            raise LiveError("Cubase is playing or recording: stop it first")
        name = job["track"]
        info = next((t for t in st["tracks"] if t["name"] == name), None)
        if info is None:
            raise LiveError(f"no track '{name}' in Cubase. Add an instrument or MIDI track with exactly this name, then repeat")
        if info["mute"]:
            raise LiveError(f"'{name}' is muted: Cubase leaves muted tracks out of its MIDI file, so the result could not be checked. Unmute it")
        before_bytes = self.read_midi()
        before = parse_tracks(before_bytes)
        old = before.get(name, {"notes": [], "ctl": []})
        chk = compare_notes([tuple(n) for n in job["expect"]], old["notes"], .02, .02)
        if not chk["ok"]:
            raise LiveError(f"'{name}' was changed in Cubase since RMIM read it: run cubase_live_open again. {json.dumps(chk, ensure_ascii=False)}")
        armed = [i for i, t in enumerate(st["tracks"]) if t["rec"]]
        tr = self.b.transport
        locs = {k: "{}.{}.{}.{}".format(*parse_position(tr.get(k))) for k in ("left", "right", "cursor") if parse_position(tr.get(k))}
        problem, checked, after_bytes = None, {}, before_bytes
        try:
            for i in armed:
                self.b.set_and_wait(f"ch{i}.rec", 0.0)
            if st["cycle"]:
                self.b.set_and_wait("transport.cycle", 0.0)
            ch = self.select(name)
            has_old = bool(old["notes"] or old["ctl"])
            if has_old:
                self.command("TrackVersions", "Duplicate Version")  # the original part stays as the previous version
            self.rewrite(name, ch, job, has_old)
            after_bytes = self.read_midi()
            after = parse_tracks(after_bytes)
            others = [n for n in set(before) | set(after) if n != name and (before.get(n) or {}).get("raw") != (after.get(n) or {}).get("raw")]
            new = after.get(name, {"notes": [], "ctl": []})
            checked = compare_notes([tuple(n) for n in job["want"]], new["notes"])
            if others:
                problem = f"other tracks changed: {others}"
            elif not checked["ok"]:
                problem = f"the notes in Cubase are not the planned ones: {json.dumps(checked, ensure_ascii=False)}"
            checked.update(compare_controllers(job["want_ctl"], new["ctl"], old["ctl"], job["ranges"]))
        except Exception as e:  # noqa: BLE001 - whatever happened, the project must be put back
            problem = f"{type(e).__name__}: {e}" if not isinstance(e, LiveError) else str(e)
        out = {"track": name, "ok": problem is None, "check": checked}
        if problem:
            out["problem"] = problem
            try:
                out["rolled_back"] = self.rollback(before)
            except Exception as e:  # noqa: BLE001
                out["rolled_back"] = False
                out["rollback_error"] = str(e)
        for k, v in locs.items():
            self.b.request("time", locator=k, value=v)
        if st["cycle"]:
            self.b.set("transport.cycle", 1.0)
        if len(chosen) == 1:  # with "Enable Record on Selected Track" arming follows the selection
            self.b.set(f"ch{chosen[0]}.selected", 1.0)
            self.sleep(LAG)
        for i, t in enumerate(st["tracks"]):
            if bool(self.b.value(f"ch{i}.rec")) != t["rec"]:
                self.b.set_and_wait(f"ch{i}.rec", float(t["rec"]))
        self.sleep(LAG)
        mixer = [(t["name"], t["mute"], t["solo"], t["rec"]) for t in self.state()["tracks"]]
        was = [(t["name"], t["mute"], t["solo"], t["rec"]) for t in st["tracks"]]
        if mixer != was:
            out["mixer_changed"] = [a[0] for a, c in zip(was, mixer) if a != c]
        out["midi"] = after_bytes if problem is None else before_bytes
        return out


def main() -> dict:
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    from neocp.bridge import CubaseBridge
    from neocp.link import MidoLink
    b = CubaseBridge(MidoLink())
    b.connect(timeout=6)
    live = Live(b, job.get("folder", ""), job.get("stem", ""))
    if job["action"] == "status":
        return {"ok": True, "cubase": (b.info.get("features") or {}).get("app_version"), **live.state()}
    if b.link.notes is None and job["action"] == "apply":
        raise LiveError("the loopMIDI port 'NeoCP Notes' is missing")
    if job["action"] == "read":
        out = {"ok": True, **live.state(), "midi": live.read_midi()}
    else:
        out = live.apply(job)
    with open(job["out"], "wb") as f:
        f.write(out.pop("midi"))
    return out


if __name__ == "__main__":
    try:
        res = main()
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "problem": str(e) if type(e).__name__ in ("LiveError", "CubaseError") else f"{type(e).__name__}: {e}"}
    sys.stdout.write("\n" + json.dumps(res, ensure_ascii=True) + "\n")
    sys.stdout.flush()
    os._exit(0)  # the MIDI driver keeps a thread alive
