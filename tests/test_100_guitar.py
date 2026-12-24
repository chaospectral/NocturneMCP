"""The guitar engine on its way into Cubase, the articulation test and the guitar sound."""
import json
import shutil
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from nocturne.config import Config
from nocturne.gie import sound
from nocturne.service_ext import NocturneServiceExt

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def svc(tmp_path):
    s = NocturneServiceExt(Config(home=str(tmp_path)))
    d = s.cfg.ws / "gie"
    d.mkdir()
    shutil.copy(ROOT / "examples" / "mixed_instruments_demo.json", d / "demo.json")
    s.gie_generate("demo.json", "pack")
    man = json.loads((d / "pack" / "manifest.json").read_text(encoding="utf-8"))
    s.project_create("Metal", tempo=man["bpm"])
    s.man = man
    return s


def guitars(s):
    return [n for n, t in s.man["tracks"].items() if t["role"] == "guitar"]


def test_package(svc):
    assert svc.gie_capabilities()["per_track_guitar_mapping"] and svc.gie_verify_package("pack")["hashes_ok"]
    assert not list((svc.cfg.ws / "gie" / "pack").rglob("*reaper*"))
    with pytest.raises(ValueError):
        svc.gie_verify_package("../escape")


def test_into_the_project(svc):
    r = svc.gie_to_project("pack", at_bar=3)
    assert r["bars"] == [3, 2 + svc.man["bars"]] and {x["track"] for x in r["tracks"]} >= set(guitars(svc)) and Path(r["backup"]).exists()
    t = svc.project.track(guitars(svc)[0])
    assert min(c.start + n.start for c in t.clips for n in c.notes) >= 8 - 1e-6 and min(n.duration for c in t.clips for n in c.notes) >= .0625
    with pytest.raises(ValueError, match="not empty"):
        svc.gie_to_project("pack", at_bar=3)
    n = sum(len(c.notes) for c in t.clips)
    svc.gie_to_project("pack", at_bar=3, replace=True)
    assert sum(len(c.notes) for c in svc.project.track(t.name).clips) == n  # replaced, not doubled


def test_clean_route_has_no_switches(svc):
    d = svc.cfg.ws / "gie"
    shutil.copy(ROOT / "examples" / "Hydra_OdinII_042.json", d / "keys.json")
    svc.gie_generate("keys.json", "keys")
    svc.project_create("Keys", tempo=json.loads((d / "keys" / "manifest.json").read_text(encoding="utf-8"))["bpm"])
    a = svc.gie_to_project("keys", tracks={"Rhythm R": "Gtr Keys"})["tracks"][0]
    b = svc.gie_to_project("keys", "expression_map", tracks={"Rhythm R": "Gtr Clean"})["tracks"][0]
    assert {n.pitch for c in svc.project.track("Gtr Clean").clips for n in c.notes}.isdisjoint({22, 24, 27})
    assert b["notes"] < a["notes"] and Path(b["articulations"]).exists() and Path(b["slots"]).exists()
    with pytest.raises(ValueError, match="unknown package tracks"):
        svc.gie_to_project("keys", tracks={"Nope": "x"})


def test_tempo_meter_and_changed_files(svc):
    bpm = svc.project.tempo_map.points[0].bpm
    svc.project.tempo_map.points[0].bpm = bpm + 7
    with pytest.raises(ValueError, match="was made for"):
        svc.gie_to_project("pack")
    svc.project.tempo_map.points[0].bpm = bpm
    svc.project.tempo_map.time_sigs[0].num = 3
    with pytest.raises(ValueError, match="4/4"):
        svc.gie_to_project("pack")
    svc.project.tempo_map.time_sigs[0].num = 4
    f = svc.cfg.ws / "gie" / "pack" / "all_tracks.mid"
    f.write_bytes(f.read_bytes() + b"x")
    with pytest.raises(ValueError, match="changed after"):
        svc.gie_to_project("pack")


def test_articulations_are_measured(svc):
    """A library whose 'tap' switch does nothing, whose palm mute is short and dark and whose harmonic is silent."""
    from nocturne.gie.instruments import studio_rules
    rules = studio_rules("odin2_keys")
    use = {k: rules[k] for k in ("picked", "palm_mute", "tap", "natural_harmonic")}
    t = svc.gie_test_articulations(mapping=use, pitches=[45, 57], bpm=100)
    plan = svc._test_load(t["plan_id"])["plan"]
    sr = 16000
    x = np.zeros(int((plan["length_s"] + 1) * sr))
    for e in plan["events"]:
        if e["art"] == "natural_harmonic":
            continue
        k = np.arange(sr) / sr
        f = 440 * 2 ** ((e["pitches"][0] - 69) / 12)
        mute = e["art"] == "palm_mute"
        y = sum(np.sin(2 * np.pi * f * h * k) / h ** (3 if mute else 1) for h in range(1, 6)) * np.exp(-k * (14 if mute else 2)) * np.minimum(1, (1 - k) * 50) * .2
        a = int(e["start_s"] * sr)
        x[a:a + sr] += y
    sf.write(svc.cfg.ws / "art.wav", x, sr)
    r = svc.gie_measure_articulations(t["plan_id"], str(svc.cfg.ws / "art.wav"))
    v = {k: a["verdict"] for k, a in r["articulations"].items()}
    assert v == {"picked": "REFERENCE", "palm_mute": "DIFFERENT", "tap": "NO_DIFFERENCE", "natural_harmonic": "SILENT"} and set(r["suspicious"]) == {"tap", "natural_harmonic"}
    assert all(abs(n["semitones_off"]) < .3 for n in r["articulations"]["picked"]["notes"])


@pytest.mark.parametrize("pitch", [28, 40, 52, 64, 76])
def test_string_is_in_tune_and_dies_away(pitch):
    from nocturne.audio.analysis import pitch_track
    y = sound.pluck(pitch, 2.0, 100, sound.SR, np.random.default_rng(1))
    assert np.isfinite(y).all() and np.abs(y).max() < 5
    f = pitch_track(y[:sound.SR, None], sound.SR)["f0_hz"]
    assert abs(12 * np.log2(f / 440) + 69 - pitch) < .15
    assert np.abs(y[-2000:]).max() < .02 * np.abs(y).max()


def test_mute_and_velocity():
    mk = lambda **k: sound.pluck(45, 1.5, k.pop("v", 100), sound.SR, np.random.default_rng(1), **k)  # noqa: E731
    e = lambda y: float((y ** 2).sum())  # noqa: E731
    assert e(mk(mute=.6)) < .5 * e(mk()) and e(mk(v=40)) < .5 * e(mk())


def test_chain():
    sr = 48000
    t = np.arange(sr) / sr
    x = np.stack([.3 * np.sin(2 * np.pi * 110 * t)] * 2, 1)
    over = lambda y: 1 - (lambda s: s[105:116].sum() / s.sum())(np.abs(np.fft.rfft(y[:, 0] * np.hanning(sr))) ** 2)  # noqa: E731
    clean, hot = (sound.chain(x, sr, sound.tone(n, {"ch_mix": 0})) for n in ("clean", "high_gain"))
    assert np.isfinite(hot).all() and np.allclose(hot[:, 0], hot[:, 1]) and over(hot) > 3 * over(clean)
    noise = np.random.default_rng(1).normal(size=(sr, 2)) * .1
    s = np.abs(np.fft.rfft(sound.chain(noise, sr, sound.tone("clean"), ("cab",))[:, 0])) ** 2
    assert s[10000:15000].mean() < .003 * s[500:3000].mean()
    wide = sound.chain(x, sr, sound.tone("clean"))
    assert not np.allclose(wide[:, 0], wide[:, 1])
    for bad in (("metal", None), ("clean", {"drive": 2}), ("clean", {"nope": 1})):
        with pytest.raises(ValueError):
            sound.tone(*bad)


def test_render_and_process(svc):
    r = svc.guitar_render(package_dir="pack", tone="high_gain")
    assert {f["track"] for f in r["files"]} == set(guitars(svc))
    x, sr = sf.read(r["files"][0]["processed"])
    assert sr == 48000 and abs(np.abs(x).max() - .5) < .01
    svc.gie_to_project("pack")
    assert svc.guitar_render(track=guitars(svc)[0])["files"][0]["notes"] > 0
    out = svc.guitar_process_audio(r["files"][0]["dry"], "crunch", stages=["amp", "cab"])
    assert Path(out["file"]).exists() and len(sf.read(out["file"])[0]) == len(x)
    with pytest.raises(ValueError, match="exists already"):
        svc.guitar_process_audio(r["files"][0]["dry"], "crunch")
    with pytest.raises(ValueError):
        svc.guitar_render()


def test_tone_plan_puts_third_party_first(svc):
    svc.plugin_scan = lambda q, kind, limit: {"plugins": [{"name": "VST Amp Rack", "vendor": "Steinberg Media Technologies", "categories": "Fx"}, {"name": "Zen Amp", "vendor": "Other", "categories": "Fx"}]}
    r = svc.guitar_tone_plan(search=True)
    assert [x["name"] for x in r["stages"][0]["installed"]] == ["Zen Amp", "VST Amp Rack"] and "installed" not in svc.guitar_tone_plan()["stages"][0]
