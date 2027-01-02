"""1.11.0: sound profiles, on synthetic pieces whose tone, level and width are known."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from scipy import signal

from nocturne.audio import sound_profile as sp
from nocturne.config import Config
from nocturne.service_ext import NocturneServiceExt

SR, SECONDS = 24000, 40
T = np.arange(SR * SECONDS) / SR


def noise(seed, lo, hi, amp, side=.3):
    rng = np.random.default_rng(seed)
    sos = signal.butter(4, (lo, hi), "band", fs=SR, output="sos")
    m, s = (signal.sosfilt(sos, rng.standard_normal(T.size)) for _ in range(2))
    return amp * np.stack([m + side * s, m - side * s], 1)


def tracks(seed, bright=1.0, level=1.0):
    return {"Drone": level * noise(seed, 40, 200, .1), "Pad": level * noise(seed + 50, 200, 1200, .05), "Seq": level * bright * noise(seed + 90, 1500, 5000, .004)}


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path), library_roots=[]))


def export(svc, name, parts):
    d = Path(svc.cfg.ws) / name
    d.mkdir()
    for n, x in parts.items():
        sf.write(d / f"A - {n}.wav", x, SR, subtype="FLOAT")
    sf.write(d / "A - Stereo Out.wav", sum(parts.values()), SR, subtype="FLOAT")
    return str(d), str(d / "A - Stereo Out.wav")


ROLES = {"drone": ["Drone"], "pad": ["Pad"], "sequence": ["Seq"]}


@pytest.fixture
def album(svc):
    for i, (b, l) in enumerate(((1.0, 1.0), (1.3, .8))):
        d, m = export(svc, f"p{i}", tracks(i, b, l))
        svc.sound_profile_add_piece("Quasar Wind", "cd-1", f"Piece {i}", m, d, ROLES, {"tempo": 60 + 14 * i, "keys": ["D phrygian"], "style_blend": {"dark_ambient": 1}})
    return svc


def test_scan_agrees_with_the_standard(svc):
    from nocturne.audio.analysis import loudness, true_peak
    x = sum(tracks(3).values())
    _, m = export(svc, "s", tracks(3))
    r = sp.mix_numbers(sp.scan([m]))
    assert abs(r["lufs"] - loudness(x, SR)["integrated_lufs"]) < .3
    assert abs(r["true_peak_db"] - true_peak(x)) < .3
    assert abs(r["side_to_mid_db"]["120-500"] - 20 * np.log10(.3)) < 1
    assert abs(10 * np.log10(sum(10 ** (v / 10) for v in r["spectrum_db"]))) < .2


def test_tracks_of_a_role_are_added_up(svc):
    p = tracks(4)
    d, m = export(svc, "r", p)
    a = sp.scan([Path(d) / "A - Drone.wav", Path(d) / "A - Pad.wav"])
    assert np.allclose(a["power"].mean(), ((p["Drone"] + p["Pad"]) ** 2).mean(), rtol=.02)
    v = sp.role_numbers(a, sp.scan([m])["heard"], ["Drone", "Pad"])
    assert -3 < v["against_all_db"] < 0 and v["sounds_%"] > 95


def test_profile_is_kept_and_read(album):
    f = Path(album.cfg.home) / "config" / "sound_profiles" / "quasar_wind" / "cd-1.json"
    d = json.loads(f.read_text(encoding="utf-8"))
    assert [p["title"] for p in d["pieces"]] == ["Piece 0", "Piece 1"]
    g = album.sound_profile_get("quasar wind")
    t = g["target"]
    assert t["lufs"]["from"] < t["lufs"]["middle"] < t["lufs"]["to"]
    assert t["tempo"] == [60, 74] and t["keys_used"] == ["D phrygian"] and t["style_blend"] == {"dark_ambient": 1.0}
    assert set(t["roles"]) == set(ROLES) and t["roles"]["drone"]["pieces"] == 2
    assert "pieces" not in g and len(album.sound_profile_get("Quasar Wind", "cd-1", full=True)["pieces"]) == 2
    assert album.sound_profile_list()["profiles"]["Quasar Wind"][0]["subprofile"] == "cd-1"


def test_second_album_stays_apart(album):
    _, m = export(album, "q", tracks(9, 3.0))
    album.sound_profile_add_piece("Quasar Wind", "cd-2", "Other", m)
    assert album.sound_profile_get("Quasar Wind", "cd-1")["target"]["pieces"] == ["Piece 0", "Piece 1"]
    assert album.sound_profile_get("Quasar Wind")["target"]["pieces"] == ["Piece 0", "Piece 1", "Other"]


def test_a_like_mix_is_inside_and_a_bright_loud_one_is_not(album):
    _, same = export(album, "same", tracks(20, 1.1, .9))
    assert album.sound_profile_compare("Quasar Wind", same, "cd-1")["inside"]
    d, loud = export(album, "loud", tracks(21, 4.0, 2.5))
    r = album.sound_profile_compare("Quasar Wind", loud, "cd-1", d, ROLES)
    assert not r["inside"]
    by = {s["what"]: s for s in r["steps"]}
    assert by["level of the whole mix"]["by_db"] < -5
    assert by["high mids (1600-4000 Hz)"]["by_db"] == -3.0
    assert r["roles_outside"]["sequence"]["outside_by"] > 2


def test_same_title_needs_replace(album):
    d, m = export(album, "new", tracks(0, 1.0, .5))
    before = album.sound_profile_get("Quasar Wind", "cd-1", full=True)["pieces"][0]["mix"]["lufs"]
    with pytest.raises(ValueError, match="replace"):
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "Piece 0", m)
    album.sound_profile_add_piece("Quasar Wind", "cd-1", "Piece 0", m, replace=True)
    p = album.sound_profile_get("Quasar Wind", "cd-1", full=True)["pieces"]
    assert len(p) == 2 and p[0]["mix"]["lufs"] < before - 5


def test_guide_adds_and_replaces(album):
    album.sound_profile_guide("Quasar Wind", "cd-1", {"avoid": ["cheerful"]}, about="first album")
    album.sound_profile_guide("Quasar Wind", "cd-1", {"avoid": ["cheerful", "wailing"]})
    g = album.sound_profile_get("Quasar Wind", "cd-1")
    assert g["guide"]["avoid"] == ["cheerful", "wailing"] and g["about"] == ["first album"]
    album.sound_profile_guide("Quasar Wind", "cd-1", {"avoid": ["noisy"]}, replace=True)
    assert album.sound_profile_get("Quasar Wind")["guide"]["avoid"] == ["noisy"]
    with pytest.raises(ValueError, match="unknown"):
        album.sound_profile_guide("Quasar Wind", "cd-1", {"colour": ["x"]})


def test_wrong_calls_say_what_is_wrong(album):
    d, m = export(album, "w", tracks(1))
    with pytest.raises(KeyError, match="cd-1"):
        album.sound_profile_get("Quasar Wind", "cd-9")
    with pytest.raises(ValueError, match="no file for"):
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "X", m, d, {"bass": ["Bass"]})
    with pytest.raises(ValueError, match="one role"):
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "X", m, d, {"bass": ["Drone"], "drone": ["Drone"]})
    with pytest.raises(KeyError, match="unknown style"):
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "X", m, facts={"style_blend": {"polka": 1}})
    with pytest.raises(PermissionError):
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "X", str(Path(album.cfg.home).parent / "outside.wav"))
    with pytest.raises(ValueError, match="silent"):
        sf.write(Path(album.cfg.ws) / "zero.wav", np.zeros((SR * 10, 2)), SR)
        album.sound_profile_add_piece("Quasar Wind", "cd-1", "X", str(Path(album.cfg.ws) / "zero.wav"))
    assert len(album.sound_profile_get("Quasar Wind")["target"]["pieces"]) == 2


def test_mixing_pass_compares_with_the_album(album):
    d, _ = export(album, "mix", tracks(30, 4.0, 2.5))
    r = album.workflow_mix_project(d, sections=[{"name": "A", "from_bar": 1, "to_bar": 10}], bpm=60, sound_profile="Quasar Wind/cd-1")
    assert r["against_profile"]["numbers_outside"]["lufs"]["outside_by"] > 5
    assert "against_profile" not in album.workflow_mix_project(d, sections=[{"name": "A", "from_bar": 1, "to_bar": 10}], bpm=60)


def test_what_is_written_during_a_measurement_stays(album, monkeypatch):
    _, m = export(album, "late", tracks(30))
    real = album._measure_piece

    def slow(*a):
        album.sound_profile_guide("Quasar Wind", "cd-1", {"wanted": ["held pads"]})
        return real(*a)
    monkeypatch.setattr(album, "_measure_piece", slow)
    album.sound_profile_add_piece("Quasar Wind", "cd-1", "Late", m)
    g = album.sound_profile_get("Quasar Wind", "cd-1")
    assert g["guide"]["wanted"] == ["held pads"] and "Late" in g["target"]["pieces"]
