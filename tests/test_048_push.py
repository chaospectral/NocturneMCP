"""0.4.8 audit: repeated push, partial failures, rollback — real Lua ops on the REAPER mock."""
import pytest

pytest.importorskip("lupa")
from luabridge import LuaBridge  # noqa: E402

from rmim.config import Config  # noqa: E402
from rmim.ir.model import (AutoPoint, AutomationLane, CCEv, ChordEv, Clip, CompositionBlock, Marker, NoteEv, ProgramEv, Project,  # noqa: E402
                           Track)
from rmim.service_ext import RMIMServiceExt  # noqa: E402

FALCON, REASYNTH = "VST3i: Falcon (UVI)", "VSTi: ReaSynth (Cockos)"


def project():
    p = Project(title="Push")
    p.blocks = [CompositionBlock(name=n, start=16 * i, end=16 * (i + 1), tonal_center=2, mode="aeolian") for i, n in enumerate("AB")]
    p.markers = [Marker(beat=b.start, end_beat=b.end, name=b.name) for b in p.blocks]
    p.harmony = [ChordEv(start=0, duration=32, symbol="Dm", root_pc=2, quality="m")]
    p.tracks = [Track(name="Lead", role="lead", order=0, clips=[Clip(start=0, length=32, notes=[
        NoteEv(pitch=60 + i, start=4 * i, duration=2) for i in range(8)], cc=[CCEv(time=0, controller=1, value=7)],
        programs=[ProgramEv(time=0, program=3)])],
        automation=[AutomationLane(target="volume", points=[AutoPoint(beat=0, value=1), AutoPoint(beat=8, value=.5)])]),
        Track(name="Pad", role="pad", order=1, clips=[Clip(start=0, length=32, notes=[NoteEv(pitch=50, start=0, duration=32)])])]
    return p


@pytest.fixture
def svc(tmp_path):
    s = RMIMServiceExt(Config(home=str(tmp_path), workspace=str(tmp_path / "ws")), bridge=LuaBridge())
    s.project = project()
    s._require_vst3 = lambda name: None  # inventory check needs run_script; the Lua guard is tested separately
    s.bridge.M.path = ""
    s.bridge.fn(  # snapshot_copy needs a file: the mock writes an empty one
        "function reaper.Main_SaveProjectEx(_, path) local f = io.open(path, 'w'); f:write('x'); f:close() end", None)
    return s


def snap(b):
    return [(t.name, b.notes(i)) for i, t in enumerate(b.tracks())]


# ---------------------------------------------------------------- repeated push
def test_second_push_updates_instead_of_duplicating(svc):
    svc.project_push_to_reaper(new_tab=True, instruments={"lead": FALCON})
    b = svc.bridge
    first, names = snap(b), b.names()
    r = svc.project_push_to_reaper(new_tab=False, instruments={"lead": FALCON})
    assert b.names() == names and snap(b) == first
    assert len(list(b.tracks()[0].fx.values())) == 1
    assert r["verification"]["level"] == "MIDI_VERIFIED" and all(t["action"] == "updated" for t in r["pushed"]["tracks"])


def test_second_push_brings_changes_and_removes_old_clips(svc):
    svc.project_push_to_reaper(new_tab=True)
    lead = svc.project.tracks[0]
    lead.clips = lead.clips[:1]
    lead.clips[0].notes[0].pitch = 40
    svc.project.tracks.append(Track(name="Bass", role="bass", order=2, clips=[Clip(length=16, notes=[NoteEv(pitch=36, start=0, duration=4)])]))
    r = svc.project_push_to_reaper(new_tab=False)
    b = svc.bridge
    assert [n[0] for n in b.notes(0)] == [40, 61, 62, 63]
    assert b.names().count("Lead") == 1 and b.names().count("Bass") == 1
    assert {t["name"]: t["action"] for t in r["pushed"]["tracks"]}["Bass"] == "created"


def test_second_push_keeps_user_tracks_items_and_look(svc):
    svc.project_push_to_reaper(new_tab=True)
    b = svc.bridge
    t = b.tracks()[0]
    t.name, t.color = "My lead", 77
    b.L.eval("function(t) MOCK_add_item(t, 20, 2, {}).ev = {{s=0,e=960,ch=0,p=99,v=80}} end")(t)
    b.L.eval("MOCK_add_track")("Vocals", 5)
    r = svc.project_push_to_reaper(new_tab=False)
    t = b.tracks()[0]
    assert (t.name, t.color) == ("My lead", 77) and 99 in [n[0] for n in b.notes(0)]
    assert "Vocals" in b.names() and b.tracks()[-1].color == 5
    assert r["verification"]["level"] == "MIDI_VERIFIED"  # a foreign item is reported, not an error


def test_edited_clip_is_not_overwritten_silently(svc):
    svc.project_push_to_reaper(new_tab=True)
    b = svc.bridge
    next(iter(b.tracks()[0]["items"].values())).ev[1].p = 90
    before = snap(b)
    with pytest.raises(Exception, match="USER_EDITED"):
        svc.project_push_to_reaper(new_tab=False)
    assert snap(b) == before
    svc.project_push_to_reaper(new_tab=False, overwrite_edited=True)
    assert 90 not in [n[0] for n in b.notes(0)]


def test_edited_volume_envelope_is_not_overwritten_silently(svc):
    svc.project_push_to_reaper(new_tab=True)
    svc.bridge.tracks()[0].envs[1].pts[2].v = .123
    with pytest.raises(Exception, match="USER_EDITED"):
        svc.project_push_to_reaper(new_tab=False)


def test_arranger_chain_survives_a_second_push(svc):
    svc.project_push_to_reaper(new_tab=True)
    svc.bridge.lua("arranger_set_chain", chain=[{"part": 2, "count": 3}])
    svc.project_push_to_reaper(new_tab=False)
    assert [c["count"] for c in svc.bridge.lua("arranger_list")["chain"]] == [3]


def test_wrong_tab_guard(svc):
    svc.bridge.M.path = "D:\\music\\other.rpp"
    with pytest.raises(Exception, match="PROJECT_MISMATCH"):
        svc.project_push_to_reaper(new_tab=False, expected_rpp="D:\\music\\mine.rpp")
    assert svc.bridge.names() == []


def test_programs_and_controllers_reach_reaper(svc):
    svc.project_push_to_reaper(new_tab=True)
    cc = [(c.msg, c.a) for c in next(iter(svc.bridge.tracks()[0]["items"].values())).cc.values()]
    assert (0xB0, 1) in cc and (0xC0, 3) in cc


# ---------------------------------------------------------------- failures and rollback
def test_failed_push_leaves_no_half_written_tracks_and_no_open_transaction(svc):
    svc.bridge.M.fail_insert_at = 3
    with pytest.raises(Exception, match="ITEM_CREATE_FAILED"):
        svc.project_push_to_reaper(new_tab=True)
    assert svc.bridge.names() == []
    assert svc.transaction_list()[-1]["state"] == "failed"
    svc.bridge.M.fail_insert_at = None
    assert svc.project_push_to_reaper(new_tab=True)["verification"]["level"] == "MIDI_VERIFIED"


def test_failed_update_restores_previous_content(svc):
    svc.project_push_to_reaper(new_tab=True)
    before = snap(svc.bridge)
    svc.project.tracks[0].clips[0].notes[0].pitch = 33
    svc.bridge.M.inserted, svc.bridge.M.fail_insert_at = 0, 4
    with pytest.raises(Exception, match="ITEM_CREATE_FAILED"):
        svc.project_push_to_reaper(new_tab=False)
    assert snap(svc.bridge) == before


def test_undo_of_an_update_restores_content_tempo_and_regions(svc):
    svc.project_push_to_reaper(new_tab=True)
    b = svc.bridge

    def timeline():
        return [(m.name, m.pos, m.num) for m in b.M.markers.values()], [(t.t, t.bpm) for t in b.M.tempo.values()]
    before, tl = snap(b), timeline()
    p = svc.project
    p.tracks[0].clips[0].notes[0].pitch = 33
    p.tempo_map.points[0].bpm = 77
    p.markers[0].name = "Renamed"
    svc.project_push_to_reaper(new_tab=False)
    assert snap(b) != before and timeline() != tl
    r = svc.transaction_undo()
    assert r["transaction"]["state"] == "rolled_back", r
    assert snap(b) == before and timeline() == tl


def test_undo_removes_everything_the_push_created(svc):
    svc.project_push_to_reaper(new_tab=True)
    assert svc.transaction_undo()["transaction"]["state"] == "rolled_back"
    b = svc.bridge
    assert b.names() == [] and list(b.M.markers.values()) == []


def test_undo_in_another_tab_is_reported_and_can_be_repeated(svc):
    svc.project_push_to_reaper(new_tab=True)
    M = svc.bridge.M
    mine, M.tracks = M.tracks, svc.bridge.L.table()
    r = svc.transaction_undo()
    assert r["transaction"]["state"] == "committed" and "NOT_IN_ACTIVE_PROJECT" in str(r["failures"])
    M.tracks = mine
    assert svc.transaction_undo()["transaction"]["state"] == "rolled_back"


def test_push_output_does_not_carry_rollback_data(svc):
    assert "undo" not in svc.project_push_to_reaper(new_tab=True)["pushed"]
