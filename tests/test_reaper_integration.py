"""REAL REAPER integration tests (Windows, REAPER running with reaper-daemon). Run: pytest -m reaper
They open a NEW project tab and never touch other tabs."""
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


def test_push_compose_and_verify_midi(svc):
    svc.composition_generate(title="RMIM integration", style="dungeon_synth", root="D", mode="dorian", tempo=90, bars=16, seed=4)
    r = svc.project_push_to_reaper(new_tab=True, instruments={"lead": "ReaSynth", "pad": "ReaSynth"})
    assert r["verification"]["level"] == "MIDI_VERIFIED", r["verification"]


def test_param_set_verify_and_restore(svc):
    lead = svc.project.track("Lead")
    fx = svc.plugin_load(lead.reaper_guid, "ReaEQ")
    before = svc.plugin_get_parameters(lead.reaper_guid, fx["guid"])["params"][0]["normalized"]
    v = svc.verify_change(lead.reaper_guid, fx["guid"], [{"index": 0, "normalized": .3}])
    assert v["level"] == "STATE_VERIFIED"
    svc.plugin_set_parameters(lead.reaper_guid, fx["guid"], [{"index": 0, "normalized": before}])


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
