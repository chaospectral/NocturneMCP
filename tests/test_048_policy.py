"""0.4.8 audit: no JSFX and no Cockos FX in the shipped code, scripts and tests."""
import re
from pathlib import Path

import pytest

from rmim.config import Config
from rmim.service_ext import RMIMServiceExt

ROOT = Path(__file__).resolve().parents[1]


def cfg(tmp_path, **kw):
    return Config(home=str(tmp_path), workspace=str(tmp_path / "ws"), library_roots=[], **kw)


def test_nothing_installs_or_loads_the_scale_mapper():
    for f in ["scripts/install.ps1", "scripts/update.ps1", "setup/bootstrap.ps1"]:
        assert not re.search(r"Copy-Item[^\n]*jsfx", (ROOT / f).read_text(encoding="utf-8-sig"), re.I), f


def test_operation_descriptions_do_not_promise_jsfx():
    for n in ("midi_enable_scale_lock", "midi_enable_white_keys_mode", "midi_enable_input_quantization"):
        d = getattr(RMIMServiceExt, n)._rmim_op.summary
        assert "blocked" in d.lower(), (n, d)


def test_blocked_live_modes_name_the_working_alternative(tmp_path):
    s = RMIMServiceExt(cfg(tmp_path), bridge=object())
    r = s.midi_enable_white_keys_mode("{T}", "D", "dorian")
    assert r["blocked"] and r["use_instead"] == ["midi_map_to_mode", "midi_quantize"]


def test_integration_tests_use_no_cockos_fx():
    assert not re.search(r"ReaSynth|ReaEQ|JS:", (ROOT / "tests/test_reaper_integration.py").read_text(encoding="utf-8"))


def test_scaler_is_loaded_by_exact_vst3_name(tmp_path):
    s = RMIMServiceExt(cfg(tmp_path), bridge=object())
    s.plugin_scan = lambda **k: {"plugins": [{"format": "VST", "raw": "VSTi: Scaler 3 (Scaler Music) || a.dll"},
                                             {"format": "VST3", "raw": "VST3i: Scaler 3 (Scaler Music) || b.vst3"}]}
    assert s._scaler_name() == "VST3i: Scaler 3 (Scaler Music)"
    s.plugin_scan = lambda **k: {"plugins": [{"format": "VST", "raw": "VSTi: Scaler 3 (Scaler Music) || a.dll"}]}
    with pytest.raises(ValueError, match="VST3"):
        s._scaler_name()
