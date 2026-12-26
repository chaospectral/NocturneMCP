"""1.3.0: track archives (reading, writing curves, patterns, notes), the tempo track, checks under a changing tempo, and a finale that gets faster.

The small archive below has the shape of one written by Cubase Pro 16.0.5; the numbers in it were chosen by hand."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from nocturne import registry
from nocturne.config import Config
from nocturne.export import tempo_track
from nocturne.export.track_archive import Archive, FADER, VOLUME, fader
from nocturne.scaler import midi_io
from nocturne.service_ext import NocturneServiceExt
from nocturne.theory.core import Note

SR = 8000


def lane(i, tag, dev_id, dev, points, define):
    d = f'<obj class="Dev" name="Track Device" ID="{dev_id}"><string name="Device Name" value="{dev}"/></obj>' if define else f'<obj name="Track Device" ID="{dev_id}"/>'
    ev = "".join(f'<obj class="MParamEvent" ID="{i}{k}9"><float name="Start" value="{(b - 1) * 1920}"/><float name="Value" value="{v}"/></obj>' for k, (b, v) in enumerate(points))
    return (f'<obj class="MAutomationTrackEvent" ID="{i}1"><obj class="MAutomationTrack" name="Node" ID="{i}2">{f"<list name=%sEvents%s type=%sobj%s>{ev}</list>".replace("%s", chr(34)) if points else ""}</obj>{d}<int name="Tag" value="{tag}"/></obj>')


def track(i, name, events="", lanes="", model="", cls="MInstrumentTrackEvent"):
    return (f'<obj class="{cls}" ID="{i}"><float name="Length" value="7680"/><obj class="MListNode" name="Node" ID="{i}5"><string name="Name" value="{name}" wide="true"/><list name="Events" type="obj">{events}</list></obj>{model}'
            f'<obj class="MAutomationNode" name="Automation" ID="{i}6"><list name="Tracks" type="obj">{lanes}</list></obj></obj>')


NOTE = '<obj class="MMidiNote" ID="7%d"><float name="Start" value="%s"/><float name="Length" value="%s"/><int name="Data1" value="%d"/><int name="Data2" value="%d"/><float name="HrData" value=".5"/></obj>'
PART = ('<obj class="MMidiPartEvent" ID="7001"><float name="Start" value="1920"/><float name="Length" value="1920"/><obj class="MMidiPart" name="Node" ID="7002"><string name="Name" value="P"/><list name="Events" type="obj">'
        + NOTE % (1, 0, 480, 60, 80) + NOTE % (2, 960, 240, 63, 90) + '</list></obj></obj>')


def pattern_model():
    step = lambda k, on, vel, tie="": f'<member name="{k}">{"<int name=%sState%s value=%s1%s/>".replace("%s", chr(34)) if on else ""}<float name="Velocity" value="{(vel - 1) / 126}"/><float name="Length" value=".5"/>{tie}</member>'  # noqa: E731
    tie = '<int name="Tie" value="2"/>'
    lanes = []  # D Phrygian, 48..60 by default: C Bb A G F Eb D C
    for j in range(8):
        inner = {6: step(0, 1, 100) + step(4, 1, 90, tie) + step(5, 1, 90), 5: step(2, 1, 70) + step(3, 0, 100)}.get(j, "")
        lanes.append(f'<member name="{j}"><int name="NrOfSteps" value="16"/><member name="Steps">{inner or chr(10)}</member></member>')
    return ('<member name="PatternEditorModel"><int name="Version" value="1"/><member name="Patterns"><member name="0"><string name="Name" value="A1 Dm" wide="true"/><float name="Swing" value="0"/><int name="NrOfSteps" value="16"/><int name="StepResolution" value="3"/>'
            f'<member name="ScaleInfo"><int name="rootKey" value="2"/><int name="mask" value="-77941333"/></member><member name="MelLanes">{"".join(lanes)}</member></member></member><int name="ActivePattern" value="0"/></member>')


def event(i, bar, bars, flags=""):
    return f'<obj class="MPatternEvent" ID="{i}">{flags}<float name="Start" value="{(bar - 1) * 1920}"/><float name="Length" value="{bars * 1920}"/><int name="priority" value="1"/><int name="patternNr" value="0"/></obj>'


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path)))


@pytest.fixture
def song(svc):
    seq = track(21, "Sequence", event(801, 1, 2) + event(802, 3, 1, '<int name="Flags" value="2"/>'),
                lane(31, 1025, 900, "", [(1, .5), (5, .7), (9, .6)], True) + lane(32, 4097, 901, "Sends\\Slot", [(1, .3)], True) + lane(33, 4267, 902, "Slot\\ABC", [], True), pattern_model())
    pad = track(22, "Pad", PART, lane(34, 1025, 903, "", [(1, .7857142857142857)], True) + lane(35, 4201, 904, "Panner", [], True))
    stack = (f'<obj class="MFolderTrack" ID="41"><obj class="MDeviceTrackEvent" name="GroupTrackEvent" ID="42"><obj class="MListNode" name="Node" ID="43"><string name="Name" value="Stack"/></obj></obj>'
             f'<obj class="MListNode" name="Node" ID="44"><string name="Name" value="Stack"/><list name="Tracks" type="obj">{track(23, "Layer")}</list></obj></obj>')
    f = Path(svc.cfg.ws) / "song.xml"
    f.write_text(f'<?xml version="1.0" encoding="utf-8"?>\n<tracklist2><list name="track" type="obj">{seq}{pad}{stack}</list></tracklist2>', encoding="utf-8")
    return str(f)


# ------------------------------------------------------------------ reading
def test_an_archive_is_read(svc, song):
    a = Archive(song)
    assert set(a.tracks) == {"Sequence", "Pad", "Stack", "Layer"} and not a.twice, "the bus of a stack is no second track"
    assert [(n.pitch, n.start, n.duration, n.velocity) for n in a.notes("Pad")[0]] == [(60, 4, 1, 80), (63, 6, .5, 90)]
    ns = a.notes("Sequence")[0]
    assert [(n.pitch, n.start, round(n.duration, 4), n.velocity) for n in ns[:3]] == [(50, 0, .125, 100), (51, .5, .125, 70), (50, 1, .375, 90)], "default keys 48..60, a step that is off, a tie"
    assert len(ns) == 6 and ns[3].start == 4 and max(n.start for n in ns) < 8, "a pattern repeats inside its event; a muted event is silent"
    r = svc.cubase_archive_read(song)
    assert r["tracks"]["Sequence"]["curves"][0]["points"] == 3 and r["lost_references"] == [] and Path(r["curves_csv"]).read_text(encoding="utf-8-sig").count("\n") == 6
    assert [c["lane"] for c in svc.cubase_archive_read(song, track="Sequence")["tracks"]["Sequence"]["curves"]] == ["volume", "send 1"]
    bad = Path(song).with_name("bad.xml")
    for text, why in (("<MasterTrack/>", "no track archive"), ("<a>", "no readable XML")):
        bad.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match=why):
            Archive(bad)


def test_the_fader_table_rises_and_meets_its_points():
    assert [fader(d) for d, _ in FADER] == pytest.approx([v for _, v in FADER]) and fader(-200) == 0
    v = [fader(x / 10) for x in range(-900, 61)]
    assert v == sorted(v) and fader(0) == pytest.approx(22 / 28)
    with pytest.raises(ValueError, match="6.02"):
        fader(7)


# ------------------------------------------------------------------ writing
def test_curves_are_written_into_a_copy(svc, song):
    old = Path(song).read_bytes()
    r = svc.cubase_archive_write(song, curves=[{"track": "Sequence", "points": [{"bar": 4, "db": 0}, {"bar": 6, "db": -5.98}], "whole": False}, {"track": "Pad", "lane": "pan", "points": [{"bar": 1, "value": .5}, {"bar": 3, "value": .2}]},
                                                 {"track": "Sequence", "tag": 4302, "device": "Slot\\ABC", "points": [{"bar": 1, "value": .1}]}])
    assert Path(song).read_bytes() == old and r["status"] == "PLAN_ONLY" and all(r["verified_in_the_file"].values()) and r["other_tracks_unchanged"] == 2
    a = Archive(r["file"])
    assert a.curve("Sequence new", VOLUME) == [(1, .5), (4, round(22 / 28, 6)), (6, round(16 / 28, 6)), (9, .6)], "points outside the given bars stay, those inside go"
    assert a.curve("Sequence new", ("4302", "Slot\\ABC")) == [(1, .1)] and a.curve("Pad new", ("4201", "Panner")) == [(1, .5), (3, .2)]
    assert "Sequence" not in a.tracks and not a.faults()["lost_references"]
    c = svc.cubase_archive_compare(song, r["file"], {"Sequence": "Sequence new", "Layer": "Layer"})
    assert not c["equal"] and c["equal_tracks"] == ["Layer"] and c["tracks"]["Sequence"]["notes_equal"] and [d["lane"] for d in c["tracks"]["Sequence"]["curves_differ"]] == ["volume", "4302"]
    assert svc.cubase_archive_compare(song, song)["equal"]


def test_patterns_and_notes_are_written_without_the_mouse(svc, song):
    r = svc.sequence_fade_out([{"bar": 1, "bars": 4, "chord": "Dm"}], slowest=4, fastest=32)
    p = svc.cubase_pattern_plan("Sequence", notes=r["notes"], chords=r["pattern_chords"], scales=[{"from_bar": 1, "to_bar": 4, "root": "D", "scale": "Phrygian"}])
    long = svc.cubase_pattern_plan("Sequence", notes=[{"pitch": 38, "start": 0, "duration": 1.2, "velocity": 101}, {"pitch": 39, "start": 1.5, "duration": .2, "velocity": 60}, {"pitch": 38, "start": 3.75, "duration": .1, "velocity": 1}],
                                   chords=[{"bar": 1, "bars": 1, "chord": "Dm"}], scales=[{"from_bar": 1, "to_bar": 1, "root": "D", "scale": "Phrygian"}])
    f = Path(svc.cfg.ws) / "pad.mid"
    midi_io.write_midi(f, {"Pad": [Note(50, 5, 2, 70), Note(57, 5, 6.5, 71)]}, 120, 4)
    for plan in (p, long):
        w = svc.cubase_archive_write(song, patterns={"Sequence": plan["plan_id"]}, notes={"Pad": str(f)}, suffix=" v2")
        assert w["verified_in_the_file"] == {"Sequence: notes": True, "Pad: notes": True}
        a = Archive(w["file"])
        assert [(n.pitch, n.start) for n in a.notes("Pad v2")[0]] == [(50, 5), (57, 5)]
        assert a.curve("Sequence v2", VOLUME) == [(1, .5), (5, .7), (9, .6)], "new notes leave the curves alone"
        text = Path(w["file"]).read_text(encoding="utf-8")
        assert not re.search(r"<(member|list)\b[^>]*/>", text), "Cubase crashes on empty containers that close themselves"
    part = next(e for e in ET.parse(w["file"]).getroot().iter("obj") if e.get("class") == "MMidiPartEvent")
    assert (part.find("./float[@name='Start']").get("value"), part.find("./float[@name='Length']").get("value")) == ("1920.0", "3840.0")


def test_what_is_not_known_is_refused(svc, song):
    plan = lambda scale: svc.cubase_pattern_plan("Sequence", notes=[{"pitch": 38, "start": 0, "duration": .2, "velocity": 80}], chords=[{"bar": 1, "bars": 1, "chord": "Dm"}], scales=[{"from_bar": 1, "to_bar": 1, "root": "D", "scale": scale}] if scale else None)["plan_id"]  # noqa: E731
    pts = [{"bar": 1, "db": 0}]
    for k, why in (({}, "give curves"), ({"patterns": {"Sequence": plan("Harmonic Minor")}}, "is not known"), ({"patterns": {"Sequence": plan(None)}}, "without a scale"), ({"patterns": {"Pad": plan("Phrygian")}}, "no pattern event yet"),
                   ({"curves": [{"track": "Nobody", "points": pts}]}, "no track 'Nobody'"), ({"curves": [{"track": "Pad", "lane": "send 1", "points": pts}]}, "no lane 'send 1'"), ({"curves": [{"track": "Pad", "tag": 1, "device": "X", "points": [{"bar": 1, "value": 0}]}]}, "take as a model"),
                   ({"curves": [{"track": "Pad", "lane": "pan", "points": pts}]}, "db is for volume"), ({"curves": [{"track": "Pad", "points": [{"bar": 1, "db": 0, "value": 1}]}]}, "db or value"), ({"curves": [{"track": "Pad", "points": [{"bar": 1, "value": 2}]}]}, "0..1"),
                   ({"curves": [{"track": "Pad", "points": pts}], "suffix": ""}, "another name")):
        with pytest.raises(ValueError, match=re.escape(why)):
            svc.cubase_archive_write(song, **k)
    assert not list((Path(svc.cfg.ws) / "cubase" / "archives").rglob("*_changed.xml"))


# ------------------------------------------------------------------ tempo
RISE = [{"bar": 1, "bpm": 60}, {"bar": 5, "bpm": 60}, {"bar": 13, "bpm": 120}]


def test_the_tempo_track(svc):
    r = svc.cubase_tempo_track([*RISE, {"bar": 14, "bpm": 80, "jump": True}], 16)
    root = ET.parse(r["file"]).getroot()
    ev = [(float(e[0].get("value")), int(e[1].get("value"))) for e in root.iter("obj") if e.get("class") == "MTempoEvent"]
    assert ev[0] == (60, 0) and ev[1] == (60.938, 16 * 480) and ev[-1] == (80, 13 * 4 * 480) and len(ev) == 1 + 32 + 2 == r["steps"]
    assert ev[-2] == (120, 12 * 4 * 480), "a jump keeps the old tempo up to its bar"
    ids = [o.get("ID") for o in root.iter("obj")]
    assert len(ids) == len(set(ids)) and {q.get("ID") for q in root.iter("root")} <= set(ids)
    at = {int(k): v for k, v in json.loads(Path(r["bars"]).read_text(encoding="utf-8"))["seconds"].items()}
    assert at[5] == 16 and at[13] == pytest.approx(16 + 32 * 60 * np.log(2) / 60, abs=.01) and at[14] - at[13] == 2 and at[16] == r["length_s"] == pytest.approx(at[14] + 6)
    for bad, why in (([], "bars from 1"), ([{"bar": 1, "bpm": 500}], "20..300"), ([{"bar": 1.1, "bpm": 60}], "whole beats"), ([{"bar": 1, "bpm": 60}, {"bar": 1, "bpm": 70}], "each once")):
        with pytest.raises(ValueError, match=why):
            tempo_track.tempo_map(bad)


def test_checks_cut_at_the_right_bars_when_the_tempo_rises(svc):
    tm = tempo_track.tempo_map(RISE)
    at = [tm.beats_to_seconds(b * 4) for b in range(17)]
    db = [-30 + b for b in range(16)]
    y = np.zeros(round(at[-1] * SR))
    for b, v in enumerate(db):
        a, z = round(at[b] * SR), round(at[b + 1] * SR)
        y[a:z] = 10 ** (v / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * np.arange(z - a) / SR)
    for name, x in (("old", y), ("new", np.where(np.arange(len(y)) >= at[8] * SR, y / 2, y))):
        d = Path(svc.cfg.ws) / name
        d.mkdir()
        sf.write(d / "Stereo Out.wav", np.stack([x, x], 1), SR, subtype="FLOAT")
    old, new = str(Path(svc.cfg.ws) / "old"), str(Path(svc.cfg.ws) / "new")
    r = svc.mixing_check_levels(old, 1, 16, "rise", tempo=RISE)
    assert r["tracks"]["Stereo Out"]["db"] == pytest.approx(db, abs=.15) and not r["problems"]
    assert svc.mixing_check_levels(old, 9, 16, tempo=RISE)["tracks"]["Stereo Out"]["db"] == pytest.approx(db[8:], abs=.15)
    assert svc.mixing_check_levels(old, 1, 16, bpm=60)["tracks"]["Stereo Out"]["db"][-3:] != pytest.approx(db[-3:], abs=.5), "one tempo for all bars would measure other bars"
    q = svc.mixing_check_levels(new, 1, 16, "rise", tempo=RISE, phrase=4)
    assert q["bars"] == [1, 16] and len(q["tracks"]["Stereo Out"]["db"]) == 4 and [w["bar"] for w in q["tracks"]["Stereo Out"]["against_it"]] == [9]
    c = svc.mixing_compare_exports(new, old, [{"name": "slow", "from_bar": 1, "to_bar": 8}, {"name": "fast", "from_bar": 9, "to_bar": 16}], tempo=RISE)["tracks"]["Stereo Out"]
    assert [round(s["rms_db"][1] - s["rms_db"][0], 1) for s in c["sections"]] == [0, -6] and c["quiet_bars_change_db"] == 0 and c["loud_bars_change_db"] == -6
    assert [s["section"] for s in svc.mixing_check_stems(old, sections=[{"name": "fast", "from_bar": 9, "to_bar": 16}], tempo=RISE)["main"]["sections"]] == ["fast"]
    with pytest.raises(ValueError, match="not both"):
        svc.mixing_check_levels(old, 1, 16, bpm=60, tempo=RISE)
    with pytest.raises(ValueError, match="phrase"):
        svc.mixing_check_levels(old, 1, 4, tempo=RISE, phrase=4)


def test_a_project_with_a_rising_tempo_needs_no_extra_words(svc):
    svc.project_create("Song", tempo=60)
    svc.project.tempo_map = tempo_track.tempo_map(RISE)
    secs, _ = svc._sections([{"name": "x", "from_bar": 13, "to_bar": 13}], 5, None, 4)
    assert secs[0]["end_s"] - secs[0]["start_s"] == pytest.approx(2) and svc._bar_times(13, 14, None, 4, None) == pytest.approx([0, 2, 4])


# ------------------------------------------------------------------ finale
CH = [{"bar": 121, "bars": 16, "chord": "Dm"}, {"bar": 137, "bars": 8, "chord": "Bbm"}, {"bar": 145, "bars": 8, "chord": "Ebm"}, {"bar": 153, "bars": 8, "chord": "Dm"}]


def test_the_finale_grows_and_stops_for_breath(svc):
    r = svc.finale_accelerate(CH, 60, 150, calm=[{"bar": 145, "bars": 4}], breath=[152], after_bpm=60)
    per = lambda k, b: [n for n in r["parts"][k] if (b - 1) * 4 - .02 <= n["start"] < b * 4 - .02]  # noqa: E731
    assert len(per("Sequence", 121)) < len(per("Sequence", 138)) < len(per("Sequence", 160)) == 16
    assert not per("Sequence", 152) and not per("Bass", 152) and len(per("Drums", 152)) == 2, "one hit, then nothing"
    assert all(not per("Bass", b) and {n["pitch"] for n in per("Drums", b)} == {36} for b in range(145, 149)), "a heartbeat"
    assert np.mean([n["velocity"] for n in per("Sequence", 146)]) < np.mean([n["velocity"] for n in per("Sequence", 144)]) - 20
    assert 57 in {n["pitch"] for n in per("Drums", 153)} and 57 in {n["pitch"] for n in per("Drums", 161)}, "a crash after the breath and at the end"
    assert not per("Bass", 121) and per("Bass", 160) and "not_minor" not in r
    assert r["tempo"][0] == {"bar": 121, "bpm": 60} and r["tempo"][-2:] == [{"bar": 161, "bpm": 150}, {"bar": 162, "bpm": 60}] and [p["bpm"] for p in r["tempo"][:-1]] == sorted(p["bpm"] for p in r["tempo"][:-1])
    assert r == {**svc.finale_accelerate(CH, 60, 150, calm=[{"bar": 145, "bars": 4}], breath=[152], after_bpm=60), "file": r["file"]}, "the same seed, the same finale"


def test_the_threat_is_short_and_never_on_the_beat(svc):
    r = svc.finale_accelerate(CH, 60, 150)
    chord = lambda b: next({"Dm": {2, 5, 9}, "Bbm": {10, 1, 5}, "Ebm": {3, 6, 10}}[c["chord"]] for c in CH if (c["bar"] - 1) * 4 <= b < (c["bar"] - 1 + c["bars"]) * 4)  # noqa: E731
    foreign = [n for n in r["parts"]["Sequence"] if n["pitch"] % 12 not in chord(n["start"])]
    assert foreign and all(n["duration"] < .15 and n["start"] % 4 for n in foreign) and all(n["pitch"] % 12 in chord(n["start"]) for n in r["parts"]["Bass"])
    minor = svc.finale_accelerate([{"bar": 1, "bars": 16, "chord": "Dm"}], 60, 120, root="D", scale="Natural Minor")
    assert {n["pitch"] % 12 for n in minor["parts"]["Sequence"]} == {2, 5, 9, 10}, "in D minor the neighbour is Bb, not Eb"
    assert svc.finale_accelerate([{"bar": 1, "bars": 16, "chord": "Bb"}], 60, 120)["not_minor"] == ["bar 1 Bb"]


def test_the_finale_goes_into_patterns_and_into_the_archive(svc, song):
    r = svc.finale_accelerate([{"bar": 1, "bars": 16, "chord": "Dm"}, {"bar": 17, "bars": 8, "chord": "Dm"}], 60, 150, breath=[16])
    p = svc.cubase_pattern_plan("Sequence", notes=r["parts"]["Sequence"], chords=r["pattern_chords"], scales=[{"from_bar": 1, "to_bar": 24, "root": "D", "scale": "Phrygian"}])
    assert not p["problems"] and svc.cubase_archive_write(song, patterns={"Sequence": p["plan_id"]})["verified_in_the_file"] == {"Sequence: notes": True}
    assert set(midi_io.named_tracks(Path(r["file"]))) == {"Sequence", "Bass", "Drums"}


def test_a_finale_that_cannot_be_is_refused(svc):
    ok = dict(chords=CH, start_bpm=60, end_bpm=150)
    for k, why in (({"chords": CH[:1] + CH[2:]}, "hole"), ({"chords": [{"bar": 1, "bars": 8, "chord": "Dm"}]}, "16 bars"), ({"end_bpm": 50}, "start_bpm < end_bpm"), ({"breath": [121]}, "not at its edges"), ({"breath": [146], "calm": [{"bar": 145, "bars": 4}]}, "at once"), ({"root": "D"}, "belong together"), ({"low": 80}, "low 24")):
        with pytest.raises(ValueError, match=why):
            svc.finale_accelerate(**{**ok, **k})


def test_the_new_operations_are_registered_and_named_in_the_instructions(svc):
    from nocturne.gateway import server
    registry.collect(svc)
    for n in ("cubase_archive_read", "cubase_archive_write", "cubase_archive_compare", "cubase_tempo_track", "finale_accelerate"):
        json.dumps(registry.REGISTRY[n].describe())
        assert n in server.INSTRUCTIONS
