"""Plug-ins, faders and automation through the bridge. FakeStudio adds the slots and faders of Cubase to FakeCubase."""
import json
import math

import pytest

from nocturne import cubase_live as cl, cubase_live_worker as w
from nocturne.ir.model import AutomationLane, AutoPoint
from test_051_cubase_live import FakeCubase, rig  # noqa: F401 - fixture

LIBRARY = [{"name": "Padshop", "vendor": "Steinberg", "uid": "A1", "sub_categories": "Instrument|Synth", "kind": "instrument"},
           {"name": "Taupe", "vendor": "Acqua", "uid": "B1", "sub_categories": "Fx|EQ", "kind": "fx"},
           {"name": "Taupe Gate", "vendor": "Acustica", "uid": "B2", "sub_categories": "Fx|Dynamics", "kind": "fx"},
           {"name": "Same", "vendor": "One", "uid": "C1", "sub_categories": "Fx", "kind": "fx"},
           {"name": "Same", "vendor": "Two", "uid": "C2", "sub_categories": "Fx", "kind": "fx"}]


def plug(name, n=3):
    return {"title": name, "params": [{"tag": 100 + i, "title": ["Filter Cutoff", "Attack", "Locked"][i] if i < 3 else f"P{i}", "value": .5} for i in range(n)]}


class FakeStudio(FakeCubase):
    """Per track: slot 0 instrument, 1 and 2 inserts. The tree shows the object with parameters below the slot, as Cubase does."""

    def equip(self):
        self.racks = [{0: plug("Padshop", 130), 1: None, 2: None} for _ in self.tracks]
        self.sets = 0
        for i in range(len(self.tracks)):
            self.vals[f"ch{i}.volume"] = .75
        self.deaf, self.wrong = False, None

    def display(self, k):
        v = self.vals.get(k, 0.0)
        if k.endswith(".volume"):
            return "-oo" if v < .01 else f"{40 * math.log10(v / .75):.2f}"
        return "C"

    @staticmethod
    def shown(p):
        return {**p, "display": f"{p['value'] * 1000:.0f} Hz"}

    def request(self, op, **a):
        if not op.startswith("da_"):
            return super().request(op, **a)
        assert a["root"] == "selected"
        rack = self.racks[self.sel]
        sid = a.get("object_id")
        if op == "da_plugin_slots":
            return {"slots": [{"id": 10 * k, "entry_kinds": ["Instrument"] if k == 0 else ["Fx"]} for k in rack]}
        if op == "da_tree":
            p = rack[sid // 10]
            return {"id": sid, "title": "slot", "children": [{"id": sid + 1, "title": "box", "children": [{"id": sid + 2, "title": p["title"], "params": len(p["params"])}]}] if p else []}
        if op == "da_params":
            ps = [self.shown(p) for p in rack[sid // 10]["params"] if not a.get("filter") or a["filter"].lower() in p["title"].lower()]
            return {"count": len(ps), "params": ps[a["offset"]:a["offset"] + a["limit"]]}
        if op == "da_set":
            self.sets += 1
            p = next(p for p in rack[sid // 10]["params"] if p["tag"] == a["tag"])
            if p["title"] != "Locked":
                p["value"] = a["value"] if "value" in a else float(a["display"].split()[0]) / 1000
            return {}
        if op == "da_search_plugins":
            q = a["query"].lower()
            return {"items": [x for x in LIBRARY if q in f"{x['name']} {x['vendor']} {x['sub_categories']}".lower() and (a["kind"] is None or x["kind"] == a["kind"])]}
        if op == "da_load_plugin":
            if not self.deaf:
                rack[sid // 10] = plug(next(x["name"] for x in LIBRARY if x["uid"] == a["uid"]))
            return {"ok": True}
        raise AssertionError(op)


@pytest.fixture
def studio(rig, monkeypatch):  # noqa: F811
    rig.fake.__class__ = FakeStudio
    rig.fake.equip()
    before = cl.run_worker

    def worker(python, job, timeout):
        if job["action"] in ("status", "read", "apply"):
            return before(python, job, timeout)
        try:
            return json.loads(json.dumps(w.Live(rig.fake, "", "", rig.fake.sleep, rig.fake.now).on_tracks(json.loads(json.dumps(job)))))
        except w.LiveError as e:
            return {"ok": False, "problem": str(e)}
    monkeypatch.setattr(cl, "run_worker", worker)
    return rig


def test_scan_slots_and_parameters(studio):
    s = studio
    assert [x["name"] for x in s.plugin_scan("acustica", "effect", "Bass")["plugins"]] == ["Taupe Gate", "Taupe"]
    s.fake.set("ch2.selected", 1.0)
    r = s.plugin_slots()["tracks"]
    assert [t["track"] for t in r] == ["Melody", "Bass", "Pad"] and r[1]["slots"] == [{"slot": 0, "kind": "instrument", "plugin": "Padshop"}] and r[0]["volume_db"] == 0
    assert s.fake.sel == 2  # the user's selection is back
    p = s.plugin_get_parameters("Bass")
    assert p["complete"] and len(p["params"]) == 130 and len({x["index"] for x in p["params"]}) == 130  # more than one page
    assert [x["name"] for x in s.plugin_get_parameters("Bass", text="cutoff")["params"]] == ["Filter Cutoff"]
    with pytest.raises(RuntimeError, match="slot 1 is empty"):
        s.plugin_get_parameters("Bass", 1)
    with pytest.raises(RuntimeError, match="no such tracks"):
        s.plugin_slots(["Nope"])


def test_acustica_has_two_vendor_names(studio):
    s = studio

    def names(q, kind=None, **k):
        return sorted(x["name"] for x in s.plugin_scan(q, kind, "Bass", **k)["plugins"])
    for q in ("acustica", "Acustica Audio", "ACQUA"):
        assert names(q) == ["Taupe", "Taupe Gate"]
    assert names("acustica eq") == names("eq acustica audio", "effect") == ["Taupe"]
    assert names("acustica synth") == names("acustica", "instrument") == [] and names("steinberg") == ["Padshop"]
    assert s.plugin_scan("acustica", None, "Bass", limit=1)["limit_reached"] and len(names("acustica", limit=1)) == 1
    assert s.plugin_load("Bass", "Taupe", vendor="Acustica Audio", confirm=True)["plugin"] == "Taupe"
    with pytest.raises(RuntimeError, match="0 plug-ins"):
        s.plugin_load("Pad", "Taupe", vendor="Steinberg", confirm=True)


def test_load_needs_a_yes_a_free_slot_and_one_exact_name(studio):
    s = studio
    assert s.plugin_load("Bass", "Taupe")["status"] == "PLAN_ONLY" and s.fake.racks[1][1] is None
    r = s.plugin_load("Bass", "Taupe", confirm=True)
    assert r["status"] == "STATE_VERIFIED" and r["plugin"] == "Taupe" and s.fake.racks[0][1] is None
    with pytest.raises(RuntimeError, match="holds 'Taupe'"):
        s.plugin_load("Bass", "Taupe Gate", confirm=True)
    assert s.plugin_load("Bass", "Taupe Gate", replace=True, confirm=True)["before"] == "Taupe"
    with pytest.raises(RuntimeError, match="2 plug-ins .* vendor"):
        s.plugin_load("Pad", "Same", confirm=True)
    assert s.plugin_load("Pad", "Same", vendor="Two", confirm=True)["plugin"] == "Same"
    s.fake.deaf = True
    assert s.plugin_load("Melody", "Taupe", confirm=True)["status"] == "NOT_VERIFIED"


def test_parameters_are_read_back_and_can_be_put_back(studio):
    s = studio
    vals = [{"index": 100, "display": "250 Hz"}, {"index": 101, "normalized": .2}, {"index": 102, "normalized": .9}]
    assert s.plugin_set_parameters("Pad", vals)["status"] == "PLAN_ONLY" and not s.fake.sets
    r = s.plugin_set_parameters("Pad", vals, plugin="Padshop", confirm=True)
    assert [x["applied"] for x in r["results"]] == [True, True, False] and r["verification"]["level"] == "PARTIALLY_VERIFIED"
    assert s.fake.racks[2][0]["params"][0]["value"] == .25 and s.fake.racks[1][0]["params"][0]["value"] == .5
    n = s.fake.sets
    with pytest.raises(RuntimeError, match="nothing was set"):
        s.plugin_set_parameters("Pad", vals, plugin="Other", confirm=True)
    with pytest.raises(RuntimeError, match="nothing was set"):
        s.plugin_set_parameters("Pad", [{"index": 9, "normalized": 1}], confirm=True)
    assert s.fake.sets == n
    assert s.plugin_restore_state(r["undo_label"])["to_change"] == 2
    s.plugin_restore_state(r["undo_label"], confirm=True)
    assert [p["value"] for p in s.fake.racks[2][0]["params"][:2]] == [.5, .5]
    assert s.plugin_restore_state(r["undo_label"])["changed"] == 0
    for bad in ([], [{"index": 1}], [{"index": 1, "normalized": 2}], [{"index": 1, "normalized": 1, "display": "x"}], [{"index": 1, "normalized": 1}] * 2):
        with pytest.raises(ValueError):
            s.plugin_set_parameters("Pad", bad, confirm=True)


def test_state_files(studio):
    s = studio
    r = s.plugin_save_state("Pad", "warm")
    assert r["complete"] and r["params"] == 130
    with pytest.raises(ValueError, match="exists already"):
        s.plugin_save_state("Pad", "warm")
    s.fake.racks[2][0]["title"] = "Another"
    with pytest.raises(ValueError, match="belongs to 'Padshop'"):
        s.plugin_restore_state("warm")
    with pytest.raises(ValueError):
        s.plugin_save_state("Pad", "...")


def test_faders(studio):
    s = studio
    assert s.mixing_apply([{"track": "Bass", "by_db": -3}])["status"] == "PLAN_ONLY" and s.fake.vals["ch1.volume"] == .75
    r = s.mixing_apply([{"track": "Bass", "by_db": -3}, {"track": "Pad", "db": 2}], confirm=True)
    assert r["status"] == "STATE_VERIFIED" and [x["after_db"] for x in r["results"]] == pytest.approx([-3, 2], abs=.2) and s.fake.vals["ch0.volume"] == .75
    s.mixing_apply(r["undo"], confirm=True)
    assert s.fake.vals["ch1.volume"] == pytest.approx(.75, abs=.01)
    assert s.mixing_apply([{"track": "Pad", "db": 30}], confirm=True)["status"] == "PARTIALLY_VERIFIED"
    s.fake.vals["transport.play"] = 1.0
    with pytest.raises(RuntimeError, match="stop it first"):
        s.mixing_apply([{"track": "Bass", "db": 0}], confirm=True)
    s.fake.vals["transport.play"] = 0.0
    with pytest.raises(RuntimeError, match="Nothing was moved"):
        s.mixing_apply([{"track": "Bass", "db": -9}, {"track": "Nope", "db": 0}], confirm=True)
    for bad in ([], [{"track": "Bass"}], [{"track": "Bass", "db": 0, "by_db": 1}]):
        with pytest.raises(ValueError):
            s.mixing_apply(bad)


def test_capabilities_mixer_note_and_verify(studio):
    s = studio
    s.cubase_live_open(s.cpr)
    assert s.plugin_scan_capabilities("Pad")["track"] == "Pad"
    assert s.cubase_capture_mixer()["tracks"] == 3
    r = s.cubase_export_project()
    assert "Padshop" in "".join(open(f, encoding="utf-8").read() for f in __import__("glob").glob(r["root"] + "/13_Cubase_Import/*.json"))
    assert s.verify_midi()["level"] == "CUBASE_IMPORT_VERIFIED"
    s.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8}], start=8, end=16)
    assert s.verify_midi()["level"] == "PARTIALLY_VERIFIED"
    s.fake.vals["ch2.mute"] = 1.0
    assert "muted" in s.verify_midi()["tracks"]["Pad"]


def test_automation_is_a_table_not_a_claim(studio):
    s = studio
    s.cubase_live_open(s.cpr)
    t = s._p().track("Pad")
    t.automation.append(AutomationLane(id="L1", target="plugin_param", param_name="filter_cutoff", points=[AutoPoint(beat=0, value=.2), AutoPoint(beat=6, value=.8)]))
    b = s.automation_bind("Pad", "L1")
    assert b["bound"] and b["param"]["index"] == 100
    r = s.automation_steps("Pad")
    assert r["status"] == "MANUAL_ACTION_REQUIRED" and [(p["bar"], p["beat"], p["percent"]) for p in r["lanes"][0]["points"]] == [(1, 1, 20.0), (2, 3, 80.0)]
    t.automation[0].param_name = "unknown thing"
    assert not s.automation_bind("Pad", "L1")["bound"]
