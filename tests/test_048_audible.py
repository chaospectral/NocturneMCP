"""0.4.8 audit: tracks that cannot be heard are reported after a push."""
import pytest

pytest.importorskip("lupa")
from test_048_push import FALCON, svc  # noqa: E402,F401


def silent(r):
    return {t["name"]: " ".join(t["reasons"]) for t in r["audibility"]["silent"]}


def test_track_without_instrument_is_reported(svc):
    s = silent(svc.project_push_to_reaper(new_tab=True, instruments={"lead": FALCON}))
    assert "Lead" not in s and "no instrument" in s["Pad"]


def test_missing_plugin_is_reported(svc):
    r = svc.project_push_to_reaper(new_tab=True, instruments={"lead": FALCON, "pad": "VST3i: Nope (X)"})
    assert "FX_NOT_FOUND" in silent(r)["Pad"] and r["audibility"]["ok"] is False


def test_intentionally_muted_chords_track_is_not_a_fault(svc):
    r = svc.project_push_to_reaper(new_tab=True, instruments={"lead": FALCON, "pad": FALCON})
    assert r["audibility"]["ok"] is True and r["audibility"]["silent"] == []
    assert r["audibility"]["audio_verified"] is False


@pytest.mark.parametrize("break_it, why", [
    ("t.fx[1].enabled = false", "bypassed"), ("t.fx[1].offline = true", "offline"), ("t.val.B_MUTE = 1", "muted"),
    ("t.val.D_VOL = 0", "volume"), ("for _, it in ipairs(t.items) do for _, n in ipairs(it.ev) do n.ch = 4 end end", "channel"),
    ("t.val.B_MAINSEND = 0", "output"), ("for _, it in ipairs(t.items) do it.ev = {} end", "no notes")])
def test_silent_reasons(svc, break_it, why):
    svc.project_push_to_reaper(new_tab=True, instruments={"lead": FALCON, "pad": FALCON})
    svc.bridge.L.eval("function(t) " + break_it + " end")(svc.bridge.tracks()[0])
    r = svc.verify_tracks_audible()
    assert why in {t["name"]: " ".join(t["reasons"]) for t in r["silent"]}["Lead"]
