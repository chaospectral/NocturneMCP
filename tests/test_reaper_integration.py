"""REAL REAPER integration tests (Windows, REAPER running with reaper-daemon). Run: pytest -m reaper
They open a NEW project tab and never touch other tabs. Only third-party VST3: RMIM_TEST_INSTRUMENT (default Padshop, it sounds without a preset)."""
import os
import time

import pytest

pytestmark = pytest.mark.reaper


@pytest.fixture(scope="module")
def svc():
    from rmim.config import Config
    from rmim.service_ext import RMIMServiceExt
    s = RMIMServiceExt(Config.load())
    if s.bridge is None or not s.bridge.health()["connected"]:
        pytest.skip("REAPER bridge not connected")
    return s


@pytest.fixture(scope="module")
def instrument(svc):
    want = os.environ.get("RMIM_TEST_INSTRUMENT", "Padshop")
    names = [p["raw"].partition(" || ")[0] for p in svc.plugin_scan(True, want)["plugins"] if p.get("format") == "VST3"]
    if not names:
        pytest.skip(f"no VST3 instrument named {want}")
    return names[0]


def test_push_compose_and_verify_midi(svc, instrument):
    svc.composition_generate(title="RMIM integration", style="dungeon_synth", root="D", mode="dorian", tempo=90, bars=16, seed=4)
    r = svc.project_push_to_reaper(new_tab=True, instruments={"lead": instrument, "pad": instrument})
    assert r["verification"]["level"] == "MIDI_VERIFIED", r["verification"]


def test_second_push_makes_no_copies(svc):
    n = len(svc.bridge.lua("project_info")["tracks"])
    r = svc.project_push_to_reaper(new_tab=False)
    assert len(svc.bridge.lua("project_info")["tracks"]) == n
    assert r["verification"]["level"] == "MIDI_VERIFIED"
    svc.transaction_undo()


def test_silent_tracks_are_reported(svc):
    r = svc.verify_tracks_audible()
    names = {s["name"] for s in r["silent"]}
    assert "Lead" not in names and "Pad" not in names and names  # the other tracks have no instrument


def test_param_set_verify_and_restore(svc):
    lead = svc.project.track("Lead")
    fx = svc.bridge.lua("project_info")["tracks"][[t.role for t in svc.project.tracks].index("lead")]["fx"][0]
    i = 1  # Padshop ignores some parameters set by the host (0, 4, 5); 1 = Master Tune works
    before = svc.plugin_get_parameters(lead.reaper_guid, fx["guid"])["params"][i]["normalized"]
    v = svc.verify_change(lead.reaper_guid, fx["guid"], [{"index": i, "normalized": .3}])
    assert v["level"] == "STATE_VERIFIED"
    svc.plugin_set_parameters(lead.reaper_guid, fx["guid"], [{"index": i, "normalized": before}])


def test_render_and_analyze(svc):
    lead = svc.project.track("Lead")
    r = svc.audio_render([lead.reaper_guid], 0, 16, 1.0, label="it_lead")
    files = [f["path"] for f in r["files"] if f.get("bytes")]
    assert files
    a = svc.verify_audio(files[0])
    assert a["level"] == "AUDIO_VERIFIED"


def test_export_package(svc):
    r = svc.cubase_export_project("FULL_HYBRID")
    assert r["verification"]["level"] == "EXPORT_VERIFIED"


def test_rollback_removes_pushed_tracks(svc):
    n = len(svc.bridge.lua("project_info")["tracks"])
    svc.transaction_undo()
    assert len(svc.bridge.lua("project_info")["tracks"]) < n
