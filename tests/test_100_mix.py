"""Checks on exported stems, with audio whose faults are known."""
import numpy as np
import pytest
import soundfile as sf

from nocturne.audio import stems as st
from nocturne.config import Config
from nocturne.ir.model import ChordEv, Clip, NoteEv, Track
from nocturne.service_ext import NocturneServiceExt

SR = 24000
T = np.arange(SR * 16) / SR


def sine(f, amp=.1, phase=0.0):
    return amp * np.sin(2 * np.pi * f * T + phase)


def two(x, y=None):
    return np.stack([x, x if y is None else y], 1)


@pytest.fixture
def svc(tmp_path):
    s = NocturneServiceExt(Config(home=str(tmp_path)))
    s.project_create("Song", tempo=60)
    for n, r in (("Bass", "bass"), ("Drone", "drone"), ("Pad", "pad"), ("Lead", "lead")):
        s.project.tracks.append(Track(name=n, role=r, clips=[Clip(length=16, notes=[NoteEv(pitch=50, start=0, duration=16)])]))
    s.project.harmony = [ChordEv(start=0, duration=8, symbol="Dm", root_pc=2, quality="m"), ChordEv(start=8, duration=8, symbol="Dm", root_pc=2, quality="m")]
    return s


@pytest.fixture
def folder(svc):
    d = svc.cfg.ws / "audio" / "mix1"
    d.mkdir(parents=True)
    swell = np.interp(T, [0, 8, 16], [.2, 1, .2])
    parts = {"Bass": two(sine(55, .2)), "Drone": two(sine(55, .19, np.pi)), "Pad": two(sine(400), -sine(400)), "Lead": two(sine(880, .05) * swell)}
    for i, (n, x) in enumerate(parts.items()):
        sf.write(d / f"Song - {i + 1:02d} - {n}.wav", x, SR, subtype="FLOAT")
    sf.write(d / "Song - Stereo Out.wav", sum(parts.values()), SR, subtype="FLOAT")
    return d


def test_known_faults_are_found(svc, folder):
    r = svc.mixing_check_stems(str(folder), sections=[{"name": "A", "from_bar": 1, "to_bar": 2}])
    assert r["level"] == "AUDIO_VERIFIED" and r["low_end"][0]["conflict"] and {r["low_end"][0]["a"], r["low_end"][0]["b"]} == {"Bass", "Drone"}
    assert any("cancel each other" in p for p in r["problems"]) and any("'Pad' loses 350-700 Hz in mono" in p for p in r["problems"])
    assert r["main"]["sections"][0]["section"] == "A" and r["main"]["squashed"]  # steady tones have no peaks
    assert not any("Lead" in p for p in r["problems"])


def test_healthy_material_raises_no_alarm():
    low = {"a": sine(55), "b": sine(82.4)}
    assert not [r for r in st.cancelling(low, SR, .5) if r["conflict"]]
    assert st.cancelling({"a": sine(55), "b": sine(55)}, SR, .5)[0]["median_db"] == pytest.approx(3, abs=.2)  # in phase: they add up
    rng = np.random.default_rng(1)
    hits = rng.normal(size=T.size) * np.exp(-(T % .5) * 25) * .4
    assert not st.dynamics(two(hits), SR, [{"name": "x", "start_s": 0, "end_s": 16}])["squashed"]


def test_movement():
    still = two(sine(100) + sine(800))
    k = np.linspace(0, 1, T.size)
    moving = two(sine(100) * (1 - k) + sine(800) * k)
    assert st.movement(still, SR, [(0, 8), (8, 16)])["stands_still"]
    r = st.movement(moving, SR, [(0, 16)])
    assert not r["stands_still"] and r["median_travel"] > .5
    with pytest.raises(ValueError):
        st.movement(still * 0, SR, [(0, 8)])


def test_clicks_and_gaps():
    x = sine(200)
    assert st.clicks(two(x), SR) == []
    x = x.copy()
    x[SR * 5] += .5
    assert st.clicks(two(x), SR)[0] == pytest.approx(5, abs=.02)
    x[SR * 8:SR * 9] = 0
    g = st.gaps(two(x), SR)
    assert len(g) == 1 and g[0] == pytest.approx((8, 9), abs=.06)


def test_movement_uses_the_chords_of_the_project(svc, folder):
    f = str(next(folder.glob("*Drone.wav")))
    assert svc.mixing_check_movement(f)["stands_still"] and len(svc.mixing_check_movement(f)["spans"]) == 2
    assert len(svc.mixing_check_movement(f, spans=[{"from_bar": 1, "to_bar": 2}])["spans"]) == 1


def test_silent_and_missing_tracks(svc, folder):
    assert svc.verify_tracks_audible(str(folder))["ok"]
    sf.write(next(folder.glob("*Lead.wav")), two(T * 0), SR)
    next(folder.glob("*Pad.wav")).unlink()
    r = svc.verify_tracks_audible(str(folder))
    assert not r["ok"] and r["silent"] == ["Lead"] and r["missing"] == ["Pad"]
    assert "'Lead' is silent in this export" in svc.mixing_check_stems(str(folder))["problems"]


def test_exports_that_do_not_belong_together(svc, folder, tmp_path):
    sf.write(folder / "Other - 01 - Bass.wav", two(sine(55)), SR)
    with pytest.raises(ValueError, match="two files for 'Bass'"):
        svc.mixing_check_stems(str(folder))
    (folder / "Other - 01 - Bass.wav").unlink()
    sf.write(folder / "Short.wav", two(sine(55))[:SR * 3], SR)
    with pytest.raises(ValueError, match="another sample rate or length"):
        svc.mixing_check_stems(str(folder))
    (svc.cfg.ws / "empty").mkdir()
    with pytest.raises(ValueError, match="no .wav"):
        svc.mixing_check_stems(str(svc.cfg.ws / "empty"))


def test_mix_plan_gives_fader_moves(svc, folder):
    r = svc.workflow_mix_project(str(folder))
    assert set(r["steps"]) == {"phase", "frequencies", "resonances", "saturation", "dynamics"} and all(set(m) == {"track", "by_db", "why"} for m in r["fader_moves"]) and any(m["track"] == "Drone" for m in r["fader_moves"])
    assert svc.mixing_apply(r["fader_moves"])["status"] == "PLAN_ONLY"  # the plan fits the operation that would do it


def test_stem_package(svc, folder):
    r = svc.cubase_export_stems(str(folder))
    assert not r["files_without_track"] and not r["tracks_without_file"] and r["verification"]["level"] == "EXPORT_VERIFIED"


def test_mp3(svc, folder):
    r = svc.audio_encode_mp3(str(folder / "Song - Stereo Out.wav"), "listen")
    assert r["verification"]["level"] == "AUDIO_VERIFIED" and r["mp3"].endswith("listen.mp3")
    with pytest.raises(ValueError, match="exists already"):
        svc.audio_encode_mp3(str(folder / "Song - Stereo Out.wav"), "listen")
    sf.write(folder / "hot.wav", two(sine(100, 1.4)), SR, subtype="FLOAT")
    with pytest.raises(ValueError, match="0 dBFS"):
        svc.audio_encode_mp3(str(folder / "hot.wav"))
