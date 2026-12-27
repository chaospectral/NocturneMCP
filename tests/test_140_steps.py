"""1.4.0: a tempo that rises in steps, distortion added by the chain of a group, ends of phrases, exports with different tempi, jumps in automation curves."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from nocturne import registry
from nocturne.archive_ops import _jumps
from nocturne.compose import finale
from nocturne.config import Config
from nocturne.export.tempo_track import tempo_map
from nocturne.export.track_archive import fader
from nocturne.scaler import midi_io
from nocturne.service_ext import NocturneServiceExt
from nocturne.theory.core import Note

SR = 8000


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


def folder(svc, name, **tracks):
    d = Path(svc.cfg.ws) / name
    d.mkdir()
    for n, x in tracks.items():
        sf.write(d / f"{n.replace('_', ' ')}.wav", np.stack([x, x], 1), SR, subtype="FLOAT")
    return str(d)


# ------------------------------------------------------------------ tempo in steps
def test_the_tempo_rises_in_steps_at_the_places_of_the_arrangement(svc):
    bars = [*range(125, 249, 4), 249]
    r = svc.tempo_in_steps(bars, 60, 147, 30, after_bpm=60)
    st = r["stages"]
    assert st[0]["bar"] == 125 and st[-1]["bpm"] == 147 and st[-1]["bar"] + st[-1]["bars"] == 249 and {s["bar"] for s in st} <= set(bars)
    assert all(22 < s["seconds"] < 40 for s in st) and "far_from_hold_s" not in r
    ratio = [b["bpm"] / a["bpm"] for a, b in zip(st, st[1:])]
    assert max(ratio) - min(ratio) < .01 and all(a["bars"] <= b["bars"] + 4 for a, b in zip(st, st[1:])), "equal ratios, and more bars where it is faster"
    tm = tempo_map(r["points"])
    for s in st:  # flat inside a stage, the rise only in the last bar before the next one
        assert {tm.bpm_at(b) for b in range((s["bar"] - 1) * 4, (s["bar"] + s["bars"] - 2) * 4)} == {s["bpm"]}
    assert tm.bpm_at(123 * 4 - 1) == 60 and 60 < tm.bpm_at(123 * 4 + 1) < st[0]["bpm"] and tm.bpm_at(249 * 4) == 60
    assert svc.cubase_tempo_track(r["points"], 251)["steps"] == len(tm.points)


def test_steps_can_come_at_once_and_bad_wishes_are_refused(svc):
    r = svc.tempo_in_steps([1, 9, 17, 33], 60, 120, 30, ramp_bars=0)
    tm = tempo_map(r["points"])
    assert len(tm.points) == len(r["stages"]) and all(p.get("jump") for p in r["points"])
    for k, why in ((dict(bars=[5]), "bar behind the end"), (dict(bars=[1, 9]), "needs 1 bars before"), (dict(bars=[5, 6, 7]), "too close"), (dict(bars=[5, 9], end_bpm=50), "start_bpm < end_bpm"), (dict(bars=[5, 9], hold_s=0), "above 0")):
        if why == "too close":
            k["ramp_bars"] = 4
        with pytest.raises(ValueError, match=why):
            svc.tempo_in_steps(**{"start_bpm": 60, "end_bpm": 120, **k})


def test_the_finale_takes_steps_too(svc):
    ch = [{"bar": 121, "bars": 64, "chord": "Dm"}]
    smooth, steps = svc.finale_accelerate(ch, 60, 150), svc.finale_accelerate(ch, 60, 150, hold_s=30, after_bpm=60)
    st = steps["tempo_stages"]
    assert "tempo_stages" not in smooth and st[0]["bpm"] == 60 and st[0]["bar"] == 121 and st[-1]["bpm"] == 150 and {s["bar"] for s in st} <= {s["bar"] for s in steps["stages"]}
    assert steps["parts"] == smooth["parts"] and steps["tempo"][0] == {"bar": 121, "bpm": 60} and steps["tempo"][-1] == {"bar": 186, "bpm": 60}
    assert finale.step_points(st, 60) == steps["tempo"][:-2]


# ------------------------------------------------------------------ a chain that distorts
def voices(seconds, level):
    t = np.arange(int(seconds * SR)) / SR
    a = .2 * np.sin(2 * np.pi * 110 * t) * (1 + .3 * np.sin(2 * np.pi * .31 * t))
    b = .2 * np.sin(2 * np.pi * 277 * t) * (1 + .3 * np.sin(2 * np.pi * .47 * t))
    return a * level, b * level


def test_added_distortion_is_told_from_level_and_eq(svc):
    from nocturne.audio.faults import added
    a, b = voices(8, 1)
    st = lambda x: np.stack([x, x], 1)  # noqa: E731
    clean = added([st(a), st(b)], st(.5 * a + 1.7 * b), SR)
    hot = added([st(a), st(b)], st(np.tanh(5 * (a + b)) / 5), SR)
    assert max(v for v in clean.values() if v is not None) < -60 and hot["400-1000"] > -10, "a fader and an EQ add nothing, a saturator does"
    with pytest.raises(ValueError, match="too short"):
        added([st(a[:3000]), st(b[:3000])], st(a[:3000]), SR)


def test_the_section_that_drives_the_group_is_found_and_the_repair_proved(svc):
    a, b = voices(24, 1)
    up = np.where(np.arange(len(a)) < 12 * SR, .25, 1.6)
    a, b = a * up, b * up
    hot, mild = np.tanh(10 * (a + b)) / 10, np.tanh(1.2 * (a + b)) / 1.2
    old, new = folder(svc, "old", Lay_1=a, Lay_2=b, Pad=hot), folder(svc, "new", Lay_1=a, Lay_2=b, Pad=mild)
    sec = [{"name": "calm", "from_bar": 1, "to_bar": 6}, {"name": "swell", "from_bar": 7, "to_bar": 12}]
    r = svc.mixing_check_drive(old, "Pad", ["Lay 1", "Lay 2"], sec, bpm=120)
    assert r["dirtiest_first"][0] == "swell" and r["problems"] and "from 'calm' to 'swell' the input rises by 16 dB" in r["problems"][0]
    q = svc.mixing_check_drive(new, "Pad", ["Lay 1", "Lay 2"], sec, before=old, bpm=120)["sections"]["swell"]
    assert q["verdict"] == "cleaner" and q["change_db"]["all"] < -6 and q["before"] == r["sections"]["swell"]
    for k, why in ((dict(inputs=["Pad"]), "without the group"), (dict(inputs=["Lay 3"]), "no file for"), (dict(sections=[{"name": "x", "from_bar": 40, "to_bar": 41}]), "does not sound")):
        with pytest.raises(ValueError, match=why):
            svc.mixing_check_drive(**{"folder": old, "group": "Pad", "inputs": ["Lay 1"], "sections": sec, "bpm": 120, **k})


# ------------------------------------------------------------------ ends of phrases
def test_torn_off_ends_are_found_under_any_tempo(svc):
    tempo = [{"bar": 1, "bpm": 60}, {"bar": 3, "bpm": 60}, {"bar": 5, "bpm": 120}]
    sec = tempo_map(tempo).beats_to_seconds
    notes = [Note(50, 0, 1, 90), Note(53, 1, 2, 90), Note(50, 8, 3, 90), Note(48, 16, 3, 90)]  # rests behind beats 3, 11 and 19
    t = np.arange(int(sec(28) * SR)) / SR
    env = np.zeros(len(t))
    for a, z, tau in ((0, 3, .8), (8, 11, .05), (16, 19, .8)):
        i, k = t >= sec(z), (t >= sec(a)) & (t < sec(z))
        env = np.where(k, .3, np.where(i, .3 * np.exp(-(t - sec(z)) / tau), env))
    f = Path(folder(svc, "v", Voice=env * np.sin(2 * np.pi * 220 * t))) / "Voice.wav"
    r = svc.sound_check_phrase_ends(str(f), notes=[n.as_dict() for n in notes], tempo=tempo)
    assert r["ends"] == 3 and [e["bar"] for e in r["torn_off"]] == [3.75] and r["problems"] and r["median_fall_db"] < 6
    m = Path(svc.cfg.ws) / "v.mid"
    midi_io.write_midi(m, {"Voice": notes, "Other": notes[:1]}, 60, 4)
    assert svc.sound_check_phrase_ends(str(f), midi_path=str(m), track="Voice", tempo=tempo)["all"] == r["all"]
    for k, why in ((dict(), "give notes"), (dict(midi_path=str(m)), "track = one of"), (dict(notes=[]), "no end of a phrase"), (dict(notes=[n.as_dict() for n in notes], tempo=None), "bpm is needed")):
        with pytest.raises(ValueError, match=why):
            svc.sound_check_phrase_ends(str(f), **{"tempo": tempo, **k})


# ------------------------------------------------------------------ two exports with different tempi
def test_the_same_bars_are_compared_when_the_tempo_was_changed(svc):
    slow, stairs = [{"bar": 1, "bpm": 60}], [{"bar": 1, "bpm": 60}, {"bar": 9, "bpm": 120, "jump": True}]
    db = [-30 + b for b in range(16)]

    def song(tempo, gain):
        at = [tempo_map(tempo).beats_to_seconds(b * 4) for b in range(17)]
        y = np.zeros(round(at[-1] * SR))
        for b, v in enumerate(db):
            a, z = round(at[b] * SR), round(at[b + 1] * SR)
            y[a:z] = 10 ** ((v + gain) / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * np.arange(z - a) / SR)
        return y
    old, new = folder(svc, "old", Stereo_Out=song(slow, 0)), folder(svc, "new", Stereo_Out=song(stairs, -2))
    sec = [{"name": "A", "from_bar": 1, "to_bar": 8}, {"name": "B", "from_bar": 9, "to_bar": 16}]
    r = svc.mixing_compare_exports(new, old, sec, tempo=stairs, before_tempo=slow)["tracks"]["Stereo Out"]
    assert [round(s["rms_db"][1] - s["rms_db"][0], 1) for s in r["sections"]] == [-2, -2] and r["quiet_bars_change_db"] == r["loud_bars_change_db"] == -2
    wrong = svc.mixing_compare_exports(new, old, sec, tempo=stairs)["tracks"]["Stereo Out"]["sections"]
    assert abs(wrong[1]["rms_db"][1] - wrong[1]["rms_db"][0] + 2) > 1, "one tempo for both compares other bars"
    with pytest.raises(ValueError, match="are needed"):
        svc.mixing_compare_exports(new, old, tempo=stairs, before_tempo=slow)


# ------------------------------------------------------------------ curves that jump
def test_a_jump_of_a_curve_is_named_in_db():
    p = [(77, fader(-1)), (92.9998, fader(-1)), (92.9999, fader(-5.8)), (95, fader(-5.8)), (95.001, fader(-5.9)), (107, .5)]
    assert _jumps(p, True) == [{"bar": 93, "from": -1.0, "to": -5.8}], "a slope and a tiny step are no jump"
    assert _jumps([(4, .1), (4, .17)], False) == []
    assert _jumps([(4, .1), (4, .9)], False) == [{"bar": 4, "from": .1, "to": .9}]


def test_the_new_operations_are_registered_and_named_in_the_instructions(svc):
    from nocturne.gateway import server
    registry.collect(svc)
    for n in ("tempo_in_steps", "mixing_check_drive", "sound_check_phrase_ends"):
        json.dumps(registry.REGISTRY[n].describe())
        assert n in server.INSTRUCTIONS
