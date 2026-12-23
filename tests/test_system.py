"""Integration-level tests without REAPER: IR, SMF round trip, arrangement, export, audio DSP, memory, transactions,
MCP contract (FakeTransport stands in for REAPER and is never reported as a REAPER test)."""
import asyncio
import json
import math

import numpy as np
import pytest

from rmim.audio.analysis import adsr, analyze_signal, loudness, masking, pitch_track, true_peak
from rmim.compose.arrangement import arrangement_analysis, compose_piece, generate_transition, suggest_transitions
from rmim.ir.model import Project, TempoMap, TempoPoint, TimeSig
from rmim.midi import smf


@pytest.fixture(scope="module")
def piece():
    return compose_piece(title="Test Cathedral", style="ritual_ambient", root="D", mode="phrygian", tempo=60, seed=7,
                         sections=[{"name": "Intro", "function": "intro", "bars": 8}, {"name": "Theme", "function": "theme_a", "bars": 8},
                                   {"name": "Descent", "function": "development", "bars": 8, "root": "A"},
                                   {"name": "Return", "function": "reprise", "bars": 8}])


def test_tempo_map_ramps_and_bars():
    tm = TempoMap(points=[TempoPoint(beat=0, bpm=60, ramp=True), TempoPoint(beat=8, bpm=120)], time_sigs=[TimeSig(bar=1, num=4, den=4), TimeSig(bar=3, num=3, den=4)])
    exact = 60 / ((120 - 60) / 8) * math.log(120 / 60)
    assert abs(tm.beats_to_seconds(8) - exact) < 1e-9
    assert abs(tm.seconds_to_beats(tm.beats_to_seconds(5.3)) - 5.3) < 1e-6
    assert tm.bar_to_beat(3) == 8 and tm.bar_to_beat(4) == 11
    assert tm.beat_to_bar(9.0) == (3, 1.0)
    assert tm.ramp_approximation_error(.25) < 30


def test_compose_piece_structure(piece):
    roles = {t.role for t in piece.tracks}
    assert {"drone", "pad", "lead", "counter", "harmony_guide"} <= roles
    assert len(piece.blocks) == 4 and piece.modulations
    a = arrangement_analysis(piece)
    assert [s["block"] for s in a["sections"]] == ["Intro", "Theme", "Descent", "Return"]
    # the arrangement is not one pattern copied everywhere
    lead = next(t for t in piece.tracks if t.role == "lead")
    assert len({c.content_hash() for c in lead.clips}) == len(lead.clips)


def test_transitions(piece):
    s = suggest_transitions(piece, "Theme", "Descent")
    kinds = [o["kind"] for o in s["options"]]
    assert "pivot_chord" in kinds and "reverb_tail" in kinds
    for o in s["options"]:
        assert {"logic", "duration_bars", "contrast", "midi_parts", "automation", "emotional_effect"} <= set(o)
    r = generate_transition(piece.model_copy(deep=True), "Theme", "Descent", "pedal_tone")
    assert r["created"]


def test_smf_roundtrip_exact(piece, tmp_path):
    from rmim.reaper.sync import _dedupe_overlaps
    out = smf.export_project(piece, tmp_path / "full.mid")
    back = smf.read_smf(out["path"])
    by = {t["name"]: t for t in back["tracks"]}
    for t in piece.tracks:
        planned = [{"pitch": n.pitch, "start": c.start + n.start, "duration": n.duration, "velocity": n.velocity, "channel": n.channel}
                   for c in t.clips for n in c.notes]
        cmp_ = smf.compare_notes(_dedupe_overlaps(planned), by[t.name]["notes"], tol_beats=1.01 / smf.PPQ)
        assert cmp_["exact"], (t.name, cmp_)
    assert back["tempo"][0]["bpm"] == 60
    assert len([m for m in back["markers"] if m["type"] == "marker" and not m["text"].endswith("END")]) == 4


def test_cubase_export_full_hybrid(piece, tmp_path):
    from rmim.export.cubase import export, incremental_diff
    r = export(piece, tmp_path, "FULL_HYBRID")
    assert r["verification"]["level"] == "EXPORT_VERIFIED", [c for c in r["verification"]["checks"] if not c["passed"]]
    man = json.loads((tmp_path / "Test_Cathedral_Cubase_Export" / "project_manifest.json").read_text())
    assert any(f["kind"] == "dawproject" and f["xsd_valid"] for f in man["files"])
    p2 = piece.model_copy(deep=True)
    p2.tracks[0].clips[0].notes[0].velocity = 11
    d = incremental_diff(man, p2)
    assert d["changed"] and not d["removed"]


@pytest.mark.parametrize("mode", ["COMPOSITION_ONLY", "SELECTED_TRACKS", "SELECTED_REGIONS", "SOUND_DESIGN", "NATIVE_INTERCHANGE"])
def test_cubase_export_modes(piece, tmp_path, mode):
    from rmim.export.cubase import export
    r = export(piece, tmp_path, mode, tracks=["Lead"] if mode == "SELECTED_TRACKS" else None, regions=["Theme"] if mode == "SELECTED_REGIONS" else None)
    assert r["verification"]["level"] in ("EXPORT_VERIFIED",)


def test_import_assistant(piece, tmp_path):
    from rmim.export import import_assistant
    from rmim.export.cubase import export
    r = export(piece, tmp_path, "COMPOSITION_ONLY")
    assert import_assistant.main([r["root"], "--vst3-dirs", str(tmp_path)]) == 0


# ------------------------------------------------------------------------------- audio
SR = 48000


def _tone(f, secs, amp=.1, sr=SR):
    t = np.arange(int(secs * sr)) / sr
    return (amp * np.sin(2 * np.pi * f * t))[:, None]


def test_loudness_reference_values():
    x = _tone(997, 5)
    assert abs(loudness(x, SR)["integrated_lufs"] - (-23.01)) < .1
    assert abs(loudness(np.hstack([x, x]), SR)["integrated_lufs"] - (-20.0)) < .1
    assert abs(true_peak(x) - (-20.0)) < .1


def test_adsr_and_pitch():
    t = np.arange(SR * 5) / SR
    env = np.minimum(t / .5, 1.0)
    env[t > 3] = np.exp(-(t[t > 3] - 3) * 4.6)
    y = (.5 * env * np.sin(2 * np.pi * 220 * t))[:, None]
    e = adsr(y, SR, 0, 3)
    assert abs(e["attack_s"] - .4) < .05 and abs(e["release_s"] - 1.0) < .08
    assert abs(pitch_track(y, SR)["f0_hz"] - 220) < 1


def test_masking_detects_overlap():
    a, b, c = _tone(200, 3), _tone(210, 3), _tone(5000, 3)
    assert masking(a, b, SR)["masking_index"] > masking(a, c, SR)["masking_index"]


def test_master_preview(tmp_path):
    import soundfile as sf
    from rmim.audio.mixing import master_preview
    x = np.hstack([_tone(110, 6, .05), _tone(110, 6, .05)])
    x[SR:SR + 100] = .9
    sf.write(tmp_path / "m.wav", x, SR, subtype="FLOAT")
    r = master_preview(tmp_path / "m.wav", tmp_path / "p.wav", "dark_ambient")
    assert r["after"]["true_peak_dbtp"] <= -0.9
    assert abs(r["after"]["integrated_lufs"] - r["target_lufs"]) < 2.5


def test_timbre_profile_from_synthetic_render(tmp_path):
    import soundfile as sf
    from rmim.audio.timbre import profile_from_render, test_plan
    plan = test_plan((48, 72), 120, gap_s=2, long_s=1.5)
    sig = np.zeros(int((plan["length_s"] + 1) * SR))
    for n in plan["notes"]:
        s = int(n["start"] * .5 * SR)
        d = int(n["duration"] * .5 * SR)
        L = d + int(1.0 * SR)
        t = np.arange(L) / SR
        env = np.minimum(t / .3, 1.0)
        env[d:] *= np.exp(-(t[d:] - d / SR) * 6)
        f = 440 * 2 ** ((n["pitch"] - 69) / 12)
        sig[s:s + L] += (n["velocity"] / 127) * .2 * env * np.sin(2 * np.pi * f * t)
    sf.write(tmp_path / "r.wav", np.stack([sig, sig * .95], 1), SR, subtype="FLOAT")
    prof = profile_from_render(str(tmp_path / "r.wav"), plan, "synthetic pad")
    assert .15 < prof["attack_s"] < .4 and prof["pitched"]
    assert prof["velocity_response"]["velocity_sensitive"]


# ------------------------------------------------------------------------------- memory / tx / bridge / MCP
def test_memory_refuses_secrets(tmp_path):
    from rmim.memory.store import ProjectMemory
    m = ProjectMemory(tmp_path / "m.sqlite")
    m.remember("p1", "concept", "concept", "cold cathedral")
    with pytest.raises(ValueError):
        m.remember("p1", "note", "x", "api_key: sk-abcdefghijklmnopqrstuvwxyz")
    m.remember("p1", "harmony_decision", "Theme", ["Dm", "Eb"], reason="phrygian colour")
    m.remember("p1", "harmony_decision", "Theme", ["Dm", "Gm"], reason="darker")
    assert m.recall("p1", "harmony_decision")[0]["value"] == ["Dm", "Gm"]
    assert len(m.recall("p1", "harmony_decision", include_history=True)) == 2


def test_bridge_fake_push_verify_and_rollback(piece, tmp_path):
    from rmim.reaper.bridge import Bridge, FakeTransport
    from rmim.reaper.sync import push_project
    from rmim.tx.manager import TransactionManager
    ft = FakeTransport()
    b = Bridge(ft, timeout_s=5, lua_ops_path="x.lua")
    tm = TransactionManager(b, tmp_path / "bk")
    tx = tm.begin("push")
    p = piece.model_copy(deep=True)
    res = tm.step("push", lambda: push_project(b, p, new_tab=True, region_prefix="RMIM: "),
                  lambda r: {"op": "delete_tracks", "args": {"guids": [t["guid"] for t in r["pushed"]["tracks"]]}})
    tm.commit()
    assert res["verification"]["level"] == "MIDI_VERIFIED"
    assert all(t.reaper_guid for t in p.tracks)
    n_before = len(ft.tracks)
    rb = tm.undo()
    assert rb["transaction"]["state"] == "rolled_back" and n_before > 0 and len(ft.tracks) == 0


def test_bridge_error_is_structured():
    from rmim.reaper.bridge import Bridge, BridgeError, FakeTransport
    ft = FakeTransport()
    b = Bridge(ft, timeout_s=2, lua_ops_path="x.lua")
    ft.fail_next = "NO_TARGET_TRACK"
    with pytest.raises(BridgeError) as e:
        b.send("set_track_volume", {"target_track_name": "x", "volume_db": -3})
    assert e.value.code == "NO_TARGET_TRACK" and e.value.may_have_executed


def test_mcp_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("RMIM_HOME", str(tmp_path))
    from rmim import registry
    from rmim.config import Config
    from rmim.gateway.server import build
    server, svc = build(Config(home=str(tmp_path), reaper_daemon_root=None))
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {"rmim_call", "rmim_search_capabilities", "rmim_describe", "composition_generate", "cubase_export_project"} <= names
    assert len(names) < 80  # context stays compact
    spec_names = ["project_get_state", "harmony_harmonize_melody", "counterpoint_generate_timbre_aware", "midi_enable_white_keys_mode",
                  "plugin_scan_capabilities", "sound_design_refine_patch", "audio_detect_masking", "reference_extract_style_profile",
                  "scaler_configure_routing", "automation_generate_evolution", "mastering_create_preview", "cubase_export_incremental",
                  "verify_midi", "workflow_create_complete_composition"]
    for n in spec_names:
        assert n in registry.REGISTRY, n
        registry.REGISTRY[n].schema()
    r = registry.call("harmony_detect_scale", {"notes": [{"pitch": 62, "start": 0, "duration": 4}, {"pitch": 63, "start": 4, "duration": 1}]})
    assert r and "mode" in r[0]
    out = registry.call("composition_generate", {"title": "Contract", "style": "dungeon_synth", "bars": 16, "seed": 3})
    assert out["summary"]["blocks"]
    err = asyncio.run(server.call_tool("project_push_to_reaper", {}))
    assert "error" in str(err)  # no bridge configured -> structured error, not a crash
