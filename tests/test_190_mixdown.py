"""1.9.0: the whole mixing pass, on synthetic audio whose faults are known."""
import asyncio
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from nocturne.audio import analysis, mixdown
from nocturne.config import Config
from nocturne.gateway import server
from nocturne.service_ext import NocturneServiceExt

SR = 24000
SECONDS = 48
T = np.arange(SR * SECONDS) / SR
hz = lambda p: 440 * 2 ** ((p - 69) / 12)  # noqa: E731


def notes(pitches, amp=.1, overtones=(1,), length=2.0, boost=None):
    """One note after another; boost = (MIDI pitch, factor): a resonance, this frequency comes out louder in every note that has it."""
    n = int(length * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, np.minimum(t, length - t) / .05)
    out = np.zeros(T.size)
    for i in range(SECONDS * SR // n):
        p = pitches[i % len(pitches)]
        for k, a in enumerate(overtones, 1):
            g = boost[1] if boost and abs(12 * np.log2(k * hz(p) / hz(boost[0]))) < .3 else 1
            out[i * n:(i + 1) * n] += g * a * amp * np.sin(2 * np.pi * k * hz(p) * t + i) * env
    return out


def two(x, y=None):
    return np.stack([x, x if y is None else y], 1)


SCALE = [57, 59, 60, 62, 64, 65, 67, 69, 71, 72, 74, 76]
KEYS = [*SCALE, 58, 61, 63, 66, 68, 70, 73, 75]


def parts(fixed=False):
    drone = .15 * np.sin(2 * np.pi * 55 * T)
    side = .15 * np.sin(2 * np.pi * 55 * T + (0 if fixed else np.pi * .9))
    return {"Drone": two(drone, side), "Bass": two(notes([36, 38, 41, 43], .12)), "Solo": two(notes(KEYS, .1 * (.7 if fixed else 1), length=.5, boost=None if fixed else (66, 3))), "Lead": two(notes([69, 72, 74, 77], .05, (1, .5, .3, .2)))}


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


def folder(svc, name, tracks):
    d = Path(svc.cfg.ws) / name
    d.mkdir()
    for n, x in tracks.items():
        sf.write(d / f"XYZ - {n}.wav", x, SR, subtype="FLOAT")
    sf.write(d / "XYZ - Stereo Out.wav", sum(tracks.values()), SR, subtype="FLOAT")
    return str(d)


def test_the_five_steps_find_known_faults(svc):
    r = svc.workflow_mix_project(folder(svc, "old", parts()))
    assert r["level"] == "AUDIO_VERIFIED" and tuple(r["steps"]) == mixdown.STEPS
    assert {w["track"] for w in r["steps"]["phase"]["wide_lows"]} == {"Drone"} and "mono below 60 Hz" in r["treatment"]["Drone"]["phase"][0]
    ring = [(q["track"], q["hz"], q["perhaps_the_note"]) for q in r["steps"]["resonances"] if q["track"] == "Solo"]
    assert ring == [("Solo", 370, False)], "only the semitone that sticks out, not the notes around it"
    assert any("narrow" in x and "370 Hz" in x for x in r["treatment"]["Solo"]["eq"])
    assert r["fader_moves"] == [] and r["process"] is mixdown.PROCESS, "no roles known: the balance of the user stays"


def test_the_proof_sees_repairs_and_what_they_cost(svc):
    old, new = folder(svc, "old", parts()), folder(svc, "new", parts(fixed=True))
    p = svc.workflow_mix_project(new, before=old)["proof"]
    low = p["tracks"]["Drone"]["low_correlation"]["20-60"]
    assert low[0] < -.8 and low[1] > .95
    was, now = p["tracks"]["Solo"]["resonances"][0]["over_db"]
    assert was > 5 and now < 1
    assert any("'Solo' is" in w and "quieter" in w for w in p["warnings"]) and not any("'Bass'" in w or "'Lead'" in w for w in p["warnings"]) and p["missing"] == []


def test_new_clipping_and_lost_peaks_are_named(svc):
    hit = np.exp(-(T % .5) * 14) * np.sin(2 * np.pi * 180 * T) * .5
    old = folder(svc, "old", {"Drums": two(hit), "Pad": two(notes(SCALE))})
    p = svc.workflow_mix_project(folder(svc, "new", {"Drums": two(np.clip(hit * 2, -.3, .3)), "Pad": two(notes(SCALE))}), before=old)["proof"]
    assert any("'Drums' has flat tops now" in w for w in p["warnings"]) and any("'Drums' lost" in w for w in p["warnings"])
    assert not any("'Pad'" in w for w in p["warnings"])


def test_a_crowded_band_is_cleared_on_the_track_that_needs_it_least(svc):
    pad = notes([69], .1) + notes([45], .3)
    r = svc.workflow_mix_project(folder(svc, "x", {"Pad": two(pad), "Voice": two(notes([69], .1))}))
    c = r["steps"]["frequencies"]["crowded"][0]
    assert (c["gives_way"], c["to"], c["bands_hz"]) == ("Pad", "Voice", ["350-500"])


def test_layers_inside_a_group_do_not_count_twice(svc):
    x = {"Stack": two(notes([45], .2)), "Layer": two(notes([45], .2))}
    d = folder(svc, "x", x)
    assert svc.workflow_mix_project(d)["steps"]["frequencies"]["crowded"]
    r = svc.workflow_mix_project(d, inside=["Layer"])
    assert not r["steps"]["frequencies"]["crowded"] and "Layer" not in r["treatment"]
    with pytest.raises(ValueError, match="no file for"):
        svc.workflow_mix_project(d, inside=["Nobody"])


def test_loudness_from_the_spectrum_agrees_with_the_standard():
    rng = np.random.default_rng(3)
    x = two(notes(SCALE, .1, (1, .6, .4, .3)) * np.interp(T, [0, 20, 48], [.2, 1, .4]) + rng.normal(size=T.size) * .003).astype(np.float32)
    p = mixdown.profile(x, SR, [{"name": "all", "start_s": 0, "end_s": SECONDS}])
    q = analysis.loudness(x, SR)
    assert p["lufs"] == pytest.approx(q["integrated_lufs"], abs=.4) and p["lra"] == pytest.approx(q["lra_lu"], abs=1.5)


def test_sections_silence_and_wrong_folders(svc):
    x = {**parts(), "Mute": two(T * 0)}
    d = folder(svc, "x", x)
    r = svc.workflow_mix_project(d, sections=[{"name": "A", "from_bar": 1, "to_bar": 6}, {"name": "late", "from_bar": 90, "to_bar": 99}], bpm=60)
    assert r["sections"] == ["A"] and r["silent"] == ["Mute"]
    with pytest.raises(ValueError, match="only the main output"):
        svc.workflow_mix_project(_only_main(svc))
    sf.write(Path(d) / "XYZ - Short.wav", x["Bass"][:SR * 9], SR)
    with pytest.raises(ValueError, match="another sample rate or length"):
        svc.workflow_mix_project(d)
    with pytest.raises(ValueError, match="folder = the new export"):
        svc.workflow_mix_project(before=d)


def _only_main(svc):
    d = Path(svc.cfg.ws) / "main"
    d.mkdir()
    sf.write(d / "Stereo Out.wav", two(T * 0 + .1), SR)
    return str(d)


def test_the_words_of_the_user_lead_to_the_process(tmp_path):
    srv, svc = server.build(Config(home=str(tmp_path)))
    r = svc.workflow_mix_project()
    text = " ".join(r["process"])
    order = [text.index(w) for w in ("PHASE", "FREQUENCIES", "RESONANCES", "SATURATION", "DYNAMICS")]
    assert r["status"] == "PLAN_ONLY" and order == sorted(order)
    tool = next(t for t in asyncio.run(srv.list_tools()) if t.name == "workflow_mix_project")
    root = Path(__file__).resolve().parents[1] / "setup/plugins/nocturne"
    for word in ("микшируем", "сводим"):
        assert word in tool.description and word in server.INSTRUCTIONS[:1500], "clients cut long instructions: the word stands near the beginning"
        assert word in (root / "commands/mix.md").read_text(encoding="utf-8") and word in (root / "skills/nocturne-composer/SKILL.md").read_text(encoding="utf-8")
    assert "mix" in {p.name for p in asyncio.run(srv.list_prompts())}
