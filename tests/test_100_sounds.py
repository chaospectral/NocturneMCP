"""Measured sounds: test MIDI, exported audio, palette, drums. The audio is synthesised here from the plan, as Cubase would play it."""
import json

import numpy as np
import pytest
import soundfile as sf

from nocturne.config import Config
from nocturne.production import alignment, spectrum
from nocturne.service_ext import NocturneServiceExt

SR = 16000


@pytest.fixture
def svc(tmp_path):
    s = NocturneServiceExt(Config(home=str(tmp_path)))
    s.project_create("Test", tempo=80)
    return s


def play(plan, path, late=0.0, stretch=1.0, tail=.25, quiet=(), pre=False, tone=None):
    x = np.zeros(int((plan["length_s"] * stretch + 1) * SR))
    for e in plan["events"]:
        if e.get("role") in quiet:
            continue
        n = int((e["off_s"] - e["start_s"] + tail) * SR)
        t = np.arange(n) / SR
        env = np.minimum(t / .01, 1) * np.where(t > e["off_s"] - e["start_s"], np.exp(-(t - e["off_s"] + e["start_s"]) * 40), 1)
        y = sum(np.sin(2 * np.pi * (tone or 440 * 2 ** ((p - 69) / 12)) * t) for p in e["pitches"]) * env * e["velocity"] / 127 * .2
        a = int((e["start_s"] * stretch + late) * SR)
        x[a:a + n] += y[:len(x) - a]
    if pre:
        x[:SR // 4] += .1
    sf.write(path, x, SR, subtype="FLOAT")
    return str(path)


def measured(s, role, name, **kw):
    r = s.sound_test_midi(role, gap_s=2)
    plan = s._test_load(r["plan_id"])["plan"]
    return s.sound_test_measure(r["plan_id"], play(plan, s.cfg.ws / f"{name}.wav", **kw))


def test_a_test_is_made_for_the_tempo_of_the_project(svc):
    r = svc.sound_test_midi("pad")
    assert r["bpm"] == 80 and r["status"] == "MANUAL_ACTION_REQUIRED" and (svc.cfg.ws / "exports" / "Tests").exists()
    for bad in (dict(low=50, high=55), dict(low=60, high=40), dict(gap_s=0)):
        with pytest.raises(ValueError):
            svc.sound_test_midi("pad", **bad)
    with pytest.raises(ValueError, match="no test"):
        svc.sound_test_measure("nope", "x.wav")
    with pytest.raises(ValueError):
        svc.sound_test_measure("../../x", "x.wav")


def test_palette(svc):
    s, roles = svc, ["pad", "lead"]
    assert not s.workflow_create_complete_composition("test", "dark_ambient", roles=roles)["PALETTE_READY"]
    r = measured(s, "pad", "pad")
    assert r["level"] == "AUDIO_VERIFIED" and r["in_palette"] and r["alignment"]["proved"] and r["profile"]["attack_s"] < .1
    measured(s, "lead", "lead")
    st = s.palette_status(roles)
    assert not st["errors"] and st["review_together"] == [roles] and not st["PALETTE_READY"]  # the same sound twice fills the same range
    assert s.palette_status(roles, [["lead", "pad"]])["PALETTE_READY"]
    out = s.workflow_create_complete_composition("test", "dark_ambient", bars=16, roles=roles, reviewed_pairs=[roles])
    assert out["summary"]["blocks"]
    play(s._test_load(r["result"][:r["result"].rindex("_")])["plan"], s.cfg.ws / "pad.wav", tone=300)
    assert "audio file changed" in s.palette_status(["pad"])["errors"]["pad"]


def test_changed_plugin_settings_are_noticed(svc):
    s = svc
    values = [.4]
    s.plugin_get_parameters = lambda track, slot=0, text=None, limit=0: {"plugin": "Padshop", "complete": True, "params": [{"index": 0, "name": "Cutoff", "normalized": values[0], "display": "x"}]}
    r = s.sound_test_midi("pad", gap_s=2)
    s.sound_test_measure(r["plan_id"], play(s._test_load(r["plan_id"])["plan"], s.cfg.ws / "a.wav"), cubase_track="Pad")
    assert s.palette_status(["pad"], check_cubase=True)["PALETTE_READY"]
    values[0] = .8
    assert "measure again" in s.palette_status(["pad"], check_cubase=True)["errors"]["pad"]


@pytest.mark.parametrize("kw, text", [(dict(pre=True), "before the first note"), (dict(stretch=1.1), "about 72"), (dict(stretch=.98), "about 81"), (dict(tone=1, quiet=(None,)), "Silent")])
def test_a_wrong_export_is_refused(svc, kw, text):
    with pytest.raises(ValueError, match=text):
        measured(svc, "pad", "bad", **kw)
    assert not svc.memory.recall(svc.project.id, "palette")


def test_short_export_and_latency(svc):
    r = svc.sound_test_midi("pad", gap_s=2)
    plan = svc._test_load(r["plan_id"])["plan"]
    f = play(plan, svc.cfg.ws / "x.wav", late=.12)
    x, sr = sf.read(f, always_2d=True)
    assert alignment(x, sr, plan)["notes_begin_late_by_s"] == pytest.approx(.12, abs=.03)
    with pytest.raises(ValueError, match="right locator"):
        alignment(x[:sr * 5], sr, plan)


def test_candidates_are_ranked(svc):
    s = svc
    names = []
    for n, tail in (("a", .1), ("b", 1.5)):
        r = s.sound_test_midi("pad", gap_s=2)
        names.append(s.sound_test_measure(r["plan_id"], play(s._test_load(r["plan_id"])["plan"], s.cfg.ws / f"{n}.wav", tail=tail), choose=False)["result"])
    assert not s.memory.recall(s.project.id, "palette")
    r = s.sound_design_evaluate("dark analog pad", results=names)
    assert {x["result"] for x in r["ranking"]} == set(names) and r["ranking"][0]["score"] >= r["ranking"][1]["score"]
    with pytest.raises(ValueError, match="no measured sound"):
        s.sound_design_evaluate("dark analog pad", "lead")


def test_silence(tmp_path):
    sf.write(tmp_path / "s.wav", np.zeros(10000), SR)
    with pytest.raises(ValueError, match="Silent"):
        spectrum(tmp_path / "s.wav")


def drum_audio(s, plan, name, **kw):
    return play(plan, s.cfg.ws / name, tone=90, **kw)


def test_drum_kit(svc):
    s = svc
    r = s.ezdrummer_midi(notes={"kick": 36, "snare": 38}, gap_s=2, bpm=80)
    plan = s._test_load(r["plan_id"])["plan"]
    f = drum_audio(s, plan, "kit.wav")
    with pytest.raises(ValueError, match="Confirm"):
        s.ezdrummer_probe(r["plan_id"], f, "Dark kit", "window")
    out = s.ezdrummer_probe(r["plan_id"], f, "Dark kit", "window", confirmed=True)
    assert out["in_palette"] and len(out["hit_peaks_dbfs"]["kick"]) == 4 and out["kit"]["notes"] == {"kick": 36, "snare": 38}
    out = s.ezdrummer_probe(r["plan_id"], f, "Dark kit", "heard", confirmed=True, notes={"rim": 38, "tom_low": 36})
    assert set(out["hit_peaks_dbfs"]) == {"rim", "tom_low"}
    with pytest.raises(ValueError, match="Other keys"):
        s.ezdrummer_probe(r["plan_id"], f, "k", "s", confirmed=True, notes={"kick": 60, "snare": 38})
    with pytest.raises(ValueError, match="Silent/invalid hit snare"):
        s.ezdrummer_probe(r["plan_id"], drum_audio(s, plan, "half.wav", quiet=("snare",)), "k", "s", confirmed=True)
    with pytest.raises(ValueError, match="use ezdrummer_probe"):
        s.sound_test_measure(r["plan_id"], f)
    with pytest.raises(ValueError, match="not a drum test"):
        s.ezdrummer_probe(s.sound_test_midi("pad")["plan_id"], f, "k", "s", confirmed=True)
    p = s.composition_generate(title="x", style="darkwave", bars=8, roles=["rhythm"])
    assert p["summary"]["blocks"] and {n.pitch for t in s.project.tracks if t.role == "rhythm" for c in t.clips for n in c.notes} <= {36, 38}


def test_snapshot_restore_and_foreign_config(svc, tmp_path):
    s = svc
    a = s.project_snapshot("one")["variant_id"]
    title, s.project.title = s.project.title, "changed"
    r = s.project_restore(a)
    assert s.project.title == title and s.project_restore(r["state_before"]) and s.project.title == "changed"
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"home": str(tmp_path / "h"), "reaper_daemon_root": "x", "bridge_timeout_s": 5}), encoding="utf-8")
    assert Config.load(f).home == str(tmp_path / "h")
