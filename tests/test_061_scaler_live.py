"""Scaler Intelligence Engine: adapter, session and MCP operations against an in-memory Scaler (tests/scaler_fake.py)."""
import os
import subprocess
from pathlib import Path
import pytest
from scaler_fake import FakePlayer, FakeScaler

from rmim import registry
from rmim.config import Config
from rmim.gateway.server import build
from rmim.scaler import adapter as ad
from rmim.scaler import capabilities, listening, midi_io, ops
from rmim.scaler.adapter import Ambiguous, NotAvailable, ScalerAdapter, ScalerError, SyncLost
from rmim.scaler.session import Conflict, Session
from rmim.theory.core import Note, TimedChord, parse_chord


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    """Waiting costs nothing: the clock moves with sleep."""
    now = [0.0]

    class Clock:
        monotonic = staticmethod(lambda: now[0])
        time = staticmethod(lambda: now[0])

        @staticmethod
        def sleep(s):
            now[0] += s
    monkeypatch.setattr(ad, "time", Clock)
    monkeypatch.setattr(ops, "LISTEN", False)  # measuring the audio has its own tests
    return Clock


def rig(tmp_path, quick, **kw):
    f = FakeScaler(**kw)
    a = ScalerAdapter(f, FakePlayer(f), quick.sleep)
    a.attach()
    return f, a, Session(a, tmp_path / "sessions" / "now", "MusicAI Keys")  # a session learns the timing from its neighbours, and those of other tests are none


CH = [TimedChord(parse_chord(s), i * 8.0, 8.0, v) for i, (s, v) in enumerate([("Dm", (50, 57, 62, 65)), ("Eb", (51, 58, 63, 67)), ("Gm", (50, 55, 62, 70)), ("Dm", (50, 57, 62, 65))])]
MEL = [Note(74, 0, 2, 80), Note(75, 2, 1.5, 70), Note(72, 4, 4, 90), Note(70, 16, 8, 64)]
CPT = [Note(57, 1, 3, 60), Note(58, 5, 3, 62), Note(55, 17, 4, 66)]


# ------------------------------------------------------------------ connecting
def test_nothing_open(tmp_path, quick):
    with pytest.raises(NotAvailable, match="open Scaler 3 first"):
        rig(tmp_path, quick, instances=0)


def test_several_instances_need_a_choice(quick):
    a = ScalerAdapter(FakeScaler(instances=2), None, quick.sleep)
    with pytest.raises(Ambiguous, match="10 = .*11 = "):
        a.attach()
    assert a.attach(hwnd=11)["pid"] == 2


def test_hidden_interface(quick):
    f = FakeScaler()
    f.hidden_ui = True
    with pytest.raises(SyncLost, match="controls are hidden"):
        ScalerAdapter(f, None, quick.sleep).attach()


@pytest.mark.parametrize("scale", [.6, 1.0, 1.5])
def test_any_interface_scale(tmp_path, quick, scale):
    f, a, s = rig(tmp_path, quick, scale=scale)
    r = s.apply(chords=CH, tracks={"melody": MEL})
    assert r["status"] == "VERIFIED_IN_SCALER", r
    assert a.state()["ui_scale"] == pytest.approx(scale, abs=.02)


# ------------------------------------------------------------------ writing, reading, going back
def test_full_cycle(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    r = s.apply(chords=CH, tracks={"melody": MEL, "counterpoint1": CPT}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER" and r["steps"][0] == "BACKUP" and r["steps"][-1] == "VERIFY"
    assert [t["name"] for t in f.tracks] == ["Main Track", "SIE Lead Melody", "SIE Counterpoint I"] and f.tempo == 60
    assert midi_io.compare(MEL, f.tracks[1]["notes"])["exact"]
    b = s.rollback(r["base_version"])
    assert b["status"] == "VERIFIED_IN_SCALER" and len(f.tracks) == 1 and not f.tracks[0]["notes"]


def test_existing_harmony_is_not_overwritten(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    s.apply(chords=CH)
    before = list(f.tracks[0]["notes"])
    r = s.apply(chords=list(reversed([TimedChord(c.chord, 24 - c.start, 8, c.voicing) for c in CH[:3]] + [TimedChord(CH[0].chord, 0, 8, CH[3].voicing)]))[:1])
    assert r["status"] == "FAILED" and "not empty" in r["error"] and f.tracks[0]["notes"] == before


def test_users_track_survives(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.user_track("My Theme", CPT)
    r = s.apply(chords=CH, tracks={"melody": MEL})
    assert r["other_tracks_unchanged"] and f.tracks[1]["name"] == "My Theme" and f.tracks[1]["notes"] == CPT


def test_bad_take_is_removed_and_repeated_slower(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    a.player.spoil = 1
    r = s.apply(tracks={"melody": MEL})
    assert r["status"] == "VERIFIED_IN_SCALER" and r["tracks"]["melody"]["attempts"] == 2
    assert [t["name"] for t in f.tracks] == ["Main Track", "SIE Lead Melody"]


def test_a_late_take_is_corrected_without_losing_the_first_note(tmp_path, quick):
    f, a, s = rig(tmp_path / "s1", quick, process="Cubase 16")
    a.player.late_ms = 14.0  # measured: 1/16 late at 480 BPM, but a whole 1/16 earlier the note on the first beat is lost
    r = s.apply(tracks={"melody": MEL})
    m = r["tracks"]["melody"]
    assert r["status"] == "VERIFIED_IN_SCALER" and (m["attempts"], m["recorded_at_bpm"]) == (2, 480.0) and [t["name"] for t in f.tracks] == ["Main Track", "SIE Lead Melody"]
    assert [round(x) for _, x in a.player.leads] == [10, -6]
    r = s.apply(tracks={"counterpoint1": CPT}, expected_version=r["version"])
    assert r["tracks"]["counterpoint1"]["attempts"] == 1, "the correction is kept for the session"
    later = Session(a, s.folder.parent / "later", "MusicAI Keys")
    assert later.apply(tracks={"bass": MEL})["tracks"]["bass"]["attempts"] == 1, "and for the next one"


@pytest.mark.parametrize("late", [-9.0, 14.0, 24.0, 38.0])
def test_timing_is_found_wherever_the_machine_has_drifted(tmp_path, quick, late):
    f, a, s = rig(tmp_path / "s1", quick, process="Cubase 16")
    a.player.late_ms = late
    r = s.apply(tracks={"melody": MEL})
    assert r["status"] == "VERIFIED_IN_SCALER" and r["tracks"]["melody"]["recorded_at_bpm"] == 480.0 and len(f.tracks) == 2


def test_menus_open_although_the_pointer_is_on_another_monitor(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    f.pointer_away = True
    assert a.daw_sync() is False
    assert [o for o, _ in f.calls].count("pointer") == 1


def test_two_bad_takes_are_reported_as_failure(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    a.player.spoil = 9
    r = s.apply(tracks={"melody": MEL})
    assert r["status"] == "FAILED" and len(f.tracks) == 1


def test_no_midi_arrives(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.midi_in = False
    r = s.apply(tracks={"melody": MEL})
    assert r["status"] == "MANUAL_ACTION_REQUIRED" and "MusicAI Keys" in r["manual_action"] and len(f.tracks) == 1


def test_midi_port_lost(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    a.player.available = []
    r = s.apply(tracks={"melody": MEL})
    assert r["status"] == "FAILED" and "not found" in r["error"]


def test_user_change_is_a_conflict(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    r = s.apply(tracks={"melody": MEL})
    f.tracks[1]["notes"] = f.tracks[1]["notes"][:-1]
    with pytest.raises(Conflict, match="bars \\[5\\]"):
        s.apply(tracks={"counterpoint1": CPT}, expected_version=r["version"])
    assert len(f.tracks) == 2 and s.last.origin == "user"


def test_user_takes_the_window_away(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    s.snapshot("x")
    f.steal_focus_after = 6
    r = s.apply(chords=CH)
    assert r["status"] == "FAILED" and "NOTFRONT" in r["error"]


def test_open_question_stops_everything(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.alert = {"index": 0, "text": "?"}
    with pytest.raises(ScalerError):
        s.snapshot("x")


def test_scaler_disappears(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.dead = True
    with pytest.raises(SyncLost):
        s.snapshot("x")


def test_sketch_uses_only_an_empty_lane(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.sketch[1] = ["mine"]
    r = s.write_sketch(CH)
    assert r["lane"] == 2 and r["status"] == "VERIFIED_IN_SCALER" and f.sketch[1] == ["mine"] and not f.tracks[0]["notes"]
    with pytest.raises(ScalerError, match="not empty"):
        s.write_sketch(CH, lane=1)


def test_sketch_is_found_when_create_shows_another_section(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.section = "circle"
    assert s.write_sketch(CH)["status"] == "VERIFIED_IN_SCALER" and f.section == "sketch"


def test_a_lane_with_nameless_chords_is_not_empty(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.sketch[1] = ["", "", ""]
    assert [x["empty"] for x in a.sketches()] == [False] + [True] * 6
    assert s.write_sketch(CH)["lane"] == 2 and f.sketch[1] == ["", "", ""]


def test_only_own_unchanged_lanes_are_cleared(mcp):
    f = mcp.fake
    f.sketch[2] = ["mine"]
    mcp("connect")
    r = mcp("create_sketch", plan_id=mcp("compose", prompt="Dark Ambient, 32 bars, D Locrian")["plan_id"], confirm=True)
    assert [x["lane"] for x in r["lanes"]] == [1, 3, 4]
    mcp("disconnect")
    f.sketch[4][0] = "changed by hand"
    mcp("connect")
    p = mcp("clear_sketch")
    assert p["status"] == "PLAN_ONLY" and p["would_clear"] == [1, 3] and f.sketch[1]
    c = mcp("clear_sketch", confirm=True)
    assert c["status"] == "VERIFIED_IN_SCALER" and c["not_touched"] == [2, 4] and not f.sketch[1] and not f.sketch[3] and f.sketch[2] == ["mine"] and f.sketch[4]
    assert mcp("clear_sketch")["would_clear"] == []


def test_after_recording_in_a_daw_the_missed_first_start_is_told(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    f.daw = f.daw_sync = True
    r = s.apply(tracks={"melody": MEL})
    assert any("first start" in n for n in r["notes"])


def test_delete_checks_the_name(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.user_track("Mine", CPT)
    with pytest.raises(SyncLost, match="nothing was deleted"):
        a.delete_track(1, "SIE Lead Melody")
    assert len(f.tracks) == 2


@pytest.mark.parametrize("scrolled", [0, 180, 290])
def test_scrolled_tracks_keep_their_places(quick, scrolled):
    """Seen on 2026-12-24: two tracks scrolled above the pinned Main Track, and every menu of the first three belonged to another track."""
    fake = FakeScaler()
    fake.tracks += [{"name": n, "notes": [], "armed": False} for n in ("Drone", "Melody", "CP I", "CP II")]
    fake.scrolled = scrolled
    a = ScalerAdapter(fake, None, quick.sleep)  # with the real sleep the simulated clock would stand still
    a.attach()
    assert [t["name"] for t in a.named_tracks()] == ["Main Track", "Drone", "Melody", "CP I", "CP II"]
    assert [t["kind"] for t in a.tracks()] == ["main"] + ["user"] * 4
    a.arm(2)
    assert [t["armed"] for t in fake.tracks] == [None, False, True, False, False]
    a.arm(2, False)
    a.rename_track(1, "Low")
    a.delete_track(2, "Melody")
    assert [t["name"] for t in fake.tracks] == ["Main Track", "Low", "CP I", "CP II"]


def test_a_menu_of_another_track_is_closed_untouched(quick, monkeypatch):
    fake = FakeScaler()
    fake.tracks.append({"name": "Drone", "notes": [Note(38, 0, 4, 60)], "armed": False})
    a = ScalerAdapter(fake, None, quick.sleep)  # with the real sleep the simulated clock would stand still
    a.attach()
    monkeypatch.setattr(a, "_rows", lambda els: list(reversed(a.pick(els, help=ad.H["menu"]))))
    with pytest.raises(SyncLost):
        a.clear_main()
    assert fake.tracks[1]["notes"] and not fake.menu_items

def test_in_a_daw_rollback_removes_only_sie_tracks(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase16")
    f.user_track("Mine", CPT)
    r = s.apply(chords=CH, tracks={"melody": MEL}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER"
    b = s.rollback(r["base_version"])
    assert b["status"] == "VERIFIED_IN_SCALER" and [t["name"] for t in f.tracks] == ["Main Track", "Mine"] and "removed" in b["method"]


def test_in_a_daw_rollback_brings_an_edited_track_back(mcp):
    f = mcp.fake
    f.process, f.daw = "Cubase 16", True
    mcp("connect")
    mcp("apply_arrangement", plan_id=mcp("compose", prompt="Dark Ambient 32 bars D Phrygian melody, two counterpoints")["plan_id"], confirm=True)
    base = mcp("get_state")["version"]
    was = {t["name"]: [(n.pitch, n.start) for n in t["notes"]] for t in f.tracks}
    e = mcp("edit_track", track="Lead Melody", from_bar=9, to_bar=16, operation="transpose", semitones=12, confirm=True)
    assert e["status"] == "VERIFIED_IN_SCALER" and e["removed_old_track"] == "SIE Lead Melody" and {t["name"] for t in f.tracks} != set(was)
    b = mcp("rollback", version=base, confirm=True)
    assert b["status"] == "VERIFIED_IN_SCALER" and b["recorded_again"]["SIE Lead Melody"]["exact"], b
    assert {t["name"]: [(n.pitch, n.start) for n in t["notes"]] for t in f.tracks} == was


@pytest.mark.parametrize("touched", [False, True])
def test_a_later_session_recognises_only_its_untouched_tracks(mcp, touched):
    f = mcp.fake
    mcp("connect")
    mcp("apply_arrangement", plan_id=mcp("compose", prompt="Dark Ambient 32 bars D Phrygian melody")["plan_id"], confirm=True)
    mcp("disconnect")
    if touched:
        f.tracks[1]["notes"].pop(3)
    mcp("connect")
    e = mcp("edit_track", track="Lead Melody", from_bar=9, to_bar=16, operation="transpose", semitones=12, confirm=True)
    assert e["status"] == "VERIFIED_IN_SCALER" and ("removed_old_track" in e) is not touched and len(f.tracks) == (3 if touched else 2)


def test_rollback_without_midi_says_what_to_do(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    r = s.apply(chords=CH, tracks={"melody": MEL})
    del f.tracks[1]
    f.midi_in = False
    b = s.rollback(r["version"])
    assert b["status"] == "MANUAL_ACTION_REQUIRED" and "MusicAI Keys" in b["manual_action"]


def test_daw_window_is_found_while_cubase_hides_it(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    assert a.target["hidden"] and not a.target["standalone"] and not f.fronted, "found, read, and the previous window is back"
    assert a.state()["page"] == "arrange" and not f.fronted


def test_daw_sync_is_off_only_while_recording(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    f.daw_sync = True
    r = s.apply(chords=CH, tracks={"melody": MEL}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER" and r["tracks"]["melody"]["attempts"] == 1, "also the note on the very first beat"
    assert f.daw_sync and "DAW" in r["tempo_note"] and ["first start" in n for n in r["notes"]] == [True]
    assert ScalerAdapter(FakeScaler(), None, quick.sleep).daw_sync() is None


@pytest.mark.parametrize("process", ["Scaler 3", "Cubase 16"])
def test_a_swallowed_stop_does_not_invert_play(tmp_path, quick, process):
    f, a, s = rig(tmp_path, quick, process=process)
    f.swallow_play = 1
    r = s.apply(tracks={"melody": MEL, "counterpoint1": CPT})
    assert r["status"] == "VERIFIED_IN_SCALER" and [x["attempts"] for x in r["tracks"].values()] == [1, 1] and not f.playing


def test_scaler_that_was_playing_is_stopped_first(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.playing = True
    assert s.apply(tracks={"melody": MEL})["status"] == "VERIFIED_IN_SCALER"


def test_an_empty_scaler_is_read_as_empty(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    v = s.snapshot("read")
    assert v.notes == [[]] and Session.stored(s.folder)[0].notes == [[]]
    f.user_track("Mine", [])
    with pytest.raises(SyncLost, match="wrote no file"):  # with more tracks it cannot be told apart from a failed export
        s.snapshot("read")


def test_locked_tempo_is_used_as_it_is(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase16")
    f.tempo_locked = True
    r = s.apply(tracks={"melody": MEL}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER" and "DAW" in r["tempo_note"] and r["tracks"]["melody"]["recorded_at_bpm"] == 100


# ------------------------------------------------------------------ MCP operations
SPEC = """connect disconnect status capabilities get_state analyze generate_harmony harmonize_melody reharmonize suggest_chords generate_variations voice_leading generate_counterpoint generate_melody generate_bass
generate_sequence generate_motion plan_modulation preview_modulation apply_modulation create_sketch create_track edit_track apply_arrangement route_midi readback export_midi verify rollback compose doctor clear_sketch set_sounds check_balance midi_channels export_to_cubase check_in_cubase""".split()
OLD = ["scaler_scan_capabilities", "scaler_configure_routing", "scaler_import_harmony", "scaler_capture_midi", "scaler_save_state"]


@pytest.fixture
def mcp(tmp_path, quick):
    srv, svc = build(Config(workspace=str(tmp_path)))
    f = FakeScaler()
    svc._sie_adapter = lambda: ScalerAdapter(f, FakePlayer(f), quick.sleep)

    def call(name, **a):
        return registry.call("scaler_" + name, a)
    call.fake, call.svc = f, svc
    return call


def test_all_operations_exist_and_old_ones_stay(mcp):
    names = set(registry.REGISTRY)
    assert not [n for n in SPEC if "scaler_" + n not in names]
    assert not [n for n in OLD if n not in names]
    for n in SPEC:
        o = registry.REGISTRY["scaler_" + n]
        assert o.summary and o.schema()["type"] == "object"


def test_plans_never_touch_scaler(mcp):
    mcp("connect")
    mcp.fake.calls.clear()
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian melody")
    assert r["status"] == "PLAN_ONLY" and not mcp.fake.calls
    assert mcp("apply_arrangement", plan_id=r["plan_id"])["status"] == "PLAN_ONLY" and not mcp.fake.calls


def test_unconnected_write_says_so(mcp):
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    with pytest.raises(NotAvailable, match="scaler_connect"):
        mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)


def test_plan_survives_a_restart(mcp):
    r = mcp("compose", prompt="Dark Ambient 16 bars D Locrian melody")
    before = mcp.svc._sie_plan(r["plan_id"])
    mcp.svc._sie()["plans"].clear()
    after = mcp.svc._sie_plan(r["plan_id"])
    assert [c.voicing for c in before["chords"]] == [c.voicing for c in after["chords"]] and before["tracks"] == after["tracks"]


def test_connect_does_not_lift_the_global_lock(mcp):
    r = mcp("connect")
    assert r["CUBASE_LOCK"] == {"this_session": False, "reaper_first_and_other_workflows": "unchanged"}
    assert mcp("connect", mode="RMIM_FIRST")["connected"] is False


def test_assisted_mode_hands_over_a_file(mcp):
    mcp("connect", mode="SCALER_ASSISTED")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    mcp.fake.calls.clear()
    a = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    assert a["status"] == "MANUAL_ACTION_REQUIRED" and a["steps"] and not mcp.fake.calls


def test_variants_go_to_separate_lanes(mcp):
    mcp("connect")
    r = mcp("compose", prompt="Dark Ambient 32 bars D Phrygian")
    s = mcp("create_sketch", plan_id=r["plan_id"], confirm=True)
    assert s["status"] == "VERIFIED_IN_SCALER" and [x["lane"] for x in s["lanes"]] == [1, 2, 3] and s["main_track_and_tracks_unchanged"]


def test_modulation_is_appended(mcp):
    mcp("connect")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Locrian")
    mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    old = list(mcp.fake.tracks[0]["notes"])
    m = mcp("plan_modulation", to_root="G", to_mode="locrian", from_root="D", from_mode="locrian", bars=8, continue_from_scaler=True)
    assert len(m["variants"]) >= 3
    a = mcp("apply_modulation", plan_id=m["plan_id"], variant="seamless", confirm=True)
    now = mcp.fake.tracks[0]["notes"]
    assert a["status"] == "VERIFIED_IN_SCALER" and max(n.end for n in now) == pytest.approx(96, abs=.1)
    sounding = lambda ns, t: sorted(n.pitch for n in ns if n.start <= t < n.end)
    assert all(sounding(old, t) == sounding(now, t) for t in range(1, 64, 2))


def test_verify_scores_what_is_really_there(mcp):
    mcp("connect")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian melody")
    mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    v = mcp("verify", plan_id=r["plan_id"])
    assert v["status"] == "VERIFIED_IN_SCALER" and v["quality"]["overall"] > 60
    mcp.fake.tracks[1]["notes"].pop()
    assert mcp("verify", plan_id=r["plan_id"])["status"] == "FAILED"


def test_auto_voice_leading_only_with_consent(mcp):
    mcp("connect")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)
    assert mcp("voice_leading", compare_with_scaler=True)["comparison"]["status"] == "PLAN_ONLY"


@pytest.mark.parametrize("process", ["Scaler 3", "Cubase 16"])
def test_auto_voice_leading_is_read_and_taken_back(mcp, process):
    f = mcp.fake
    f.process, f.daw = process, process.startswith("Cubase")
    mcp("connect")
    mcp("apply_arrangement", plan_id=mcp("compose", prompt="Dark Ambient 16 bars D Phrygian melody")["plan_id"], confirm=True)
    before = [(n.pitch, n.start) for n in f.tracks[0]["notes"]]
    c = mcp("voice_leading", compare_with_scaler=True, confirm=True)["comparison"]
    assert c["original_restored"] and c["scaler_changed_chords"] >= 1 and [(n.pitch, n.start) for n in f.tracks[0]["notes"]] == before


def test_auto_voice_leading_in_a_daw_spares_chords_that_cannot_be_restored(mcp):
    f = mcp.fake
    f.process, f.daw = "Cubase 16", True
    f.tracks[0]["notes"] = [Note(p, t, 3.9, 80) for t in (0.0, 4.0) for p in (50, 57, 65)]
    mcp("connect")
    c = mcp("voice_leading", compare_with_scaler=True, confirm=True)["comparison"]
    assert c["status"] == "MANUAL_ACTION_REQUIRED" and {n.velocity for n in f.tracks[0]["notes"]} == {80} and not f.chords_selected


def test_export_is_not_called_a_change(mcp):
    mcp("connect")
    assert mcp("export_midi")["status"] == "EXPORTED_MIDI_ONLY"


def test_matrix_in_a_daw_claims_nothing_unproved(tmp_path):
    m = capabilities.matrix(tmp_path, "Cubase16")["operations"]
    assert all(r["read"] in (None, "MANUAL", "UNSUPPORTED") and r["write"] in (None, "MANUAL", "UNSUPPORTED") for r in m.values())
    capabilities.record(tmp_path, "Cubase16", "3.4.0", "main_track_chords", "read", capabilities.NATIVE)
    assert capabilities.matrix(tmp_path, "Cubase16")["operations"]["main_track_chords"]["read"] == "NATIVE_VERIFIED"
    c = capabilities.matrix(tmp_path, "Cubase 16")["operations"]  # measured there
    assert c["user_track_notes"]["write"] == "MIDI_VERIFIED" and c["sketch_lanes"]["write"] == "MIDI_VERIFIED" and c["undo"]["write"] == "MANUAL" and c["full_state_backup"]["write"] == "MANUAL"


def test_server_text_and_prompt():
    from rmim.gateway import server
    assert "/scaler" in server.INSTRUCTIONS and "In the REAPER -> Cubase route keep Cubase closed" in server.INSTRUCTIONS

def test_rollback_to_an_earlier_session(mcp):
    mcp("connect")
    v = mcp("get_state")["version"]
    first = mcp.svc._sie()["session"].folder.name
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    base = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)["base_version"]
    s = mcp.svc._sie()["session"]
    old = Session.stored(s.folder)
    assert [x.id for x in old] == [x.id for x in s.versions] and v == 1 and first
    s2 = Session(s.adapter, s.folder.parent / "later", "MusicAI Keys")
    b = s2.rollback(target=next(x for x in old if x.id == base))
    assert b["status"] == "VERIFIED_IN_SCALER" and not mcp.fake.tracks[0]["notes"]


def test_in_a_daw_a_later_session_still_knows_the_sie_tracks(mcp):
    f = mcp.fake
    f.daw, f.process = True, "Cubase 16"
    f.user_track("SIE by hand", CPT)
    mcp("connect")
    r = mcp("apply_arrangement", plan_id=mcp("compose", prompt="Dark Ambient 16 bars D Locrian melody")["plan_id"], confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER"
    old = mcp("connect")["earlier_sessions"][-1]
    b = mcp("rollback", version=r["base_version"], session=old, confirm=True)
    assert b["status"] == "VERIFIED_IN_SCALER" and [t["name"] for t in f.tracks] == ["Main Track", "SIE by hand"]


def test_measured_timbre_is_used_and_named(mcp):
    q = "Dark Ambient 16 bars D Phrygian melody"
    a = mcp("compose", prompt=q)
    b = mcp("compose", prompt=q, timbre_profiles={"lead": {"attack_s": 2.5, "release_s": 5.0}})
    assert a["timbres"]["melody"]["source"] == "assumed_genre_profile" and b["timbres"]["melody"]["source"] == "measured"
    shortest = lambda r: min(n.duration for n in mcp.svc._sie_plan(r["plan_id"])["tracks"]["melody"])
    assert shortest(b) >= shortest(a), "a slow attack gets no shorter notes"


def test_track_names_find_the_newest_take(mcp):
    a, b = [Note(60, 0, 1)], [Note(62, 0, 1)]
    pick = lambda n, tr: mcp.svc._sie_pick(tr, n, "x")
    assert pick("Lead Melody", {"SIE Lead Melody": a, "SIE Lead Melody 2": b})[0] == "SIE Lead Melody"
    assert pick("SIE Lead Melody", {"SIE Drone": a, "SIE Lead Melody 2": b})[0] == "SIE Lead Melody 2"
    assert pick("Counterpoint I", {"SIE Counterpoint II": a, "SIE Counterpoint I 2": b})[0] == "SIE Counterpoint I 2"
    with pytest.raises(KeyError):
        pick("Bass", {"SIE Drone": a})


def test_more_tracks_than_scaler_shows(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    for i in range(11):
        f.user_track(f"Mine {i}", CPT)
    r = s.apply(chords=CH, tracks={"melody": MEL, "counterpoint1": CPT})
    assert r["status"] == "FAILED" and "Nothing was changed" in r["error"] and len(f.tracks) == 12 and not f.tracks[0]["notes"]
    assert s.apply(chords=CH, tracks={"melody": MEL})["status"] == "VERIFIED_IN_SCALER"
    f.user_track("one too many", CPT)
    with pytest.raises(SyncLost, match="at most 13"):
        s.snapshot("x")
    b = s.rollback(r["base_version"])
    assert b["status"] == "VERIFIED_IN_SCALER" and b["from_version"] is None and len(f.tracks) == 12


def test_every_planning_operation_works_on_material_read_from_scaler(mcp):
    assert mcp("status")["connected"] is False
    mcp("connect")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Locrian melody")
    v = mcp("apply_arrangement", plan_id=r["plan_id"], confirm=True)["version"]
    assert mcp("status")["connected"] and mcp("readback", against_version=v)["identical"]
    assert mcp("analyze")["centres"][0]["centre"] == "D locrian"
    lane = len(mcp.fake.tracks)
    for op_, a in [("generate_harmony", {"prompt": "Gothic Ambient 16 bars D Aeolian"}), ("harmonize_melody", {"track": "Lead Melody"}), ("generate_variations", {}), ("generate_melody", {}), ("generate_bass", {"kind": "drone"}),
                   ("generate_bass", {"kind": "berlin_sequence"}), ("generate_sequence", {}), ("generate_motion", {"kind": "choir_upper"}), ("generate_motion", {"kind": "ostinato"}), ("voice_leading", {"mode": "dark_choir"}),
                   ("generate_counterpoint", {"count": 2}), ("generate_counterpoint", {"kind": "canon"}), ("generate_counterpoint", {"kind": "species2"}), ("reharmonize", {"from_bar": 9, "to_bar": 16})]:
        p = mcp(op_, **a)
        assert p["status"] == "PLAN_ONLY" and p["plan_id"], op_
    assert mcp("suggest_chords")["suggestions"] and mcp("route_midi")["available"] and mcp("capabilities")["host"] == "standalone"
    m = mcp("plan_modulation", to_root="G", to_mode="locrian", from_root="D", from_mode="locrian", extra_kinds=["common_chord", "direct"])
    assert mcp("preview_modulation", plan_id=m["plan_id"], variant="abyssal")["chords"]
    assert len(mcp.fake.tracks) == lane, "planning wrote nothing"
    assert mcp("disconnect")["connected"] is False


def test_common_mistakes_get_a_clear_answer(mcp):
    mcp("connect")
    with pytest.raises(ValueError, match="empty"):
        mcp("suggest_chords")
    with pytest.raises(KeyError, match="no plan"):
        mcp("apply_arrangement", plan_id="nope")
    r = mcp("compose", prompt="Dark Ambient 16 bars D Phrygian")
    with pytest.raises(KeyError, match="no variant"):
        mcp("apply_modulation", plan_id=r["plan_id"], variant="seamless")
    with pytest.raises(ValueError):
        mcp("generate_counterpoint", kind="species9")


# ------------------------------------------------------------------ sounds and mixer
def _voices(mcp, *names):
    mcp("connect")
    for i, n in enumerate(names):
        assert registry.call("scaler_create_track", {"name": n, "notes": [{"pitch": 60 + i, "start": 4.0 * j, "duration": 2, "velocity": 70} for j in range(4)], "confirm": True})["status"] == "VERIFIED_IN_SCALER"


def test_sounds_are_shown_planned_chosen_and_read_back(mcp):
    _voices(mcp, "Lead Melody", "Counterpoint I")
    f = mcp.fake
    r = mcp("set_sounds")
    assert r["now"]["SIE Lead Melody"] == {"sound": "Felt Piano", "volume_db": 0, "pan": 0} and sum(map(len, r["internal_sounds"].values())) == 50
    ask = dict(sounds={"Main Track": "choir", "Lead Melody": "Wide Pad", "Counterpoint I": "808 Bass"}, volumes_db={"Lead Melody": -6}, pans={"Counterpoint I": -20})
    p = mcp("set_sounds", **ask)
    assert p["status"] == "PLAN_ONLY" and "sound" not in f.tracks[1] and f.sounds is None
    r = mcp("set_sounds", **ask, confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and r["other_tracks_unchanged"] and f.sounds is None, r
    assert [t["sound"] for t in f.tracks] == ["Choir", "Wide Pad", "808 Bass"] and f.tracks[1]["volume"] == -6 and f.tracks[2]["pan"] == -20
    assert r["before"]["SIE Lead Melody"]["sound"] == "Felt Piano", "the way back"


def test_every_internal_sound_is_reached(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    every = [x for v in ad.SOUNDS.values() for x in v]
    for x in every + every[::-1] + ["Substantial", "Celestial Existence"]:  # the list opens scrolled to the present sound (measured)
        assert a.set_sound("Main Track", x)["sound"] == x


def test_wrong_sound_or_track_is_refused(mcp):
    _voices(mcp, "Lead Melody")
    with pytest.raises(ValueError, match="internal sounds"):
        mcp("set_sounds", sounds={"Lead Melody": "Theremin"}, confirm=True)
    with pytest.raises(KeyError, match="no track"):
        mcp("set_sounds", sounds={"Bagpipe": "Choir"}, confirm=True)
    with pytest.raises(ValueError, match="out of range"):
        mcp("set_sounds", volumes_db={"Lead Melody": 40}, confirm=True)


def test_another_order_of_sounds_is_not_reported_as_success(mcp):
    _voices(mcp, "Lead Melody")
    mcp.fake.wrong_sounds = True
    r = mcp("set_sounds", sounds={"Lead Melody": "Choir"}, confirm=True)
    assert r["status"] == "FAILED" and "Choir" in r["problems"]["SIE Lead Melody"] and r["after"]["SIE Lead Melody"]["sound"] == "Brass Ensemble"


def test_an_edited_voice_keeps_its_sound(mcp):
    _voices(mcp, "Lead Melody", "Counterpoint I")
    mcp("set_sounds", sounds={"Lead Melody": "Wood Ensemble"}, volumes_db={"Lead Melody": -3.5}, pans={"Lead Melody": 15}, confirm=True)
    r = mcp("edit_track", track="Lead Melody", from_bar=2, to_bar=2, operation="transpose", semitones=12, confirm=True)
    t = next(t for t in mcp.fake.tracks if t["name"] == r["edited_track"])
    assert r["status"] == "VERIFIED_IN_SCALER" and r["sound"]["carried_over"] and (t["sound"], t["volume"], t["pan"]) == ("Wood Ensemble", -3.5, 15)


def test_a_plugin_as_sound_cannot_be_carried_over_but_the_edit_stands(mcp):
    _voices(mcp, "Lead Melody")
    mcp.fake.tracks[1]["sound"] = "Kontakt 8"
    r = mcp("edit_track", track="Lead Melody", from_bar=2, to_bar=2, operation="transpose", semitones=12, confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and not r["sound"]["carried_over"] and r["sound"]["wanted"]["sound"] == "Kontakt 8"


# ------------------------------------------------------------------ listening to the audio
SONG = {"SIE Drone": [(38, 0, 32, 62)] + [(38, 32, 32, 62)], "SIE Lead Melody": [(77 + i % 3, 8 + 4.0 * i, 3.5, 66) for i in range(14)], "SIE Counterpoint I": [(57 + i % 2, 8 + 8.0 * i, 7.5, 72) for i in range(7)]}


def _song(mcp, monkeypatch, **sounds):
    """The case of 2026-12-24: every fader at 0 dB, chords with velocity 110 again in every bar."""
    f = mcp.fake
    f.tempo = 60.0
    f.tracks[0]["notes"] = [Note(p, 4.0 * i, 4.0, 110) for i in range(16) for p in (38, 57, 65, 77)]
    for n, v in SONG.items():
        f.user_track(n, [Note(*x) for x in [(p, float(a), float(d), w) for p, a, d, w in v]])
    for t in f.tracks:
        t.update(sounds.get(t["name"].replace("SIE ", "").replace(" ", "_"), {}))
    monkeypatch.setattr(ops, "LISTEN", True)
    mcp("connect")
    return f


OLD_LOOK = {"Main_Track": {"sound": "Choir"}, "Drone": {"sound": "Ethereal Wonders"}, "Lead_Melody": {"sound": "Felt Piano"}, "Counterpoint_I": {"sound": "Wood Ensemble"}}


def test_a_masked_melody_is_found_and_the_way_out_works(mcp, monkeypatch):
    f = _song(mcp, monkeypatch, **OLD_LOOK)
    f.tracks[3]["solo"] = True  # the user's own switch
    r = mcp("check_balance")
    lead = r["tracks"]["SIE Lead Melody"]
    assert not r["ok"] and not lead["heard"] and lead["above_the_rest_db"] < -5 and lead["notes_fall_db"] > 12, r
    assert r["tracks"]["SIE Drone"]["pulses_per_minute"] > 50 and r["suggestion"] == {"sounds": {"SIE Lead Melody": "Dusty Nostalgia", "SIE Drone": "Dream On"}}
    assert [bool(t.get("solo")) for t in f.tracks] == [False, False, False, True] and not any(t.get("mute") for t in f.tracks), "switches are put back"
    assert not list((mcp.svc._sie_session().folder / "audio").glob("*")), "large files do not stay"
    f.tracks[3]["solo"] = False
    r = mcp("set_sounds", **r["suggestion"], confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and "notes_fall_db" not in r["balance"]["tracks"]["SIE Lead Melody"] and "suggestion" in r["balance"], r["balance"]
    v = r["balance"]["suggestion"]["volumes_db"]
    assert v["SIE Lead Melody"] > v["Main Track"] and r["balance"]["suggestion"]["enough"]
    r = mcp("set_sounds", volumes_db=v, confirm=True)["balance"]
    assert r["ok"] and all(t.get("heard", True) for t in r["tracks"].values()), r
    assert r["tracks"]["Main Track"]["part"] == "background" and "suggestion" not in r


def test_one_voice_is_measured_against_the_rest(mcp, monkeypatch):
    f = _song(mcp, monkeypatch, **OLD_LOOK)
    f.tracks[1]["mute"] = True
    r = mcp("check_balance", tracks=["Lead Melody"])
    assert list(r["tracks"]) == ["SIE Lead Melody"] and not r["ok"] and f.audio_exports == 2 and r["muted_tracks_left_out"] == ["SIE Drone"]
    assert r["suggestion"]["sounds"] == {"SIE Lead Melody": "Dusty Nostalgia"} and [bool(t.get("mute")) for t in f.tracks] == [False, True, False, False]


def test_a_new_voice_and_an_edited_one_are_heard_at_once(mcp, monkeypatch):
    f = _song(mcp, monkeypatch, **{**OLD_LOOK, "Lead_Melody": {"sound": "Dusty Nostalgia", "volume": 8.0}})
    r = registry.call("scaler_create_track", {"name": "Counterpoint II", "notes": [{"pitch": 50, "start": 8.0 * i, "duration": 6, "velocity": 50} for i in range(8)], "confirm": True})
    assert r["status"] == "VERIFIED_IN_SCALER" and not r["balance"]["ok"] and list(r["balance"]["tracks"]) == ["SIE Counterpoint II"]
    r = mcp("edit_track", track="Counterpoint II", from_bar=1, to_bar=2, operation="transpose", semitones=2, confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and list(r["balance"]["tracks"]) == [r["edited_track"]]
    n = f.audio_exports
    assert "balance" not in mcp("set_sounds", volumes_db={"Lead Melody": 7}, confirm=True, check_sound=False) and f.audio_exports == n


def test_a_failed_measurement_does_not_undo_the_proof(mcp, monkeypatch):
    f = _song(mcp, monkeypatch, **OLD_LOOK)
    f.audio_fails = True
    r = mcp("set_sounds", sounds={"Lead Melody": "Choir"}, confirm=True)
    assert r["status"] == "VERIFIED_IN_SCALER" and r["balance"]["measured"] is False and "file" in r["balance"]["why"]
    assert not any(t.get("solo") for t in f.tracks) and f.export is None


@pytest.mark.parametrize("name,role,part", [("Main Track", "harmony", "background"), ("SIE Lead Melody 2", "melody", "lead"), ("SIE Counterpoint II", "counterpoint2", "voice"), ("My Theme", "melody", "lead"), ("SIE Drone 3", "drone", "background"),
                                            ("SIE Berlin Sequence I", "sequence1", "voice"), ("Flute", "voice", "voice")])
def test_part_of_a_track_is_known_by_its_name(name, role, part):
    assert listening.role_of(name, [Note(60, 0, 1, 80)]) == role and listening.kind(role) == part


@pytest.mark.skipif(os.name != "nt", reason="the worker is PowerShell")
def test_a_project_named_after_scaler_is_not_taken_for_its_window():
    text = (Path(ad.__file__).parent / "uia_worker.ps1").read_text(encoding="utf-8-sig")
    f = next(line for line in text.splitlines() if line.startswith("function Test-MainTitle"))
    titles = {"Cubase Pro Project - Scaler test": True, "Cubase Pro Project - Untitled1": True, "Scaler test - REAPER v7.52": True, "01 - Scaler 3": False, "VST3i: Scaler 3 (Scaler Music) - Track 1": False, "Scaler": False}
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f + "; " + "; ".join(f"[bool](Test-MainTitle '{x}')" for x in titles)], capture_output=True, text=True, timeout=60).stdout.split()
    assert out == [str(v) for v in titles.values()]
