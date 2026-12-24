"""0.4.8 audit: section windows, non-Latin titles, CC-only tracks in the SMF writer."""
import pytest

from nocturne.ir.model import (CCEv, Clip, CompositionBlock, Marker, NoteEv, ProgramEv, Project, TempoMap, TempoPoint, TimeSig, Track)
from nocturne.midi import smf


def project(title="T", **kw):
    p = Project(title=title, **kw)
    p.blocks = [CompositionBlock(name=n, start=16 * i, end=16 * (i + 1), tonal_center=2, mode="aeolian") for i, n in enumerate("ABC")]
    p.markers = [Marker(beat=b.start, end_beat=b.end, name=b.name) for b in p.blocks]
    p.tracks = [Track(name="Lead", role="lead", clips=[Clip(start=0, length=48, notes=[
        NoteEv(pitch=60 + i, start=4 * i, duration=2) for i in range(12)])])]
    return p


def window(p, tmp_path, a, b):
    smf.export_project(p, tmp_path / "w.mid", window=(a, b))
    return smf.read_smf(tmp_path / "w.mid")


@pytest.mark.parametrize("i", [0, 1, 2])
def test_window_contains_its_own_section(tmp_path, i):
    d = window(project(), tmp_path, 16 * i, 16 * (i + 1))
    assert [(n["pitch"], n["start"]) for n in d["tracks"][1]["notes"]] == [(60 + 4 * i + k, 4.0 * k) for k in range(4)]


def test_window_keeps_sounding_note_and_controller_state(tmp_path):
    p = project()
    p.tracks[0].clips = [Clip(start=0, length=48, notes=[NoteEv(pitch=40, start=0, duration=48)],
                              cc=[CCEv(time=1, controller=1, value=99), CCEv(time=20, controller=1, value=10)],
                              programs=[ProgramEv(time=0, program=5), ProgramEv(time=40, program=9)])]
    t = window(p, tmp_path, 16, 32)["tracks"][1]
    assert [(n["start"], n["duration"]) for n in t["notes"]] == [(0.0, 16.0)]
    assert [(c["time"], c["value"]) for c in t["cc"]] == [(0.0, 99), (4.0, 10)]
    assert [(c["time"], c["program"]) for c in t["programs"]] == [(0.0, 5)]


def test_window_meter_and_tempo_ramp(tmp_path):
    p = project(tempo_map=TempoMap(points=[TempoPoint(beat=0, bpm=60, ramp=True), TempoPoint(beat=32, bpm=120)],
                                   time_sigs=[TimeSig(bar=1), TimeSig(bar=5, num=3), TimeSig(bar=7, num=4)]))
    d = window(p, tmp_path, 16, 32)  # bar 5 (3/4), bar 7 (4/4) six beats later
    assert [(s["beat"], s["num"]) for s in d["time_signatures"]] == [(0.0, 3), (6.0, 4)]
    assert d["tempo"][0]["bpm"] == pytest.approx(90, abs=1) and d["tempo"][-1]["bpm"] == pytest.approx(120, abs=1)


def test_window_file_is_not_longer_than_the_section(tmp_path):
    import mido
    smf.export_project(project(), tmp_path / "w.mid", window=(16, 32))
    assert max(sum(m.time for m in t) for t in mido.MidiFile(tmp_path / "w.mid").tracks) <= 16 * smf.PPQ


def test_cyrillic_names_survive(tmp_path):
    p = project("Холодный собор")
    p.tracks[0].name = "Лид"
    p.markers[0].name = "Вступление"
    smf.export_project(p, tmp_path / "c.mid")
    d = smf.read_smf(tmp_path / "c.mid")
    assert [t["name"] for t in d["tracks"]] == ["Холодный собор", "Лид"]
    assert d["markers"][0]["text"] == "Вступление" or any(m["text"] == "Вступление" for m in d["markers"])


def test_reads_latin1_files_of_other_programs(tmp_path):
    import mido
    mf = mido.MidiFile(charset="latin-1")
    mf.tracks.append(mido.MidiTrack([mido.MetaMessage("track_name", name="Flûte", time=0)]))
    mf.save(tmp_path / "l.mid")
    assert smf.read_smf(tmp_path / "l.mid")["tracks"][0]["name"] == "Flûte"


def test_controller_only_track_is_written(tmp_path):
    p = project()
    p.tracks.append(Track(name="CC", clips=[Clip(start=0, length=8, cc=[CCEv(time=2, controller=74, value=64)])]))
    smf.export_project(p, tmp_path / "f.mid")
    assert smf.read_smf(tmp_path / "f.mid")["tracks"][2]["cc"][0]["value"] == 64
