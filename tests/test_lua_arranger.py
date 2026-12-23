"""rmim_ops.lua arranger/colour ops against an in-memory REAPER mock (tests/lua/reaper_mock.lua)."""
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa")
ROOT = Path(__file__).resolve().parents[1]
OPS = (ROOT / "lua" / "rmim_ops.lua").read_text(encoding="utf-8")
MOCK = (ROOT / "tests" / "lua" / "reaper_mock.lua").read_text(encoding="utf-8")

# 16 bars at 120 bpm = 2 s per bar; parts A..D of 4 bars each; one long item per track + an envelope
SETUP = r"""
local tr1 = MOCK_add_track("GTR L", 0)
local tr2 = MOCK_add_track("PAD", 0)
MOCK_add_item(tr1, 0, 32, {0, 8.5, 16.5, 24.5})          -- one note per part
MOCK_add_item(tr2, 0, 8, {1}); MOCK_add_item(tr2, 8, 24, {1, 9, 17})
tr2.envs[1] = { pts = { {t=0, v=0.5}, {t=12, v=1.0}, {t=31, v=0.2} } }
"""


class Lua:
    def __init__(self):
        self.L = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.L.execute(MOCK)
        self.L.execute(SETUP)
        self.fn = self.L.eval("function(src, args) _G.args = args; return load(src)() end")

    def op(self, _op, **kw):
        args = self.L.table_from({"op": _op, **{k: self._lt(v) for k, v in kw.items()}})
        return self.fn(OPS, args)

    def _lt(self, v):
        if isinstance(v, list):
            return self.L.table_from([self._lt(x) for x in v])
        if isinstance(v, dict):
            return self.L.table_from({k: self._lt(x) for k, x in v.items()})
        return v

    def state(self):
        M = self.L.eval("MOCK_state()")
        tracks = []
        for tr in M.tracks.values():
            items = [(round(it.pos, 6), round(it.len, 6), tuple(round(it.pos + n, 6) for n in it.notes.values())) for it in tr["items"].values()]
            envs = [[(round(p.t, 4), round(p.v, 4)) for p in e.pts.values()] for e in tr.envs.values()]
            tracks.append({"name": tr.name, "items": items, "envs": envs, "color": tr.color})
        return tracks

    def parts(self):
        r = self.op("arranger_list")
        return [(p.name, round(p.start, 6), round(p["end"], 6)) for p in r.parts.values()]

    def notes(self, track=0):
        return sorted(n for it in self.state()[track]["items"] for n in it[2])


PARTS = [{"name": "A Intro", "start_qn": 0, "end_qn": 16, "color": "#4F6D8F"},
         {"name": "B Build", "start_qn": 16, "end_qn": 32, "color": "#7A5C8C"},
         {"name": "C Theme", "start_qn": 32, "end_qn": 48, "color": "#8C5A4F"},
         {"name": "D Cadence", "start_qn": 48, "end_qn": 64, "color": "#5D7F5A"}]


def make():
    L = Lua()
    r = L.op("arranger_set", parts=PARTS)
    assert [p.name for p in r.parts.values()] == ["A Intro", "B Build", "C Theme", "D Cadence"]
    assert [(p.start_bar, p.end_bar) for p in r.parts.values()] == [(1, 4), (5, 8), (9, 12), (13, 16)]
    assert len(list(r.chain.values())) == 4
    return L


def test_arranger_set_and_list():
    make()


def test_duplicate_to_end():
    L = make()
    L.op("arranger_edit", edit="duplicate", part="C")
    assert L.parts()[-1] == ("C Theme", 32.0, 40.0)
    assert L.notes(0) == [0.0, 8.5, 16.5, 24.5, 32.5]          # C's note copied into the new part
    assert L.notes(1) == [1.0, 9.0, 17.0, 25.0, 33.0]
    st = L.state()
    assert all(it[0] + it[1] <= 40.0 + 1e-9 for it in st[0]["items"])
    # envelope copied: value at C start (t=16) re-appears at t=32
    env = dict(st[1]["envs"][0])
    assert 32.0 in env


def test_delete_part_closes_gap():
    L = make()
    L.op("arranger_edit", edit="delete", part="B Build")
    assert L.parts() == [("A Intro", 0.0, 8.0), ("C Theme", 8.0, 16.0), ("D Cadence", 16.0, 24.0)]
    assert L.notes(0) == [0.0, 8.5, 16.5]
    r = L.op("arranger_list")
    assert len(list(r.chain.values())) == 3


def test_move_and_reorder():
    L = make()
    L.op("arranger_edit", edit="move", part="D", to="B")
    assert [p[0] for p in L.parts()] == ["A Intro", "D Cadence", "B Build", "C Theme"]
    assert L.notes(0) == [0.0, 8.5, 16.5, 24.5]  # D's note (was 24.5) is now 8.5, B's 8.5 -> 16.5, C's 16.5 -> 24.5
    assert L.parts()[-1][2] == 32.0
    L.op("arranger_edit", edit="reorder", order=["A", "B", "C", "D"])
    assert [p[0] for p in L.parts()] == ["A Intro", "B Build", "C Theme", "D Cadence"]
    assert L.notes(0) == [0.0, 8.5, 16.5, 24.5]
    st = L.state()
    assert sum(len(it[2]) for it in st[0]["items"]) == 4 and sum(len(it[2]) for it in st[1]["items"]) == 4


def test_colorize_tracks_and_items_by_part():
    L = make()
    st = L.state()
    r = L.op("colorize", tracks=[{"track": L.L.eval("MOCK_state()").tracks[1].guid, "color": "#3E6E9E"},
                                 {"track": L.L.eval("MOCK_state()").tracks[2].guid, "color": "#6A4C93"}],
             items=True, item_shades=[1.0, 1.22, 0.84, 1.12])
    assert len(list(r.mismatches.values())) == 0
    assert r["items"] == 4 + 4
    assert r.midi_cuts == 3 + 2  # GTR: one item over 4 parts; PAD: item 8..32 crosses 16 and 24
    gtr = [it for it in L.L.eval("MOCK_state()").tracks[1]["items"].values()]
    assert [round(it.pos, 3) for it in gtr] == [0, 8, 16, 24]
    assert len({it.color for it in gtr}) == 4  # each part has its own shade


def test_refuses_without_parts():
    L = Lua()
    with pytest.raises(Exception, match="NO_ARRANGER"):
        L.op("arranger_edit", edit="delete", part="A")


def _py(v):
    if lupa.lua_type(v) == "table":
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [_py(v[k]) for k in sorted(keys)]
        return {k: _py(x) for k, x in v.items()} if keys else []
    return v


class FakeBridge:
    fake = True

    def __init__(self):
        self.lua_rt = Lua()

    def lua(self, op, timeout_s=60, **args):
        r = _py(self.lua_rt.op(op, **args))
        self.lua_rt.L.eval("MOCK_run_deferred()")  # REAPER runs deferred work after the script call
        return r


def test_python_setup_with_ir_and_pending_playlist():
    from rmim.reaper import arranger
    from test_cubase_rules import _fc
    b = FakeBridge()
    r = arranger.setup(b, _fc())
    assert [p["name"] for p in r["arranger"]["parts"]] == ["A Intro", "B Build", "C Theme", "D Cadence"]
    assert r["colors"]["verified"] and r["colors"]["tracks"] == 2
    assert r["sws_playlist"]["written"] is False and "pending" in r["sws_playlist"]


def test_sws_playlist_round_trip(tmp_path):
    from rmim.reaper import arranger
    b = FakeBridge()
    b.lua_rt.op("arranger_set", parts=PARTS, chain=[{"part": 1, "count": 1}, {"part": 3, "count": 2}, {"part": 4, "count": 1}])
    b.lua_rt.L.eval("MOCK_state()").path = str(tmp_path / "fc.rpp")
    r = arranger.write_playlist(b)
    assert r["written"] and r["verified"] is True
    text = (tmp_path / "fc.rpp").read_text()
    assert '<S&M_RGN_PLAYLIST "Arranger Chain 1" 1' in text
    assert "1073741827 2" in text  # region #3 (C Theme), played twice
    assert text.rstrip().endswith(">")
    r2 = arranger.write_playlist(b)  # rewriting replaces, never duplicates
    assert r2["verified"] and (tmp_path / "fc.rpp").read_text().count("S&M_RGN_PLAYLIST") == 1
