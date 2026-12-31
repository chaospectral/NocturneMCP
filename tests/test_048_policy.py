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


@pytest.mark.parametrize("scaler", [False, True])
def test_tool_texts_name_no_missing_operation(tmp_path, scaler):
    srv, _ = server.build(Config(home=str(tmp_path), scaler_enabled=scaler))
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
    server.build(Config(home=str(tmp_path), scaler_enabled=True))
    assert not [n for n in registry.REGISTRY if n.startswith("scaler_") and "load_plugin" in n]


def _seen(srv):
    """What a client gets from the server: tools with their texts, and prompts."""
    import asyncio
    tools, prompts = asyncio.run(srv.list_tools()), asyncio.run(srv.list_prompts())
    return {t.name: t.description or "" for t in tools}, {p.name for p in prompts}


def test_scaler_is_off_by_default(tmp_path):
    srv, svc = server.build(Config(home=str(tmp_path)))
    tools, prompts = _seen(srv)
    assert not [n for n in registry.REGISTRY if n.startswith("scaler_")] and "scaler" not in prompts and not [n for n in tools if n.startswith("scaler_")]
    texts = server.instructions(svc.cfg.scaler_enabled) + " ".join(tools.values()) + " ".join(s.summary for s in registry.REGISTRY.values())
    assert "scaler_" not in texts and not registry.search("scaler_compose")
    for f in (registry.call, registry.get):
        with pytest.raises(KeyError, match="scaler_enabled"):
            f("scaler_connect")
    with pytest.raises(KeyError, match="unknown operation"):
        registry.call("no_such_thing")
    assert "38 operations" in svc.project_get_capabilities()["switched_off"]["scaler"]
    from nocturne.scaler import midi_io  # patterns, archives and the mix read MIDI with it
    assert midi_io.named_tracks


def test_scaler_can_be_switched_on(tmp_path):
    f = tmp_path / "nocturne.json"
    f.write_text('{"home": "%s", "scaler_enabled": true}' % tmp_path.as_posix())
    srv, svc = server.build(Config.load(f))
    tools, prompts = _seen(srv)
    assert len([n for n in registry.REGISTRY if n.startswith("scaler_")]) == 38 and "scaler" in prompts and "scaler_compose" in tools and not registry.OFF
    assert svc.project_get_capabilities()["switched_off"] == {}
