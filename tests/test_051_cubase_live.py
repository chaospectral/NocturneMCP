"""0.6.0: refining the project open in Cubase. FakeCubase behaves like Cubase 16.0.5 did in the live measurements."""
import copy
import json
from pathlib import Path

import mido
import pytest

from nocturne import cubase_live as cl, cubase_live_worker as w
from nocturne.config import Config
from nocturne.service_ext import NocturneServiceExt
from test_050_cubase_refine import BASS, LEAD, notes, song


class FakeCubase:
    """Tracks with parts [start, end, [(time, msg)]]; 4/4; late confirmation of record; one undo step per edit."""
    bank_size = 32

    def __init__(self, folder: Path, stem: str, bpm=80):
        self.t, self.folder, self.stem, self.spb = 0.0, folder, stem, 60 / bpm
        self.transport = {"tempo": bpm, "cursor": "1.1.1.0", "left": "1.1.1.0", "right": "1.1.1.0", "cursor_format": "Bars+Beats"}
        self.vals, self.sel, self.undo, self.rec_at, self.live = {}, 0, [], None, []
        self.link = self.notes = self
        self.drop_notes, self.wreck, self.log, self.stale = False, False, [], None
        self.write_mode, self.picked, self.bars = "nrpn", [], 400
        self.markers = None
        mf = mido.MidiFile(folder / f"{stem}.src.mid", charset="utf-8")
        self.head, self.tracks = mf.tracks[0], []
        for tr in mf.tracks[1:]:
            at, ev = 0, []
            for m in tr:
                at += m.time
                if not m.is_meta:
                    ev.append((at / 480, m.copy(time=0)))
            self.tracks.append({"name": tr.name, "parts": [[0.0, 256.0, ev]] if ev else []})
        self.vals["ch0.selected"] = 1.0

    # clock
    def now(self):
        return self.t

    def sleep(self, s):
        self.t += max(s, .0005)
        if self.rec_at is not None:
            self.transport["cursor"] = w.position(*self._bp(self._pos()))

    def _pos(self):
        return self.rec_from + max(0.0, self.t - self.rec_at - .37) / self.spb  # Cubase starts late

    @staticmethod
    def _bp(x):
        x = max(0.0, x)
        return int(x // 4) + 1, x % 4, 4

    @staticmethod
    def beat(s):
        a, b, c, d = w.parse_position(s)
        return (a - 1) * 4 + b - 1 + (c - 1) / 4 + d / 480

    def wait_for(self, pred, timeout=1.0):
        end = self.t + timeout
        while not pred():
            if self.t > end:
                return False
            self.sleep(.05)
        return True

    # bridge api
    def bank_channels(self):
        return [{"name": t["name"]} for t in self.tracks]

    def channel_title(self, p):
        return self.stale or self.tracks[self.sel]["name"]

    def value(self, k):
        return self.vals.get(k, 0.0)

    def set(self, k, v):
        if k.endswith(".selected") and self.vals.get(k) == v:
            return  # Cubase ignores a value the mirror already has
        self.vals[k] = v
        if k.endswith(".selected"):
            self.stale = None
        if k.endswith(".selected") and v:
            for i in range(len(self.tracks)):
                self.vals[f"ch{i}.selected"] = 0.0
            self.sel = int(k[2:].split(".")[0])
            self.vals[k] = 1.0
        elif k == "transport.record" and v and self.rec_at is None:
            if self.write_mode != "sysex":  # seen live: the address loses its high part, slot 2 becomes 258
                self.vals["ch0.mute"] = 1.0
            self.rec_at, self.rec_from, self.live = self.t, self.beat(self.transport["cursor"]), []
        elif k == "transport.stop" and v and self.rec_at is not None:
            end, self.rec_at = self._pos(), None
            self.push()
            for i, t in enumerate(self.tracks):
                if self.vals.get(f"ch{i}.rec"):
                    t["parts"].append([self.rec_from, end, list(self.live)])
            if self.wreck:
                self.tracks[2]["parts"][0][2] = self.tracks[2]["parts"][0][2][2:]

    def set_and_wait(self, k, v):
        self.set(k, v)

    def send(self, msg):
        if self.rec_at is not None and not self.drop_notes:
            self.live.append((round(self._pos() * 480) / 480, msg.copy(time=0)))

    def push(self):
        self.undo.append(copy.deepcopy(self.tracks))

    @staticmethod
    def split(p, x):
        """A note over the cut ends there and starts anew behind it."""
        a, z, on = [], [], {}
        for at, m in p[2]:
            if at < x or (abs(at - x) < 1e-9 and m.type == "note_off"):
                a.append((at, m))
                if m.type == "note_on":
                    on[m.channel, m.note] = m
                elif m.type == "note_off":
                    on.pop((m.channel, m.note), None)
            else:
                z.append((at, m))
        a += [(x, mido.Message("note_off", channel=c, note=n)) for c, n in on]
        return [[p[0], x, a], [x, p[1], [(x, m) for m in on.values()] + z]]

    def request(self, op, **a):
        if op == "time":
            end = self.bars * 4 - 1 / 480
            self.transport[a["locator"]] = a["value"] if self.beat(a["value"]) <= end else w.position(*self._bp(end))
            return
        cmd = a["command"]
        self.log.append(cmd)
        t = self.tracks[self.sel]
        cur = self.beat(self.transport["cursor"])
        lo, hi = self.beat(self.transport["left"]), self.beat(self.transport["right"])
        if cmd == "Select None":
            self.picked = []
        elif cmd == "Object Selection Tool: Normal Sizing":
            pass
        elif cmd == "Select All":
            self.picked = [p for x in self.tracks for p in x["parts"]]
        elif cmd == "Select All on Tracks":
            self.picked = list(t["parts"])
        elif cmd == "Select in Loop":  # on every track
            self.picked = [p for x in self.tracks for p in x["parts"] if p[0] < hi and p[1] > lo]
        elif cmd == "Locate Selection":
            self.transport["cursor"] = w.position(*self._bp(min(p[0] for p in self.picked)))
        elif cmd == "Locate Selection End":
            self.transport["cursor"] = w.position(*self._bp(max(p[1] for p in self.picked)))
        elif cmd == "Split Loop":  # on every track, whatever is selected
            self.push()
            for tr in self.tracks:
                for x in (lo, hi):
                    for p in [p for p in tr["parts"] if p[0] < x < p[1]]:
                        tr["parts"].remove(p)
                        tr["parts"] += self.split(p, x)
        elif cmd in ("Delete", "Cut"):
            assert self.picked, "nothing selected"
            self.push()
            if cmd == "Cut":
                self.clip = copy.deepcopy(self.picked)
            for tr in self.tracks:
                tr["parts"] = [p for p in tr["parts"] if not any(p is q for q in self.picked)]
            self.picked = []
        elif cmd == "Paste":
            self.push()
            d = cur - min(p[0] for p in self.clip)
            t["parts"] += [[p[0] + d, p[1] + d, [(x + d, m) for x, m in p[2]]] for p in copy.deepcopy(self.clip)]
        elif cmd == "Undo":
            if self.undo:
                self.tracks = self.undo.pop()
        elif cmd == "Duplicate Version":
            self.push()
        elif cmd == "Write MIDI File to Project Folder":
            f = self.folder / f"{self.stem}.mid"
            if not f.exists():
                self.write(f)
        else:
            raise AssertionError(cmd)

    def write(self, f):
        mf = mido.MidiFile(type=1, ticks_per_beat=480, charset="utf-8")
        mf.tracks.append(self.head)
        for i, t in enumerate(self.tracks):
            if self.vals.get(f"ch{i}.mute"):
                continue
            tr, last = mido.MidiTrack([mido.MetaMessage("track_name", name=t["name"])]), 0
            for x, m in sorted((e for p in t["parts"] for e in p[2]), key=lambda e: (e[0], e[1].type == "note_on")):
                tr.append(m.copy(time=round(x * 480) - last))
                last = round(x * 480)
            mf.tracks.append(tr)
        mf.save(f)


@pytest.fixture
def rig(tmp_path, monkeypatch):
    d = tmp_path / "My Song"
    d.mkdir()
    (d / "My Song.cpr").write_bytes(b"RIFF original")
    song(d / "My Song.src.mid", names=("Melody", "Bass", "Pad"))
    fake = FakeCubase(d, "My Song")
    svc = NocturneServiceExt(Config(home=str(tmp_path), workspace=str(tmp_path / "ws"), library_roots=[str(tmp_path)]))

    def worker(python, job, timeout):
        job = json.loads(json.dumps(job))
        live = w.Live(fake, job.get("folder", ""), job.get("stem", ""), fake.sleep, fake.now)
        try:
            if job["action"] == "status":
                return {"ok": True, **live.state()}
            out = {"ok": True, **live.state(), "midi": live.read_midi()} if job["action"] == "read" else live.apply(job)
        except w.LiveError as e:
            return {"ok": False, "problem": str(e)}
        Path(job["out"]).write_bytes(out.pop("midi"))
        return json.loads(json.dumps(out))
    monkeypatch.setattr(cl, "run_worker", worker)
    svc.fake, svc.cpr = fake, str(d / "My Song.cpr")
    return svc


def in_cubase(s, name):
    f = s.fake.folder / "check.mid"
    s.fake.write(f)
    return [(n[0], round(n[1], 2), round(n[2], 2)) for n in w.parse_tracks(f.read_bytes()).get(name, {"notes": []})["notes"]]


def test_open_reads_the_live_project_and_leaves_no_file(rig):
    mine = rig.fake.folder / "My Song.mid"
    mine.write_bytes(b"the user's own file")
    rig.fake.vals["ch2.mute"] = 1.0
    r = rig.cubase_live_open(rig.cpr)
    assert notes(rig, "Melody") == LEAD and r["muted_tracks_not_read"] == ["Pad"]
    assert [b.name for b in rig.project.blocks] == ["Intro", "Тема"]
    assert mine.read_bytes() == b"the user's own file" and not list(rig.fake.folder.glob("*keep*"))


def test_plan_first_then_only_the_changed_bars(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 4, "velocity": 90}, {"pitch": 43, "start": 12, "duration": 3.5, "velocity": 70}], start=8, end=16)
    plan = rig.cubase_live_apply()
    assert plan["plan"][0]["bars"] == [[3, 4]] and "written" not in plan and in_cubase(rig, "Bass") == BASS  # nothing without confirm
    others = in_cubase(rig, "Melody"), in_cubase(rig, "Pad")
    r = rig.cubase_live_apply(confirm=True)
    assert r["written"][0]["ok"] and r["level"] == "CUBASE_IMPORT_VERIFIED", r
    assert in_cubase(rig, "Bass") == [(38, 0, 4), (36, 4, 4), (41, 8, 4), (43, 12, 3.5), (34, 16, 8), (38, 24, 8)]
    assert (in_cubase(rig, "Melody"), in_cubase(rig, "Pad")) == others
    assert "Duplicate Version" in rig.fake.log
    assert Path(rig.cpr).read_bytes() == b"RIFF original"
    assert not rig.cubase_list_changes()["changed"] and not rig.cubase_live_apply()["plan"]


def test_controllers_travel_too(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Melody", [{"pitch": 60, "start": 0, "duration": 1, "channel": 2}], start=0, end=4)
    r = rig.cubase_live_apply(confirm=True)
    assert r["written"][0]["check"]["controllers_ok"], r
    got = w.parse_tracks((lambda f: (rig.fake.write(f), f.read_bytes())[1])(rig.fake.folder / "c.mid"))["Melody"]
    assert [(round(c[0], 1), c[2], c[3], c[4]) for c in got["ctl"]] == [(0, 1, 20, 2), (8, 1, 90, 2)] and {n[4] for n in got["notes"]} == {2}


def test_new_track_needs_a_track_in_cubase(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Choir", [{"pitch": 65, "start": 16, "duration": 8, "velocity": 90}], create=True, role="choir")
    assert rig.cubase_live_apply()["plan"][0]["new_in_cubase"]
    with pytest.raises(RuntimeError, match="Add an instrument or MIDI track"):
        rig.cubase_live_apply(confirm=True)
    rig.fake.tracks.append({"name": "Choir", "parts": []})
    assert rig.cubase_live_apply(confirm=True)["written"][0]["ok"] and in_cubase(rig, "Choir") == [(65, 16, 8)]


@pytest.mark.parametrize("fault", ["drop_notes", "wreck"])
def test_a_failed_write_is_undone(rig, fault):
    rig.cubase_live_open(rig.cpr)
    rig.fake.push()  # the user's own last edit must stay
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    before = {n: in_cubase(rig, n) for n in ("Melody", "Bass", "Pad")}
    setattr(rig.fake, fault, True)
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert not r["ok"] and r["rolled_back"], r
    assert {n: in_cubase(rig, n) for n in before} == before and len(rig.fake.undo) >= 1  # never into the user's own steps
    assert rig.cubase_list_changes()["changed"]  # still to be written


def test_stale_selection_cannot_send_notes_to_another_track(rig):
    """Seen live: after an undo Cubase had Pad selected while the bridge still reported Bass."""
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    f = rig.fake
    f.sel, f.stale = 2, "Bass"
    f.vals.update({"ch0.selected": 0.0, "ch1.selected": 1.0, "ch2.selected": 0.0})
    before = in_cubase(rig, "Pad")
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert r["ok"] and in_cubase(rig, "Pad") == before and (41, 8, 8) in in_cubase(rig, "Bass"), r


def test_nothing_is_played_while_another_track_is_armed(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    real = rig.fake.set

    def stubborn(k, v):
        real(k, 1.0 if k == "ch2.rec" else v)
    rig.fake.set = stubborn
    rig.fake.vals["ch2.rec"] = 1.0
    before = in_cubase(rig, "Pad")
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert not r["ok"] and "armed" in r["problem"] and r["rolled_back"] and in_cubase(rig, "Pad") == before


def test_edits_made_in_cubase_meanwhile_are_not_overwritten(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    ev = rig.fake.tracks[1]["parts"][0][2]
    ev[0] = (ev[0][0], ev[0][1].copy(note=50))
    ev[1] = (ev[1][0], ev[1][1].copy(note=50))
    with pytest.raises(RuntimeError, match="changed in Cubase"):
        rig.cubase_live_apply(confirm=True)
    assert "Delete" not in rig.fake.log


def test_muted_playing_and_armed(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    rig.fake.vals["transport.play"] = 1.0
    with pytest.raises(RuntimeError, match="stop it first"):
        rig.cubase_live_apply(confirm=True)
    rig.fake.vals["transport.play"] = 0.0
    rig.fake.vals["ch1.mute"] = 1.0
    with pytest.raises(RuntimeError, match="muted"):
        rig.cubase_live_apply(confirm=True)
    rig.fake.vals.update({"ch1.mute": 0.0, "ch0.rec": 1.0})  # an armed track would record too
    before = in_cubase(rig, "Melody")
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert r["ok"] and "mixer_changed" not in r and rig.fake.vals["ch0.rec"] == 1.0 and in_cubase(rig, "Melody") == before


def test_held_notes_widen_the_range(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 30, "start": 20, "duration": 1}], start=20, end=21, mode="merge")
    assert rig.cubase_live_apply()["plan"][0]["bars"] == [[5, 6]]  # the bass note 16..24 is never cut


def test_second_open_takes_over_cubase_edits(rig):
    pid = rig.cubase_live_open(rig.cpr)["project_id"]
    rig.fake.tracks[0]["parts"][0][2].append((30.5, mido.Message("note_on", note=90, velocity=99, channel=2)))
    rig.fake.tracks[0]["parts"][0][2].append((31.0, mido.Message("note_off", note=90, channel=2)))
    r = rig.cubase_live_open(rig.cpr)
    assert rig.project.id == pid and r["updated_from_cubase"][0]["track"] == "Melody" and (90, 30.5, .5) in notes(rig, "Melody")


def test_neighbour_tracks_with_held_notes_stay_whole(rig):
    """Split Loop, used before, cut the held notes of all other tracks at the edges."""
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Melody", [{"pitch": 60, "start": 20, "duration": 1, "channel": 2}], start=20, end=24)
    before = in_cubase(rig, "Bass")
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert r["ok"] and in_cubase(rig, "Bass") == before and (34, 16, 8) in before, r
    assert not rig.fake.vals.get("ch0.mute")
    assert all(len(x["parts"]) == 1 for i, x in enumerate(rig.fake.tracks) if i)  # other parts are not even cut


def test_take_start_keeps_the_first_events():
    ev = [["cc", 0, 74, 49, 0], ["note", 0, 60, 90, 0, 1], ["note", 1, 60, 90, 0, 1], ["note", 2, 62, 90, 0, 1]]
    take = {"notes": [(60, 100.502, 1, 90, 0), (60, 101.506, 1, 90, 0), (62, 102.506, 1, 90, 0)], "ctl": [(100.5, "cc", 74, 49, 0)]}
    assert 100.49 < 100 + w.take_start(ev, take, 100) <= 100.5
    with pytest.raises(w.LiveError, match="1 notes instead of 3"):
        w.take_start(ev, {**take, "notes": take["notes"][:1]}, 100)


def test_no_room_behind_the_music_is_explained(rig):
    rig.cubase_live_open(rig.cpr)
    rig.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    before, rig.fake.bars = in_cubase(rig, "Bass"), 100
    r = rig.cubase_live_apply(confirm=True)["written"][0]
    assert not r["ok"] and "Project Setup" in r["problem"] and r["rolled_back"] and in_cubase(rig, "Bass") == before


def test_controllers_are_compared_as_curves():
    rg = [{"start": 4, "end": 8}]
    want = [(0, "cc", 1, 10, 0), (4, "cc", 1, 60, 0), (6, "cc", 1, 40, 0)]
    smooth = [(0, "cc", 1, 10, 0), (4.002, "cc", 1, 60, 0), (5, "cc", 1, 49, 0), (6.002, "cc", 1, 38, 0)]
    r = w.compare_controllers(want, smooth, want[:1], rg)
    assert r["controllers_ok"] and r["controllers_max_deviation"] == 2
    assert not w.compare_controllers(want, smooth[:2], want[:1], rg)["controllers_ok"]
    assert not w.compare_controllers(want, smooth[1:], want[:1], rg)["controllers_elsewhere_untouched"]


def test_positions():
    assert w.position(3, 0) == "3.1.1.0" and w.position(1, 2.75 + 7 / 480) == "1.3.4.7" and w.position(2, 1.5, 8) == "2.4.1.0"
    assert w.parse_position("18. 1. 1. 44") == (18, 1, 1, 44) and w.parse_position("0:01:30.000") is None


def test_missing_bridge_is_explained(tmp_path):
    with pytest.raises(RuntimeError, match="not installed.*loopMIDI"):
        cl.run_worker(str(tmp_path / "no.exe"), {"action": "status"}, 5)
