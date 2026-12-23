"""0.4.8 audit: no Rea*, no JSFX, only third-party VST3 through any Lua operation."""
import pytest

pytest.importorskip("lupa")
from test_048_push import REASYNTH, svc  # noqa: E402,F401


@pytest.mark.parametrize("name", [REASYNTH, "ReaSynth", "VST: ReaEQ (Cockos)", "JS: RMIM/RMIM_ScaleMapper", "RMIM_ScaleMapper", "VSTi: Falcon (UVI)"])
def test_lua_refuses_cockos_jsfx_and_non_vst3(svc, name):
    b = svc.bridge
    svc.project_push_to_reaper(new_tab=True)
    with pytest.raises(Exception, match="FX_NOT_ALLOWED"):
        b.lua("fx_add", track=b.tracks()[0].guid, name=name)
    assert not b.tracks()[0].fx or len(list(b.tracks()[0].fx.values())) == 0


def test_push_refuses_forbidden_instrument_before_changing_anything(svc):
    with pytest.raises(Exception, match="FX_NOT_ALLOWED"):
        svc.project_push_to_reaper(new_tab=True, instruments={"lead": REASYNTH})
    assert svc.bridge.names() == []


def test_third_party_names_starting_with_rea_are_allowed(svc):
    b = svc.bridge
    b.M.installed["VST3i: Reaktor 6 (Native Instruments)"] = "VST3i"
    svc.project_push_to_reaper(new_tab=True)
    assert b.lua("fx_add", track=b.tracks()[0].guid, name="VST3i: Reaktor 6 (Native Instruments)")["index"] == 0
