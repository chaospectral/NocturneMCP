"""1.8.0: the open project as a desk (on the model of Cubase), loudness of platforms, taste."""
import json

import numpy as np
import pytest
import soundfile as sf

from nocturne import cubase_live as cl, cubase_live_worker as w
from nocturne.config import Config
from nocturne.service_ext import NocturneServiceExt
from test_051_cubase_live import rig  # noqa: F401 - fixture
from test_100_cubase_ops import FakeStudio

KNOWN = [("Edit", "Undo"), ("Edit", "Redo"), ("Edit", "Delete"), ("File", "Save"), ("File", "Save New Version"), ("File", "Quit"), ("Transport", "Record"), ("Project", "Remove Empty Tracks")]


class Desk(FakeStudio):
    """Playback moves the cursor; every track has a meter that rises where it sounds."""
    command_ids = {k: i for i, k in enumerate(KNOWN)}
    sounding, halts_at, deaf_mute, late, offset, faint = (0, 1), None, False, 0, 0, ()

    def set(self, k, v):
        if k.endswith(".mute") and self.deaf_mute:
            return
        super().set(k, v)
        if k == "transport.play" and v:
            self.play_t, self.play_from = self.t, self.beat(self.transport["cursor"])
        if k == "transport.stop" and v:
            self.vals["transport.play"] = 0.0
            if self.late:
                self.late -= 1
                raise type("CubaseError", (RuntimeError,), {})("timeout waiting for Cubase (set)")

    # a bank of three out of all tracks: the mixer is kept per track, ch0.. are a window on it
    def paged(self, size):
        self.bank_size, self.mix = size, {}

    def move_bank(self, pages):
        last = max(0, -(-len(self.tracks) // self.bank_size) - 1)
        self.shift(min(pages, last) * self.bank_size)
        return min(pages, last)

    def refresh(self):
        pass

    def shift(self, to):
        if not hasattr(self, "mix"):
            return
        for i in range(self.bank_size):
            for k in ("mute", "solo", "rec"):
                self.mix[self.offset + i, k] = self.vals.get(f"ch{i}.{k}", 0.0)
                self.vals[f"ch{i}.{k}"] = self.mix.get((to + i, k), 0.0)
        self.offset = to

    def bank_channels(self):
        return [{"bank_slot": i, "name": t["name"]} for i, t in enumerate(self.tracks[self.offset:self.offset + self.bank_size])]

    def sleep(self, s):
        super().sleep(s)
        if self.vals.get("transport.play"):
            at = self.play_from + (self.t - self.play_t) / self.spb
            if self.halts_at and at > self.halts_at:
                self.vals["transport.play"] = 0.0
            self.transport["cursor"] = w.position(*self._bp(at))

    def key_of(self, sid):
        return f"ch{sid}.meter" if sid < 50 else "io0.meter" if sid == 50 else f"ch{sid - 60}.meterpeak"

    def request(self, op, **a):
        if op == "meters":
            on = self.vals.get("transport.play")
            n = len(self.bank_channels())
            return {"slots": [[i, 0.0 if not on else .6 if i + self.offset in self.sounding else .01 if i + self.offset in self.faint else 0.0] for i in range(n)] + [[50, .7]] + [[60 + i, .9] for i in range(n)]}
        if op == "runtime_ids":
            return {"channels": [{"uid": f"u{self.offset + i}"} for i in range(len(self.bank_channels()))]}
        if op == "cmd" and (a["category"], a["command"]) in KNOWN:
            self.log.append(a["command"])
            return None
        return super().request(op, **a)


@pytest.fixture
def desk(rig, monkeypatch):  # noqa: F811
    rig.fake.__class__ = Desk
    rig.fake.equip()
    before = cl.run_worker

    def worker(python, job, timeout):
        if job["action"] in ("status", "read", "apply"):
            return before(python, job, timeout)
        live, job = w.Live(rig.fake, job.get("folder", ""), job.get("stem", ""), rig.fake.sleep, rig.fake.now), json.loads(json.dumps(job))
        try:
            return json.loads(json.dumps((live.on_tracks if job["action"] == "slots" else live.desk)(job)))
        except w.LiveError as e:
            return {"ok": False, "problem": str(e)}
    monkeypatch.setattr(cl, "run_worker", worker)
    return rig


def test_play_and_stop(desk):
    s, v = desk, desk.fake.vals
    assert s.cubase_play(5)["playing"] and s.fake.beat(s.fake.transport["cursor"]) >= 16 and not v.get("transport.cycle")
    assert not s.cubase_stop()["playing"] and not v["transport.play"]
    s.cubase_play(3, 7, loop=True)
    assert v["transport.cycle"] and s.fake.transport["left"].startswith("3.") and s.fake.transport["right"].startswith("7.")
    s.cubase_stop()
    v["transport.record"] = 1.0
    for f in (s.cubase_play, s.cubase_stop):
        with pytest.raises(RuntimeError, match="recording"):
            f()
    for kw in (dict(from_bar=0), dict(from_bar=4, to_bar=4), dict(loop=True), dict(section="x", from_bar=2)):
        with pytest.raises(ValueError):
            s.cubase_play(**kw)


def test_a_section_is_played_by_name(desk):
    desk.composition_generate(bars=16, sections=[{"name": "One", "function": "intro", "bars": 6}, {"name": "Two", "function": "climax", "bars": 10}])
    desk.cubase_play(section="Two", loop=True)
    assert desk.fake.transport["left"].startswith("7.") and desk.fake.transport["right"].startswith("17.")


def test_the_silent_track_is_found(desk):
    s, f = desk, desk.fake
    f.vals["transport.cycle"], f.transport["cursor"] = 1.0, "9.1.1.0"
    r = s.cubase_check_sounding(2, 5)
    assert r["silent"] == ["Pad"] and r["readings"][0] > 10 and [t["highest"] for t in r["tracks"]] == [.6, .6, 0]
    assert f.transport["cursor"] == "9.1.1.0" and f.vals["transport.cycle"] and not f.vals["transport.play"]
    f.vals["ch2.mute"] = 1.0
    assert not s.cubase_check_sounding(2, 5)["silent"]
    f.vals["ch2.mute"], f.vals["ch0.solo"] = 0.0, 1.0
    assert s.cubase_check_sounding(2, 5)["silent"] == []  # silent because another one is on solo
    f.halts_at = 6
    with pytest.raises(RuntimeError, match="stopped before"):
        s.cubase_check_sounding(2, 9)
    assert f.vals["transport.cycle"] and f.transport["cursor"] == "9.1.1.0"
    for kw in (dict(), dict(from_bar=1, to_bar=80)):
        with pytest.raises(ValueError):
            s.cubase_check_sounding(**kw)


def test_silent_with_and_without_notes(desk):
    f = desk.fake
    f.sounding = ()
    f.tracks[2]["parts"] = []
    r = desk.cubase_check_sounding(1, 3, project_path=desk.cpr)
    assert r["silent_although_notes"] == ["Melody", "Bass"] and r["silent_without_notes"] == ["Pad"]
    f.sounding, f.faint = (0,), (1,)
    r = desk.cubase_check_sounding(1, 3, project_path=desk.cpr)
    assert r["very_quiet"] == ["Bass"] and not r["silent_although_notes"]  # seen live: quiet drums and effect busses are no silence


def test_a_slow_and_locked_midi_file(desk, monkeypatch):
    """Seen live on a big project: the file came after more than 7 s, and Cubase still held the one of the attempt before."""
    import os
    f, real, wait = desk.fake, os.rename, []
    mine = f.folder / f"{f.stem}.mid"
    mine.write_bytes(b"of the user")

    def rename(a, b):
        wait.append(f.t)
        if len(wait) < 4:
            raise PermissionError(32, "busy")
        real(a, b)
    monkeypatch.setattr(w.os, "rename", rename)
    slow, write = [], f.write

    def later(path):
        slow.append(f.t)
        if len(slow) > 1:
            write(path)
    f.write = later
    assert desk.cubase_check_sounding(1, 3, project_path=desk.cpr)["silent_although_notes"] == ["Pad"]
    assert mine.read_bytes() == b"of the user" and len(wait) >= 5


def test_the_mixer_check_ends_in_time(desk):
    real = desk.fake.sleep
    desk.fake.sleep = lambda s: real(s + 12)
    r = desk.cubase_check_before_export(mixer=True)
    assert r["mixer_not_looked_at"]


def test_seconds_in_the_transport(desk):
    """Seen live: exchanging the formats turns ruler and grid too, and bars written into the second display are read as hours. So it is said and nothing is touched."""
    f = desk.fake
    f.transport.update(cursor="0:00:12.000", cursor_format="Seconds")
    before = dict(f.transport)
    for call in (lambda: desk.cubase_play(3, 7, loop=True), lambda: desk.cubase_check_sounding(2, 4)):
        with pytest.raises(RuntimeError, match="Seconds: set it to Bars.Beats"):
            call()
    assert f.transport == before and not f.log and not f.vals.get("transport.cycle") and not f.vals.get("transport.play")


def test_a_late_answer_to_the_stop(desk):
    desk.cubase_play(2)
    desk.fake.late = 1
    assert not desk.cubase_stop()["playing"]


def test_more_tracks_than_a_bank(desk):
    f = desk.fake
    f.tracks += [{"name": n, "parts": []} for n in ("Choir", "Bell", "Sub", "Room")]
    f.racks += [f.racks[0]] * 4
    f.paged(3)
    f.sounding = (0, 1, 2, 4)
    r = desk.cubase_check_sounding(2, 4)
    assert len(r["tracks"]) == 7 and r["silent"] == ["Choir", "Sub", "Room"] and len(r["readings"]) == 3 and f.offset == 0
    assert desk.cubase_set_switches([{"track": "Bell", "mute": True}, {"track": "Bass", "solo": True}], confirm=True)["status"] == "STATE_VERIFIED"
    assert f.mix[4, "mute"] and f.vals["ch1.solo"] and not f.vals.get("ch1.mute") and f.offset == 0
    c = desk.cubase_check_before_export()
    assert c["tracks"] == 7 and any(x.get("tracks") == ["Bell"] for x in c["look_at"]) and c["stop"][0]["tracks"] == ["Bass"]


def test_switches(desk):
    s, v = desk, desk.fake.vals
    c = [{"track": "Bass", "mute": True}, {"track": "Pad", "solo": True}]
    r = s.cubase_set_switches(c)
    assert r["status"] == "PLAN_ONLY" and r["plan"][0]["now"] == {"mute": False} and not v.get("ch1.mute")
    r = s.cubase_set_switches(c, confirm=True)
    assert r["status"] == "STATE_VERIFIED" and v["ch1.mute"] and v["ch2.solo"]
    with pytest.raises(RuntimeError, match="nothing was changed"):
        s.cubase_set_switches([{"track": "Bass", "mute": False}, {"track": "None", "mute": True}], confirm=True)
    assert v["ch1.mute"]
    desk.fake.deaf_mute = True
    assert s.cubase_set_switches([{"track": "Bass", "mute": False}], confirm=True)["status"] == "NOT_VERIFIED"
    for bad in ([], [{"track": "Bass"}], [{"track": "Bass", "mute": 1}], [{"mute": True}], [{"track": "Bass", "volume": True}]):
        with pytest.raises(ValueError):
            s.cubase_set_switches(bad)


def test_before_the_export(desk):
    s, f = desk, desk.fake
    assert s.cubase_check_before_export() | {"not_visible": 0} == {"ready": True, "stop": [], "look_at": [], "tracks": 3, "not_visible": 0}
    f.vals.update({"ch0.solo": 1.0, "ch1.mute": 1.0, "ch2.rec": 1.0, "transport.cycle": 1.0, "ch2.volume": .9})
    f.racks[2][0] = None
    r = s.cubase_check_before_export(mixer=True)
    text = json.dumps(r["look_at"])
    assert not r["ready"] and r["stop"][0]["tracks"] == ["Melody"]
    assert all(x in text for x in ("muted", "armed", "cycle", "no instrument", "fader stands at +"))
    f.tracks[1]["name"] = "Pad"
    assert "several tracks" in json.dumps(s.cubase_check_before_export())


def test_commands(desk):
    s = desk
    r = s.cubase_find_commands("edit")
    assert {(c["command"], c["allowed"]) for c in r["commands"]} == {("Undo", True), ("Redo", True), ("Delete", False)}
    assert s.cubase_send_command("Edit", "Undo")["status"] == "PLAN_ONLY" and "Undo" not in s.fake.log
    assert s.cubase_send_command("Edit", "Undo", 2, confirm=True)["status"] == "SENT_NOT_PROVED" and s.fake.log[-2:] == ["Undo", "Undo"]
    for c in (("Edit", "Delete"), ("File", "Quit"), ("File", "Open"), ("Transport", "Record"), ("Project", "Remove Empty Tracks"), ("Audio", "Render in Place")):
        with pytest.raises(ValueError, match="by hand"):
            s.cubase_send_command(*c, confirm=True)
    with pytest.raises(RuntimeError, match="does not know"):
        s.cubase_send_command("Edit", "Undoo", confirm=True)
    s.fake.vals["transport.record"] = 1.0
    with pytest.raises(RuntimeError, match="recording"):
        s.cubase_send_command("File", "Save", confirm=True)


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


def master(svc, monkeypatch, lufs, peak):
    monkeypatch.setattr(svc, "mastering_analyze", lambda path: {"integrated_lufs": lufs, "true_peak_dbtp": peak, "lra_lu": 9})
    return svc.mastering_check_platform("x.wav")["platforms"]


def test_platforms(svc, monkeypatch):
    p = master(svc, monkeypatch, -20, -5)
    assert p["spotify"]["played_at_lufs"] == -16  # the example that Spotify gives itself
    assert p["tidal"]["played_at_lufs"] is None
    p = master(svc, monkeypatch, -9, -.2)
    assert p["spotify"]["played_at_lufs"] == -14 and "-2" in p["spotify"]["hints"][0] and "1.8 dB" in p["spotify"]["hints"][0] and "7.0 dB" in p["apple_music"]["hints"][1]
    assert master(svc, monkeypatch, -14, -1.5)["spotify"]["hints"] == ["fits"]
    with pytest.raises(ValueError):
        svc.mastering_check_platform("x.wav", "myspace")
    with pytest.raises(ValueError):
        master(svc, monkeypatch, -90, -80)


def test_platforms_on_a_real_file(svc):
    f = svc.cfg.ws / "audio" / "m.wav"
    sf.write(f, np.random.default_rng(1).normal(0, .1, (48000 * 6, 2)), 48000)
    r = svc.mastering_check_platform(str(f), "spotify")
    assert -25 < r["integrated_lufs"] < -10 and list(r["platforms"]) == ["spotify"]


def test_taste(svc):
    from nocturne.compose import variety
    r = svc.composition_explore(style="dungeon_synth", bars=16, count=2, pool=3)
    a, b = (d["variant_id"] for d in r["drafts"])
    svc.composition_rate(1, "слишком весело", a)
    assert svc.composition_rate(5, "холодно", b)["judged_so_far"] == 2
    t = svc.composition_taste()
    assert t["liked"]["judgements"][0]["why"] == "холодно" and t["disliked"]["pieces"] == 1 and t["liked"]["boldness"] == .7 and "too few" in t["note"]
    svc.composition_choose(a)
    svc.composition_rate(3)
    assert svc.composition_taste()["between"] == 1 and not svc.composition_taste()["disliked"]["pieces"]  # the same piece judged again
    svc.composition_rate(1)
    assert variety.distance(variety.features(svc.project), svc._disliked()[0]) < .01
    for kw in (dict(rating=0), dict(rating=3, why="password: x"), dict(rating=3, variant_id=9999)):
        with pytest.raises((ValueError, KeyError)):
            svc.composition_rate(**kw)
