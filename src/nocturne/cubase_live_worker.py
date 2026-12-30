"""Works on the project that is open in Cubase, through the NeoCP bridge (Steinberg MIDI Remote API + loopMIDI ports).

Runs as its own process with the Python of the bridge (`Config.cubase_bridge_python`), so it must not import nocturne.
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
* recorded controllers come back as a smoothed curve, a few steps off, never event by event;
* tracks that were deleted stay in the list of the bridge until Cubase restarts, always behind the real ones, and cannot be selected;
* the Pattern Editor takes notes only through Step Input. A key held while the cursor moves right becomes one long (tied) note.
  Commands that follow each other too fast are lost there: a step to the right needs more time than a note;
* plug-ins of the selected track are readable and settable, but some (Acustica Audio) show parameters only after their window was open once,
  and titles can be shifted against the values: trust the read-back and a look at the window. Automation is not written here;
* Acustica Audio stands in Cubase's plug-in list under two vendor names, 'Acustica' and (most of them) 'Acqua'.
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
NOTE_GAP, REST_GAP = .08, .16  # seconds per step in the Pattern Editor
START_TOL, LEN_TOL = .03, .07  # beats; a real-time take is exact to about 0.005


ACUSTICA = re.compile(r"\b(?:acustica(?:\s+audio)?|acqua)\b", re.I)  # one maker, two vendor names in Cubase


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


def _num(s) -> float | None:
    """The number in what Cubase shows ('-6.02', '-6,0 dB', '-oo' is None)."""
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(s if s is not None else ""))
    return float(m.group().replace(",", ".")) if m else None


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
            keep = self.mid + f".nocturne-keep-{os.getpid()}"
            self.unlocked(lambda: os.rename(self.mid, keep))
        try:
            for patience in (12, 12, 20):  # Cubase drops the command while it is still finishing a recording; a big project takes its time (seen live: more than 7 s)
                self.command("File", "Write MIDI File to Project Folder", undo=False)
                end = self.now() + patience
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
                    self.unlocked(lambda: os.remove(self.mid))
                self.unlocked(lambda: os.rename(keep, self.mid))

    def unlocked(self, work, patience: float = 20):
        """Cubase holds a file for a while that it has just written."""
        end = self.now() + patience
        while True:
            try:
                return work()
            except PermissionError:
                if self.now() > end:
                    raise LiveError(f"Cubase still holds '{os.path.basename(self.mid)}': wait a moment and repeat") from None
                self.sleep(.5)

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
        for k in ([i - 1 if i else 1] if len(names) > 1 else []) + [i]:  # the one before is real, the one behind may be deleted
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

    def enter_steps(self, steps: list) -> dict:
        """Fill the pattern that is open in the Pattern Editor, Step Input on. [pitch, velocity, steps] is a note, None a rest of one step."""
        import mido
        if self.b.value("transport.play") or self.b.value("transport.record"):
            raise LiveError("Cubase is playing or recording: stop it first")

        def right():
            self.b.request("cmd", category="Navigate", command="Right")
            self.sleep(REST_GAP)
        for x in steps:
            if x is None:
                right()
                continue
            self.b.link.notes.send(mido.Message("note_on", note=x[0], velocity=x[1]))
            try:
                self.sleep(NOTE_GAP / 2)
                for _ in range(x[2] - 1):
                    right()
            finally:
                self.b.link.notes.send(mido.Message("note_off", note=x[0], velocity=64))
            self.sleep(NOTE_GAP / 2)
        return {"ok": True, "sent": {"notes": sum(x is not None for x in steps), "rests": sum(x is None for x in steps), "steps": sum(x[2] if x else 1 for x in steps)}}

    # ---- plug-ins and faders (Cubase 15 or newer). Everything here acts on the selected track
    def ask(self, op: str, **k):
        return self.b.request(op, root="selected", timeout=20, **k)

    def slots(self) -> list[dict]:
        """Slot 0 is the instrument, 1.. are the inserts. `plugin` is None when the slot is empty."""
        rows, n = [], 0
        for s in self.ask("da_plugin_slots", depth=5)["slots"]:
            kinds = [k.lower() for k in s.get("entry_kinds") or []]
            if "instrument" in kinds and "fx" not in kinds:
                if any(r["slot"] == 0 for r in rows):
                    continue
                rows.append({"slot": 0, "kind": "instrument", "id": s["id"]})
            elif kinds == ["fx"]:
                n += 1
                rows.append({"slot": n, "kind": "insert", "id": s["id"]})
        for r in rows:
            obj = self.plugin_object(r["id"])
            r.update(plugin=obj[1] if obj else None, object=obj[0] if obj else None)
        return rows

    def plugin_object(self, slot_id: int):
        """(object id, title) of the plug-in in a slot: the first object below the slot that has parameters."""
        level = [self.ask("da_tree", object_id=slot_id, depth=2, max_nodes=8)]
        while level:
            nxt = []
            for o in level:
                if not isinstance(o, dict):
                    continue
                if o.get("params") and o.get("id") != slot_id:
                    return o["id"], o.get("title")
                nxt += [x for v in o.values() if isinstance(v, list) for x in v]
            level = nxt
        return None

    def slot(self, n: int, loaded: bool = True) -> dict:
        r = next((s for s in self.slots() if s["slot"] == n), None)
        if r is None:
            raise LiveError(f"this track has no slot {n} (0 = instrument, 1.. = inserts)")
        if loaded and r["object"] is None:
            raise LiveError(f"slot {n} is empty")
        return r

    def parameters(self, obj: int, text: str | None = None, limit: int = 4096) -> dict:
        rows, off, count = [], 0, None
        while len(rows) < limit:
            p = self.ask("da_params", object_id=obj, filter=text, offset=off, limit=64)
            if count is not None and p.get("count") != count:
                raise LiveError("the plug-in changed while its parameters were read: repeat")
            count = p.get("count")
            page = p.get("params") or []
            rows += [{"index": x["tag"], "name": x.get("title") or "", "normalized": x.get("value"), "display": x.get("display")} for x in page]
            off += 64
            if len(page) < 64:
                break
        return {"count": count, "params": rows[:limit], "complete": not text and len(rows) <= limit and len(rows) == count}

    def plugin_params(self, job: dict) -> dict:
        self.select(job["track"])
        s = self.slot(job["slot"])
        return {"ok": True, "track": job["track"], "slot": s["slot"], "plugin": s["plugin"], **self.parameters(s["object"], job.get("filter"), job.get("limit") or 4096)}

    def plugin_set(self, job: dict) -> dict:
        """Set and read back. A value the plug-in does not take is reported, not hidden."""
        self.select(job["track"])
        s = self.slot(job["slot"])
        if job.get("plugin") and job["plugin"] != s["plugin"]:
            raise LiveError(f"slot {s['slot']} holds '{s['plugin']}', not '{job['plugin']}': nothing was set")
        now = {p["index"]: p for p in self.parameters(s["object"])["params"]}
        unknown = [v["index"] for v in job["values"] if v["index"] not in now]
        if unknown:
            raise LiveError(f"'{s['plugin']}' has no parameters {unknown}: nothing was set")
        out = []
        for v in job["values"]:
            self.ask("da_set", object_id=s["object"], tag=v["index"], **({"display": str(v["display"])} if v.get("display") is not None else {"value": float(v["normalized"])}))
            self.sleep(.12)
        self.sleep(.4)
        after = {p["index"]: p for p in self.parameters(s["object"])["params"]}
        for v in job["values"]:
            a, z = now[v["index"]], after.get(v["index"], {})
            want = v.get("normalized")
            hit = abs((z.get("normalized") if z.get("normalized") is not None else -1) - want) <= .005 if want is not None else z.get("normalized") != a["normalized"] or _num(z.get("display")) == _num(v["display"])
            out.append({"index": v["index"], "name": a["name"], "before": a["normalized"], "before_display": a["display"], "after": z.get("normalized"), "display": z.get("display"), "applied": bool(hit)})
        asked = {v["index"] for v in job["values"]}
        moved = [{"index": i, "name": p["name"], "display": p["display"]} for i, p in after.items() if i not in asked and i in now and abs((p["normalized"] or 0) - (now[i]["normalized"] or 0)) > .005]
        return {"ok": True, "track": job["track"], "slot": s["slot"], "plugin": s["plugin"], "results": out, "others_moved": moved[:20]}

    def search_plugins(self, slot_id: int, query: str, kind: str | None, limit: int) -> list[dict]:
        """Cubase's own list. The bridge looks for the query as one piece of text, so a query with the maker Acustica is asked under both names."""
        if not ACUSTICA.search(query):
            return self.ask("da_search_plugins", object_id=slot_id, query=query, kind=kind, limit=limit)["items"]
        words, found = ACUSTICA.sub(" ", query).lower().split(), {}
        for maker in ("acustica", "acqua"):
            for x in self.ask("da_search_plugins", object_id=slot_id, query=maker, kind=kind, limit=1000)["items"]:
                text = f"{x.get('name')} {x.get('vendor')} {x.get('sub_categories')}".lower()
                if all(w in text for w in words):
                    found.setdefault(x["uid"], x)
        return list(found.values())[:limit]

    def plugin_find(self, job: dict) -> dict:
        if job.get("track"):
            self.select(job["track"])
        kind = {"instrument": "instrument", "effect": "fx"}.get(job.get("kind") or "")
        slots = self.slots()
        s = next((x for x in slots if kind is None or (x["kind"] == "instrument") == (kind == "instrument")), None)
        if s is None:
            raise LiveError("the selected track has no such slot: name an instrument track (for effects any audio or instrument track)")
        return {"ok": True, "items": self.search_plugins(s["id"], job.get("query") or "", kind, job.get("limit") or 200)}

    def plugin_load(self, job: dict) -> dict:
        """Load by the exact uid. An occupied slot is only replaced when that was asked for."""
        self.select(job["track"])
        s = self.slot(job["slot"], loaded=False)
        if s["object"] is not None and not job.get("replace"):
            raise LiveError(f"slot {s['slot']} holds '{s['plugin']}': nothing was loaded (replace=true would remove it with its settings)")
        def made_by(x):
            want, has = job.get("vendor") or "", x.get("vendor") or ""
            return want.lower() in has.lower() or bool(ACUSTICA.search(want) and ACUSTICA.search(has))
        found = [x for x in self.ask("da_search_plugins", object_id=s["id"], query=job["name"], kind="instrument" if s["kind"] == "instrument" else "fx", limit=200)["items"]
                 if x["name"].lower() == job["name"].lower() and made_by(x)]
        if len(found) != 1:
            raise LiveError(f"{len(found)} plug-ins are named exactly '{job['name']}' in Cubase: use the name from plugin_scan" + (", and vendor" if len(found) > 1 else ""))
        r = self.ask("da_load_plugin", object_id=s["id"], uid=found[0]["uid"], dont_ask=True)
        end, now = self.now() + 45, None
        while self.now() < end:
            self.sleep(1)
            now = self.plugin_object(s["id"])
            if now and now != (s["object"], s["plugin"]):
                break
        return {"ok": True, "track": job["track"], "slot": s["slot"], "asked": found[0]["name"], "accepted": r.get("ok"), "before": s["plugin"], "plugin": now[1] if now else None}

    def chains(self, job: dict) -> dict:
        """Instrument, inserts and faders of the named tracks (all when none is named)."""
        names = self.names()
        want = job.get("tracks") or names
        missing = [n for n in want if n not in names]
        if missing:
            raise LiveError(f"no such tracks in Cubase: {missing}. Tracks: {names}")
        out, end = [], self.now() + 40  # the caller does not wait for ever: seen live with 32 tracks
        for n in want:
            if self.now() > end:
                out.append({"track": n, "problem": "not looked at, the time was up: ask for this track by name"})
                continue
            if names.count(n) != 1:
                out.append({"track": n, "problem": "several tracks have this name"})
                continue
            row = {"track": n, **self.strip(names.index(n))}
            try:
                self.select(n)
                row["slots"] = [{k: s[k] for k in ("slot", "kind", "plugin")} for s in self.slots() if s["plugin"] or s["kind"] == "instrument"]
            except Exception as e:  # noqa: BLE001 - a deleted track stays in the list of the bridge
                row["problem"] = str(e)
            out.append(row)
        return {"ok": True, "tracks": out}

    def strip(self, i: int) -> dict:
        return {"volume_db": _num(self.b.display(f"ch{i}.volume")), "volume": self.b.value(f"ch{i}.volume"), "pan": self.b.display(f"ch{i}.pan"),
                **{k: bool(self.b.value(f"ch{i}.{k}")) for k in ("mute", "solo")}}

    def faders(self, job: dict) -> dict:
        """Move faders to a level in dB, or by so many dB. The scale of the fader is learned from what Cubase shows."""
        if self.b.value("transport.play") or self.b.value("transport.record"):
            raise LiveError("Cubase is playing or recording: stop it first")
        names = self.names()
        bad = [m["track"] for m in job["moves"] if names.count(m["track"]) != 1]
        if bad:
            raise LiveError(f"not exactly one track of this name in Cubase: {bad}. Nothing was moved")
        out = []
        for m in job["moves"]:
            key = f"ch{names.index(m['track'])}.volume"
            was, was_db = self.b.value(key), _num(self.b.display(key))
            if was_db is None and m.get("db") is None:
                out.append({"track": m["track"], "applied": False, "problem": "the fader is at -oo: give db, not by_db"})
                continue
            want = m["db"] if m.get("db") is not None else was_db + m["by_db"]
            if not -90 <= want <= 6:
                out.append({"track": m["track"], "applied": False, "problem": f"{want:.1f} dB is outside -90..+6"})
                continue
            lo, hi, best = 0.0, 1.0, (999.0, was)
            for _ in range(16):
                mid = (lo + hi) / 2
                self.b.set_and_wait(key, mid)
                self.sleep(.1)
                d = _num(self.b.display(key))
                d = -200.0 if d is None else d
                best = min(best, (abs(d - want), mid))
                if best[0] <= .05:
                    break
                lo, hi = (mid, hi) if d < want else (lo, mid)
            self.b.set_and_wait(key, best[1])
            self.sleep(.3)
            now = _num(self.b.display(key))
            ok = now is not None and abs(now - want) <= .2
            if not ok:
                self.b.set_and_wait(key, was)
            out.append({"track": m["track"], "before_db": was_db, "wanted_db": round(want, 2), "after_db": now if ok else was_db, "applied": ok})
        return {"ok": True, "results": out}

    def on_tracks(self, job: dict) -> dict:
        """The plug-in and fader jobs; the track that was selected before is selected again."""
        names = self.names()
        chosen = self.selected(names)
        try:
            return {"slots": self.chains, "params": self.plugin_params, "set_params": self.plugin_set, "find_plugins": self.plugin_find, "load_plugin": self.plugin_load,
                    "faders": self.faders}[job["action"]](job)
        finally:
            if len(chosen) == 1 and self.selected(names) != chosen:
                self.b.set(f"ch{chosen[0]}.selected", 1.0)
                self.sleep(LAG)

    # ---- the desk
    def desk(self, job: dict) -> dict:
        return {"desk_state": self.desk_state, "play": self.play, "halt": self.halt, "meters": self.meters, "switches": self.switches, "commands": self.known_commands, "command": self.send_command}[job["action"]](job)

    def to_page(self, page: int) -> bool:
        """Mirror the tracks from page * bank_size on. False: there are none."""
        if getattr(self.b, "move_bank", None) is None:
            return page == 0
        if self.b.move_bank(page) < page:
            return False
        self.sleep(.3)
        self.b.refresh()
        return True

    def every_track(self) -> list[dict]:
        """All tracks of the project, also those behind the first bank. The last bank can overlap the one before: ids tell. Afterwards the first bank is mirrored again."""
        rows, seen = [], set()
        try:
            for page in range(16):
                if page and not self.to_page(page):
                    break
                here = [(c.get("bank_slot", i), c["name"]) for i, c in enumerate(self.b.bank_channels())]
                ids = {}
                if page or len(here) >= self.b.bank_size:
                    ids = {i: c.get("uid") or c.get("rid") for i, c in enumerate(self.b.request("runtime_ids")["channels"])}
                for slot, name in here:
                    uid = ids.get(slot)
                    if (ids and any(ids.values()) and not uid) or (uid and uid in seen):
                        continue
                    seen.add(uid)
                    rows.append({"name": name, "page": page, "slot": slot, **{k: bool(self.b.value(f"ch{slot}.{k}")) for k in ("mute", "solo", "rec")}})
                if len(here) < self.b.bank_size:
                    break
        finally:
            if rows and rows[-1]["page"] or len(rows) >= self.b.bank_size:
                self.to_page(0)
        return rows

    def desk_state(self, job: dict) -> dict:
        return {"ok": True, **self.state(), "tracks": [{k: r[k] for k in ("name", "mute", "solo", "rec")} for r in self.every_track()], "more_tracks_than_mirrored": False}

    def needs_bars(self):
        """Positions are written and read in the main time format. Both ways around it were tried in Cubase 16.0.5 and are wrong: "Exchange Time Formats" also turns the ruler and the grid of the project,
        and bars written into the second display are read as hours."""
        if parse_position(self.b.transport.get("cursor")) is None:
            raise LiveError(f"the main time format of the Cubase transport is {self.b.transport.get('cursor_format')}: set it to Bars+Beats (click the symbol beside the position in the transport), then repeat. Nothing was moved")

    def play(self, job: dict) -> dict:
        if self.b.value("transport.record"):
            raise LiveError("Cubase is recording: nothing was changed")
        a, z = job.get("from_bar"), job.get("to_bar")
        if a is not None:
            self.needs_bars()
            if self.b.value("transport.play"):
                self.halt({})
            if z is not None:
                self.locate("left", f"{a}.1.1.0")
                self.locate("right", f"{z}.1.1.0")
                self.b.set_and_wait("transport.cycle", 1.0)
            self.locate("cursor", f"{a}.1.1.0")
        self.b.set("transport.play", 1.0)
        self.wait(lambda: bool(self.b.value("transport.play")), 5, "playback has started")
        return {"ok": True, "playing": True, "from": f"bar {a}" if a else "cursor", "loop_to_bar": z, "cycle": bool(self.b.value("transport.cycle"))}

    def halt(self, job: dict) -> dict:
        if self.b.value("transport.record"):
            raise LiveError("Cubase is recording: stop it by hand")
        for _ in range(3):  # seen live: right after the start of a big project Cubase does the stop but answers late
            try:
                self.b.set("transport.stop", 1.0)
                self.sleep(.1)
                self.b.set("transport.stop", 0.0)
            except Exception as e:  # noqa: BLE001 - what counts is whether it stands still
                if type(e).__name__ != "CubaseError":
                    raise
                self.sleep(1)
            if self.b.wait_for(lambda: not self.b.value("transport.play"), 3):
                return {"ok": True, "playing": False, "cursor": self.b.transport.get("cursor")}
        raise LiveError("Cubase did not confirm: playback has stopped. Look at the transport")

    def meters(self, job: dict) -> dict:
        """The highest position of every meter while the passage plays, once per bank of tracks. Cycle and cursor are put back."""
        if self.b.value("transport.play") or self.b.value("transport.record"):
            raise LiveError("Cubase is playing or recording: stop it first")
        self.needs_bars()
        noted = self.tracks_with_notes(job) if self.mid else None
        rows, top, looks = self.every_track(), {}, []
        cycle = bool(self.b.value("transport.cycle"))

        def passage(page: int):
            self.play({"from_bar": job["from_bar"]})
            stuck, last, n = self.now(), None, 0
            while True:
                self.sleep(.12)
                for sid, v in self.b.request("meters")["slots"]:
                    m = re.fullmatch(r"ch(\d+)\.meter", self.b.key_of(sid) or "")  # not .meterpeak and .meterclip: they hold what sounded earlier
                    if m and isinstance(v, (int, float)):
                        top[page, int(m[1])] = max(top.get((page, int(m[1])), 0.0), float(v))
                n += 1
                at = parse_position(self.b.transport.get("cursor"))
                if at != last:
                    stuck, last = self.now(), at
                if at and tuple(at[:2]) >= (job["to_bar"], 1):
                    looks.append(n)
                    return
                if self.now() - stuck > 6 or not self.b.value("transport.play"):
                    raise LiveError(f"playback stopped before bar {job['to_bar']}")

        was = parse_position(self.b.transport.get("cursor"))
        try:
            if cycle:
                self.b.set_and_wait("transport.cycle", 0.0)
            for page in sorted({r["page"] for r in rows}):
                if page:
                    self.to_page(page)
                passage(page)
                self.halt({})
        finally:
            self.halt({})
            if max((r["page"] for r in rows), default=0):
                self.to_page(0)
            if was:
                self.locate("cursor", "{}.{}.{}.{}".format(*was))
            if cycle:
                self.b.set_and_wait("transport.cycle", 1.0)
        solo = [r["name"] for r in rows if r["solo"]]
        out = []
        for r in rows:
            v = top.get((r["page"], r["slot"]))
            row = {"track": r["name"], "highest": None if v is None else round(v, 4), "mute": r["mute"]}
            if noted is not None:
                row["notes_here"] = noted.get(r["name"], 0)
            out.append(row)
        dead = [r for r in out if r["highest"] is not None and r["highest"] < .001 and not r["mute"] and (not solo or r["track"] in solo)]
        res = {"ok": True, "solo": solo, "no_meter": [r["track"] for r in out if r["highest"] is None], "very_quiet": [r["track"] for r in out if .001 <= (r["highest"] or 0) < .02], "tracks": out, "readings": looks}
        if noted is None:
            return {**res, "silent": [r["track"] for r in dead]}
        return {**res, "silent_although_notes": [r["track"] for r in dead if r["notes_here"]], "silent_without_notes": [r["track"] for r in dead if not r["notes_here"]]}

    def tracks_with_notes(self, job: dict) -> dict:
        """Number of notes that sound in the passage, per track, out of the MIDI file that Cubase writes."""
        import mido
        data = self.read_midi()
        mf = mido.MidiFile(file=io.BytesIO(data), charset="latin-1")
        sigs, at = [[1, 0.0, 4.0, 4]], 0
        for m in mf.tracks[0]:
            at += m.time
            if m.type == "time_signature":
                b, last = at / mf.ticks_per_beat, sigs[-1]
                new = [last[0] + round((b - last[1]) / last[2]), b, m.numerator * 4 / m.denominator, m.denominator]
                sigs = [*(s for s in sigs if s[1] < b), new]
        self.sigs = sigs
        a, z = self.beat(f"{job['from_bar']}.1.1.0"), self.beat(f"{job['to_bar']}.1.1.0")
        return {n: sum(s < z - 1e-6 and s + d > a + 1e-6 for _, s, d, *_ in t["notes"]) for n, t in parse_tracks(data).items()}

    def switches(self, job: dict) -> dict:
        rows, out = self.every_track(), []
        for c in job["changes"]:
            n = sum(r["name"] == c["track"] for r in rows)
            if n != 1:
                raise LiveError(f"{n} tracks named '{c['track']}' in Cubase, exactly one is needed: nothing was changed. Tracks: {[r['name'] for r in rows]}")
        page = 0
        try:
            for c in job["changes"]:
                r, row = next(r for r in rows if r["name"] == c["track"]), {"track": c["track"]}
                if r["page"] != page:
                    page = r["page"]
                    self.to_page(page)
                if self.b.bank_channels()[r["slot"]]["name"] != c["track"]:
                    raise LiveError(f"the tracks moved while Nocturne was at work: '{c['track']}' was not changed")
                for k in ("mute", "solo", "rec"):
                    if k in c:
                        key, before = f"ch{r['slot']}.{k}", bool(self.b.value(f"ch{r['slot']}.{k}"))
                        if before != c[k]:
                            self.b.set(key, float(c[k]))
                            self.b.wait_for(lambda: bool(self.b.value(key)) == c[k], 4)
                        self.sleep(LAG)
                        row[k] = {"before": before, "now": bool(self.b.value(key)), "applied": bool(self.b.value(key)) == c[k]}
                out.append(row)
        finally:
            if page:
                self.to_page(0)
        return {"ok": True, "status": "STATE_VERIFIED" if all(v["applied"] for r in out for v in r.values() if isinstance(v, dict)) else "NOT_VERIFIED", "results": out}

    def known_commands(self, job: dict) -> dict:
        return {"ok": True, "commands": [list(k) for k in self.b.command_ids]}

    def send_command(self, job: dict) -> dict:
        if (job["category"], job["command"]) not in self.b.command_ids:
            raise LiveError(f"the bridge does not know '{job['category']} / {job['command']}': take the exact names from cubase_find_commands")
        if self.b.value("transport.record"):
            raise LiveError("Cubase is recording: nothing was sent")
        for _ in range(job["times"]):
            self.command(job["category"], job["command"], undo=False)
        return {"ok": True, "sent": f"{job['category']} / {job['command']}", "times": job["times"]}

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
            raise LiveError(f"'{name}' was changed in Cubase since Nocturne read it: run cubase_live_open again. {json.dumps(chk, ensure_ascii=False)}")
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
    if b.link.notes is None and job["action"] in ("apply", "steps"):
        raise LiveError("the loopMIDI port 'NeoCP Notes' is missing")
    if job["action"] == "steps":
        return live.enter_steps(job["steps"])
    if job["action"] in ("slots", "params", "set_params", "find_plugins", "load_plugin", "faders"):
        return live.on_tracks(job)
    if job["action"] in ("desk_state", "play", "halt", "meters", "switches", "commands", "command"):
        return live.desk(job)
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
