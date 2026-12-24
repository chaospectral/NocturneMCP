"""Nocturne has one host: nothing of REAPER is left in code, scripts and tool texts. The history (CHANGELOG, origin notes) may name it."""
import re
from pathlib import Path

import pytest

from nocturne import registry
from nocturne.config import Config
from nocturne.gateway import server

ROOT = Path(__file__).resolve().parents[1]
WORDS = re.compile(r"reaper|jsfx|cockos|CUBASE_LOCK|\brpp\b|\bsws\b", re.I)
ORIGIN = re.compile(r"Fork of RMIM|separate project from RMIM|two REAPER effects of RMIM")


def test_no_reaper_in_code_and_scripts():
    bad = []
    for d in ("src", "scripts", "setup", "tools"):
        for f in (ROOT / d).rglob("*"):
            if f.suffix in (".py", ".ps1", ".cmd", ".json", ".md", ".txt") and "egg-info" not in str(f):
                bad += [f"{f.name}:{i}" for i, ln in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1) if WORDS.search(ln) and not ORIGIN.search(ln)]
    assert not bad


def test_tool_texts_name_no_missing_operation(tmp_path):
    srv, _ = server.build(Config(home=str(tmp_path)))
    text = server.INSTRUCTIONS + Path(server.__file__).read_text(encoding="utf-8") + " ".join(s.summary for s in registry.REGISTRY.values())
    known = set(registry.REGISTRY) | {"nocturne_search_capabilities", "nocturne_describe", "nocturne_call"}
    heads = {n.split("_")[0] for n in registry.REGISTRY} - {"automation", "bassline", "midi", "memory", "nocturne", "melody", "rhythm", "audio", "sequence", "scaler", "guitar", "project"}
    named = {w for w in re.findall(r"\b[a-z]+(?:_[a-z0-9]+)+\b", text) if w.split("_")[0] in heads}
    left = {w for w in named - known if not any(k.startswith(w) for k in known)}
    assert not left - {"cubase_track", "cubase_steps", "cubase_live", "plugin_id", "composition_only", "sound_test"}, left


@pytest.mark.parametrize("old", ["project_push_to_reaper", "audio_render", "palette_probe", "production_capture", "arranger_edit_reaper"])
def test_reaper_operations_are_gone(tmp_path, old):
    server.build(Config(home=str(tmp_path)))
    assert old not in registry.REGISTRY


def test_scaler_is_not_loaded_blindly(tmp_path):
    """The user opens Scaler in Cubase; no operation may promise to do it."""
    server.build(Config(home=str(tmp_path)))
    assert not [n for n in registry.REGISTRY if n.startswith("scaler_") and "load_plugin" in n]
