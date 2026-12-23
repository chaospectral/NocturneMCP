"""Scaler Intelligence Engine: adapter, session and MCP operations against an in-memory Scaler (tests/scaler_fake.py)."""
import pytest
from scaler_fake import FakePlayer, FakeScaler

from rmim import registry
from rmim.config import Config
from rmim.gateway.server import build
from rmim.scaler import adapter as ad
from rmim.scaler import capabilities, midi_io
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
    return Clock


def rig(tmp_path, quick, **kw):
    f = FakeScaler(**kw)
    a = ScalerAdapter(f, FakePlayer(f), quick.sleep)
    a.attach()
    return f, a, Session(a, tmp_path, "MusicAI Keys")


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


def test_delete_checks_the_name(tmp_path, quick):
    f, a, s = rig(tmp_path, quick)
    f.user_track("Mine", CPT)
    with pytest.raises(SyncLost, match="nothing was deleted"):
        a.delete_track(1, "SIE Lead Melody")
    assert len(f.tracks) == 2


def test_in_a_daw_rollback_removes_only_sie_tracks(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase16")
    f.user_track("Mine", CPT)
    r = s.apply(chords=CH, tracks={"melody": MEL}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER"
    b = s.rollback(r["base_version"])
    assert b["status"] == "VERIFIED_IN_SCALER" and [t["name"] for t in f.tracks] == ["Main Track", "Mine"] and "removed" in b["method"]


def test_daw_window_is_found_while_cubase_hides_it(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    assert a.target["hidden"] and not a.target["standalone"] and not f.fronted, "found, read, and the previous window is back"
    assert a.state()["page"] == "arrange" and not f.fronted


def test_daw_sync_is_off_only_while_recording(tmp_path, quick):
    f, a, s = rig(tmp_path, quick, process="Cubase 16")
    f.daw_sync = True
    r = s.apply(chords=CH, tracks={"melody": MEL}, tempo=60)
    assert r["status"] == "VERIFIED_IN_SCALER" and r["tracks"]["melody"]["attempts"] == 1, "also the note on the very first beat"
    assert f.daw_sync and "DAW" in r["tempo_note"] and "notes" not in r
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
    assert v.notes == [[]] and Session.stored(tmp_path)[0].notes == [[]]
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
generate_sequence generate_motion plan_modulation preview_modulation apply_modulation create_sketch create_track edit_track apply_arrangement route_midi readback export_midi verify rollback compose doctor""".split()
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


def test_export_is_not_called_a_change(mcp):
    mcp("connect")
    assert mcp("export_midi")["status"] == "EXPORTED_MIDI_ONLY"


def test_matrix_in_a_daw_claims_nothing_unproved(tmp_path):
    m = capabilities.matrix(tmp_path, "Cubase16")["operations"]
    assert all(r["read"] in (None, "MANUAL", "UNSUPPORTED") and r["write"] in (None, "MANUAL", "UNSUPPORTED") for r in m.values())
    capabilities.record(tmp_path, "Cubase16", "3.4.0", "main_track_chords", "read", capabilities.NATIVE)
    assert capabilities.matrix(tmp_path, "Cubase16")["operations"]["main_track_chords"]["read"] == "NATIVE_VERIFIED"
    c = capabilities.matrix(tmp_path, "Cubase 16")["operations"]  # measured there
    assert c["user_track_notes"]["write"] == "MIDI_VERIFIED" and c["sketch_lanes"]["write"] == "MANUAL" and c["full_state_backup"]["write"] == "MANUAL"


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