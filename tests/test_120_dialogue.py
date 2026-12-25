"""1.2.0: a melody as question and answer, an ending that speeds up and fades, triplet patterns, and the checks of entries, versions and levels on audio whose faults are known."""
import json
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from nocturne import cubase_patterns as cp, registry
from nocturne.audio import compare, faults
from nocturne.compose import dialogue, fading
from nocturne.config import Config
from nocturne.ir.model import Clip, NoteEv, Track
from nocturne.scaler import midi_io
from nocturne.service_ext import NocturneServiceExt
from nocturne.theory.core import Note

SR = 24000
LINE = [(62, 0, 1, 70), (63, 1, 1, 60), (65, 2, 2, 80), (62, 6, 1, 60), (60, 7, 1, 90), (58, 8, 2, 70), (65, 12, 2, 70), (67, 14, 2, 75)]


def rows(line=LINE):
    return [{"pitch": p, "start": s, "duration": d, "velocity": v} for p, s, d, v in line]


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


# ------------------------------------------------------------------ dialogue
def test_question_and_answer_alternate_at_the_rests(svc):
    r = svc.melody_dialogue(rows(), bpm=60)
    assert r["status"] == "PLAN_ONLY" and [(t["bar"], t["voice"], t["notes"]) for t in r["turns"]] == [(1, "question", 3), (2.5, "answer", 3), (4, "question", 2)]
    q, a = r["parts"]["Question"], r["parts"]["Answer"]
    assert [n["pitch"] for n in q] == [62, 63, 65, 65, 67] and [n["pitch"] for n in a] == [50, 48, 46]
    assert (a[0]["start"], a[0]["duration"]) == (5.5, 1.5 + dialogue.OVERLAP), "the answer enters half a beat earlier and still ends in the next note"
    assert a[0]["velocity"] == 90 and [n["velocity"] for n in a[1:]] == [90, 70], "the first note carries the level of the turn"
    assert q[0]["duration"] == 1 + dialogue.OVERLAP and q[2]["duration"] == 2, "legato inside a turn, not beyond it"
    got = midi_io.named_tracks(Path(r["files"]["midi"]))
    assert midi_io.compare([Note(**n) for n in a], got["Answer"])["exact"] and midi_io.compare([Note(**n) for n in q], got["Question"])["exact"]
    assert "Transpose" in Path(r["files"]["steps"]).read_text(encoding="utf-8")


def test_turns_can_be_given_and_softened(svc):
    t = [{"start": 0, "voice": "answer"}, {"start": 2, "voice": "question"}, {"start": 12, "voice": "answer"}]
    r = svc.melody_dialogue(rows(), turns=t, bpm=60, soften="both", crossfade=1, answer_octave=0)
    assert [(x["voice"], x["enters_earlier_beats"]) for x in r["turns"]] == [("answer", 0), ("question", 1), ("answer", 1)], "nothing begins before the song"
    assert all(x["enters_earlier_beats"] == 0 for x in svc.melody_dialogue(rows(), turns=t, bpm=60, soften="none")["turns"])
    close = [{"start": 0, "voice": "answer"}, {"start": 1, "voice": "answer"}, {"start": 6, "voice": "question"}]
    assert svc.melody_dialogue(rows(), turns=close, bpm=60)["turns"][1]["enters_earlier_beats"] == 0, "a voice does not run into itself"


def test_a_long_melody_without_rests_is_cut_behind_its_long_notes():
    ns = [Note(60, i, 1, 80) for i in range(5)] + [Note(62, 5, 3, 80)] + [Note(64, 8 + i, 1, 80) for i in range(6)]
    t = dialogue.turns_of(ns, longest=10)
    assert [(x["start"], x["voice"]) for x in t] == [(0, "question"), (8, "answer")]


def test_a_dialogue_that_cannot_be_is_refused(svc):
    for k, why in (({"turns": [{"start": 0}, {"start": .5}]}, "no note begins"), ({"turns": [{"start": 6}, {"start": 12}]}, "before the first turn"), ({"turns": [{"start": 0, "voice": "choir"}]}, "question or answer"),
                   ({"turns": [{"start": 0}]}, "only one voice"), ({"answer_octave": -5}, "range of MIDI"), ({"answer": "Question"}, "different names"), ({"crossfade": 9}, "crossfade")):
        with pytest.raises(ValueError, match=why):
            svc.melody_dialogue(rows(), bpm=60, **k)
    with pytest.raises(ValueError, match="two notes at once"):
        svc.melody_dialogue(rows([(60, 0, 2, 80), (64, 0, 2, 80), (60, 6, 1, 80)]), bpm=60)
    with pytest.raises(ValueError, match="bpm is needed"):
        svc.melody_dialogue(rows())
    with pytest.raises(ValueError, match="either notes or track"):
        svc.melody_dialogue(bpm=60)


def test_rubs_with_other_tracks_of_the_project(svc):
    svc.project_create("Song", tempo=60)
    ev = lambda line: [Clip(start=0, length=16, notes=[NoteEv(pitch=p, start=s, duration=d, velocity=v) for p, s, d, v in line])]  # noqa: E731
    svc.project.tracks += [Track(name="Lead", role="lead", clips=ev(LINE)), Track(name="Low", role="counter", clips=ev([(47, 8, 2, 70)]))]
    r = svc.melody_dialogue(track="Lead", against=["Low"])
    assert [(x["voice"], x["pitches"], x["with"]) for x in r["rubs"]] == [("answer", [46, 47], "Low")]
    with pytest.raises(ValueError, match="no track 'Nobody'"):
        svc.melody_dialogue(track="Lead", against=["Nobody"])


def test_names_that_midi_cannot_hold_do_not_stop_the_plan(svc):
    assert set(svc.melody_dialogue(rows(), question="Вопрос", answer="Ответ", bpm=60)["parts"]) == {"Вопрос", "Ответ"}


# ------------------------------------------------------------------ ending
END = [{"bar": 113, "bars": 4, "chord": "Fdim"}, {"bar": 117, "bars": 4, "chord": "Bbm"}, {"bar": 121, "bars": 4, "chord": "Dm"}]


def test_the_ending_gets_faster_and_quieter(svc):
    r = svc.sequence_fade_out(END)
    per = [[n for n in r["notes"] if (b - 1) * 4 <= n["start"] < b * 4 - 1e-6] for b in range(113, 125)]
    count = [len(p) for p in per]
    assert count == sorted(count) and count[0] == 4 and count[-1] == 32 and set(count) == set(fading.SPEEDS)
    vel = [np.mean([n["velocity"] for n in p]) for p in per]
    assert vel[0] > vel[6] > vel[-1] and all(n["start"] + n["duration"] <= 124 * 4 for n in r["notes"])
    pcs = {"Fdim": {5, 8, 11}, "Bbm": {10, 1, 5}, "Dm": {2, 5, 9}}
    assert all({n["pitch"] % 12 for n in p} <= pcs[END[i // 4]["chord"]] for i, p in enumerate(per))
    assert max(n["pitch"] for n in per[-1][16:]) < max(n["pitch"] for n in per[-2])
    v = r["volume_points"]
    assert (v[0]["bar"], v[0]["db_below_now"], v[-1]["bar"], v[-1]["db_below_now"]) == (113, 0, 125, 42)


def test_the_ending_becomes_patterns_with_triplets(svc):
    r = svc.sequence_fade_out(END)
    p = svc.cubase_pattern_plan("Sequence", notes=r["notes"], chords=r["pattern_chords"], scales=[{"from_bar": 113, "to_bar": 124, "root": "F", "scale": "Locrian"}])
    assert [x["resolution"] for x in p["patterns"]] == [s["resolution"] for s in r["segments"]] and {"1/4T", "1/8T", "1/16T"} <= {x["resolution"] for x in p["patterns"]}
    d = json.loads(Path(p["files"]["plan"]).read_text(encoding="utf-8"))
    back = [n for x in d["patterns"] for n in cp.sounding(x)]
    assert midi_io.compare([Note(**n) for n in r["notes"]], back)["exact"] and cp.check(d["patterns"], midi_io.named_tracks(Path(p["files"]["midi"]))["Sequence"])["exact"]


def test_few_bars_still_reach_the_fastest_steps():
    assert fading.speeds(3) == [4, 12, 32] and fading.speeds(4, 8, 32) == [8, 12, 24, 32]
    for bad, why in ((dict(chords=[]), "no chords"), (dict(chords=END[:1] + END[2:]), "hole"), (dict(chords=END, slowest=5), "steps per bar"), (dict(chords=[{"bar": 1, "bars": 1, "chord": "Dm"}]), "two bars"),
                     (dict(chords=[{"bar": 1, "bars": 2.5, "chord": "Dm"}]), "whole bars"), (dict(chords=END, loud=40, soft=60), "soft <= loud")):
        with pytest.raises(ValueError, match=why):
            fading.ending(**bad)


def test_straight_steps_win_over_triplets():
    s = cp.spans([{"start": 0, "end": 4, "chord": "Dm"}], [], [])
    res = lambda step: cp.plan([Note(38, i * step, step * .7, 80) for i in range(round(4 / step))], s)["patterns"][0]  # noqa: E731
    assert [res(x)["resolution"] for x in (1, .5, .25, .125)] == ["1/4", "1/8", "1/16", "1/32"]
    assert [(res(x)["resolution"], res(x)["count"]) for x in (2 / 3, 1 / 3, 1 / 6)] == [("1/4T", 6), ("1/8T", 12), ("1/16T", 24)]


# ------------------------------------------------------------------ entries
def voice(starts, length, attack, release=.05, seconds=20, hz=220, level=.2):
    t = np.arange(SR * seconds) / SR
    y = np.zeros(t.size)
    for s in starts:
        u = t - s
        env = np.clip(u / attack, 0, 1) ** 2 * np.clip((length + release - u) / release, 0, 1)
        y += level * np.where((u >= 0) & (u < length + release), env, 0) * np.sin(2 * np.pi * hz * t)
    return np.stack([y, y], 1)


def test_abrupt_and_soft_entries_are_told_apart():
    hard = compare.entries(voice([4, 12], 3, .005), SR, [4, 12])
    assert hard["abrupt"] == 2 and "slower attack" in hard["problems"][0]
    soft = compare.entries(voice([3.5, 11.5], 3.5, .9), SR, [4, 12])
    assert soft["abrupt"] == 0 and not soft["problems"] and soft["median_rise_db_100ms"] < 6
    assert compare.entries(voice([4], 3, .005), SR, [4, 12])["all"][1]["silent"]
    with pytest.raises(ValueError, match="silent"):
        compare.entries(voice([4], 3, .1) * 0, SR, [4])
    with pytest.raises(ValueError, match="from_bar"):
        compare.entries(voice([4], 3, .1), SR, [100])


def test_a_hole_between_the_voices_is_found():
    q = voice([0], 3.9, .05, hz=330)
    assert compare.entries(voice([4.3], 3, .8), SR, [4], q)["holes"] == 1
    ok = compare.entries(voice([3.5], 3.5, .8), SR, [4], voice([0], 3.9, .05, release=.8, hz=330))
    assert ok["holes"] == 0 and ok["all"][0]["hole_db"] < 6
    rest = compare.entries(voice([3.5], 3.5, .8), SR, [4], voice([0], 3, .05, hz=330))
    assert rest["holes"] == 0 and rest["after_a_rest"] == 1, "a rest of the melody is not a fault"


def test_entries_from_a_dialogue_plan(svc):
    d = svc.melody_dialogue(rows(), bpm=60)
    for name, y in (("Q", voice([0], 3.9, .05, release=.6)), ("A", voice([5.5], 4.5, .9))):
        sf.write(svc.cfg.ws / f"{name}.wav", y, SR, subtype="FLOAT")
    r = svc.sound_check_entries(str(svc.cfg.ws / "A.wav"), plan_id=d["plan_id"], other_audio_path=str(svc.cfg.ws / "Q.wav"))
    assert [e["bar"] for e in r["all"]] == [2.5] and r["abrupt"] == 0
    assert svc.sound_check_entries(str(svc.cfg.ws / "A.wav"), starts=[14], from_bar=3, bpm=60)["all"][0]["bar"] == 4.5
    for k in ({}, {"starts": [1], "plan_id": d["plan_id"]}, {"starts": [1]}):
        with pytest.raises(ValueError):
            svc.sound_check_entries(str(svc.cfg.ws / "A.wav"), **k)
    with pytest.raises(KeyError):
        svc.sound_check_entries(str(svc.cfg.ws / "A.wav"), plan_id="nothing")


# ------------------------------------------------------------------ two exports
def bars(db, seconds=1.0):
    t = np.arange(round(SR * seconds)) / SR
    y = np.concatenate([10 ** (v / 20) * np.sin(2 * np.pi * 110 * t) for v in db])
    return np.stack([y, y], 1)


def export(root, name, **tracks):
    d = root / "audio" / name
    d.mkdir(parents=True)
    for i, (n, y) in enumerate(tracks.items()):
        n = n.replace("_", " ")
        sf.write(d / (f"{name} - {n}.wav" if n == "Stereo Out" else f"{name} - {i:02d} - {n}.wav"), y, SR, subtype="FLOAT")
    return str(d)


RISE = [-40, -38, -36, -34, -32, -30, -28, -26, -14, -12, -12, -12, -14, -12, -12, -12]


def test_a_compressor_that_flattens_the_rise_is_found(svc):
    squeezed = [v / 2 - 4 for v in RISE]
    old = export(svc.cfg.ws, "old", Pad=bars(RISE), Lead=bars([-20] * 16), Stereo_Out=bars(RISE))
    new = export(svc.cfg.ws, "new", Pad=bars(squeezed), Lead=bars([-17] * 16), Stereo_Out=bars([v + 3 for v in RISE]))
    r = svc.mixing_compare_exports(new, old, [{"name": "Intro", "from_bar": 1, "to_bar": 8}, {"name": "Theme", "from_bar": 9, "to_bar": 16}], bpm=240)
    assert r["tracks"]["Pad"]["quiet_bars_change_db"] - r["tracks"]["Pad"]["loud_bars_change_db"] > 8
    assert [p for p in r["problems"] if "flattened" in p and "'Pad'" in p] and not any("Lead" in p for p in r["problems"])
    lead = r["tracks"]["Lead"]["sections"]
    assert [s["section"] for s in lead] == ["Intro", "Theme"] and lead[1]["rms_db"][1] - lead[1]["rms_db"][0] == pytest.approx(3, abs=.2) and lead[1]["change_against_the_mix_db"] == pytest.approx(0, abs=.2)
    assert lead[0]["bands_change_db"]["60-120"] == pytest.approx(3, abs=.3)


def test_exports_that_begin_at_different_bars_are_lined_up(svc):
    old = export(svc.cfg.ws, "old", Pad=bars(RISE))
    new = export(svc.cfg.ws, "new", Pad=bars(RISE[8:]))
    r = svc.mixing_compare_exports(new, old, [{"name": "Theme", "from_bar": 9, "to_bar": 16}], from_bar=9, before_from_bar=1, bpm=240)
    a, b = r["tracks"]["Pad"]["sections"][0]["rms_db"]
    assert a == b and r["tracks"]["Pad"]["loud_bars_change_db"] == 0
    with pytest.raises(ValueError, match="both exports"):
        svc.mixing_compare_exports(new, old, [{"name": "x", "from_bar": 9, "to_bar": 16}], from_bar=9, tracks=["Bass"], bpm=240)
    with pytest.raises(ValueError, match="sections"):
        svc.mixing_compare_exports(new, old, bpm=240)


def test_a_jump_in_the_fade_is_named_with_its_track(svc):
    fade = [-14, -16, -18, -20, -23, -26, -30, -36]
    drone = [-20, -22, -24, -17, -29, -32, -36, -42]
    d = export(svc.cfg.ws, "end", Drone=bars(drone), Pad=bars([v - 6 for v in fade]), Stereo_Out=bars([-14, -16, -18, -15, -23, -26, -30, -36]))
    r = svc.mixing_check_levels(d, 1, 8, "fade_out", bpm=240)
    assert "bar 4 goes the other way (Drone)" in r["problems"][0] and r["tracks"]["Pad"]["as_expected"] and {"bar": 4, "db": 7.0} in r["tracks"]["Drone"]["jumps"]
    assert svc.mixing_check_levels(d, 5, 8, "fade_out", bpm=240)["problems"] == []
    assert svc.mixing_check_levels(d, 5, 8, "rise", bpm=240)["problems"]
    assert list(svc.mixing_check_levels(d, 1, 8, tracks=["Pad"], bpm=240)["tracks"]) == ["Pad"]
    for bad, why in (((9, 12), "not in this export"), ((4, 4), "from_bar < to_bar")):
        with pytest.raises(ValueError, match=why):
            svc.mixing_check_levels(d, *bad, bpm=240)
    with pytest.raises(ValueError, match="no file for"):
        svc.mixing_check_levels(d, 1, 8, tracks=["Bass"], bpm=240)


def test_a_round_top_is_not_a_cut():
    """Seen in a real export: a slow wave passed its top with two steps of exactly zero."""
    steps = np.array([309.47, 208.85, 129.94, 72.72, 33.74, 10.73, 0, 0, 7.87, 21.34, 39.58, 59.01]) * 1e-6
    smooth = np.concatenate([np.linspace(0, .1819, 500), .182 + np.cumsum(steps)])
    x = np.stack([smooth, smooth], 1).astype("float32")
    d = np.abs(np.diff(x[:, 0]))
    assert ((d[:-1] < 1e-7) & (d[1:] < 1e-7)).any(), "the file really holds equal samples"
    assert faults.flat_tops(x, SR) == []
    t = np.arange(SR) / SR
    for hz in (40, 440):
        y = np.sin(2 * np.pi * hz * t + .3)
        for top in (.99, .9):
            assert faults.flat_tops(np.stack([np.clip(y, -top, top)] * 2, 1) * .2, SR), (hz, top)
        assert faults.flat_tops(np.stack([y, y], 1) * .2, SR) == []


def test_the_operations_are_registered_and_named_in_the_instructions(svc):
    from nocturne.gateway import server
    registry.collect(svc)
    for n in ("melody_dialogue", "sequence_fade_out", "sound_check_entries", "mixing_compare_exports", "mixing_check_levels"):
        json.dumps(registry.REGISTRY[n].describe())
        assert n in server.INSTRUCTIONS
