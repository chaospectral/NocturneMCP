"""0.5.0: refining a project that lives in Cubase (MIDI / DAWproject in, only the changes out)."""
import json
import zipfile
from pathlib import Path

import mido
import pytest

from nocturne.config import Config
from nocturne.midi.smf import read_smf
from nocturne.service_ext import NocturneServiceExt

T = 480  # Cubase writes 480 ticks per quarter


@pytest.fixture
def svc(tmp_path):
    return NocturneServiceExt(Config(home=str(tmp_path), workspace=str(tmp_path / "ws"), library_roots=[str(tmp_path)]))


def track(name, notes, cc=(), ch=0, charset_name=None):
    """notes: (pitch, start, dur) in beats"""
    ev = [(0, 0, mido.MetaMessage("track_name", name=name))]
    for p, s, d in notes:
        ev += [(round(s * T), 2, mido.Message("note_on", note=p, velocity=90, channel=ch)), (round((s + d) * T), 1, mido.Message("note_off", note=p, velocity=64, channel=ch))]
    ev += [(round(t * T), 1, mido.Message("control_change", control=c, value=v, channel=ch)) for t, c, v in cc]
    out, last = mido.MidiTrack(), 0
    for t, _, m in sorted(ev, key=lambda e: e[:2]):
        out.append(m.copy(time=t - last))
        last = t
    return out


LEAD = [(74, 0, 2), (77, 2, 1), (76, 3, 1), (72, 4, 2), (69, 6, 2), (74, 8, 4), (81, 16, 2), (79, 18, 2), (77, 20, 4), (74, 24, 6)]
BASS = [(38, 0, 4), (36, 4, 4), (38, 8, 8), (34, 16, 8), (38, 24, 8)]
PADS = [(p, s, 8) for s, ch in ((0, (62, 65, 69)), (8, (62, 65, 69)), (16, (58, 62, 65)), (24, (62, 65, 69))) for p in ch]


def song(path, lead=LEAD, bass=BASS, extra=(), names=("Мелодия", "Bass", "Pad"), charset="utf-8", markers=True, bpm=80):
    mf = mido.MidiFile(type=1, ticks_per_beat=T, charset=charset)
    c = mido.MidiTrack([mido.MetaMessage("track_name", name="Song"), mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm)),
                        mido.MetaMessage("time_signature", numerator=4, denominator=4)])
    if markers:
        c += [mido.MetaMessage("marker", text="Intro", time=0), mido.MetaMessage("marker", text="Тема", time=16 * T)]
    mf.tracks.append(c)
    mf.tracks += [track(names[0], lead, cc=[(0, 1, 20), (8, 1, 90)], ch=2), track(names[1], bass), track(names[2], PADS), *extra]
    mf.save(path)
    return str(path)


def notes(s, name, **kw):
    return [(n["pitch"], n["start"], n["duration"]) for n in s.midi_read_track(name, **kw)["notes"]]


# ---------------------------------------------------------------- opening
def test_open_midi_gives_a_workable_project(svc, tmp_path):
    r = svc.cubase_open_project(song(tmp_path / "Song.mid"))
    p = svc.project
    assert [(t.name, t.role) for t in p.tracks] == [("Мелодия", "lead"), ("Bass", "bass"), ("Pad", "pad")]
    assert [(b.name, b.start, b.end) for b in p.blocks] == [("Intro", 0, 16), ("Тема", 16, 32)]
    assert p.tempo_map.points[0].bpm == pytest.approx(80, abs=.01) and notes(svc, "Мелодия") == LEAD
    assert p.tracks[0].midi_channel == 2 and all(c.locked and c.source == "imported" for t in p.tracks for c in t.clips)
    assert r["scales"][0]["confidence"] > 0 and p.harmony[0].symbol == "Dm"
    assert svc.project_load(p.id)["title"] == "Song"  # stored like any other project


def test_sections_can_be_given(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "a.mid", markers=False), sections=[{"name": "A", "bar": 1, "bars": 2}, {"name": "B", "bars": 6}])
    assert [(b.name, b.start, b.end) for b in svc.project.blocks] == [("A", 0, 8), ("B", 8, 32)]
    svc.cubase_open_project(song(tmp_path / "b.mid", markers=False))
    assert [(b.name, b.start, b.end) for b in svc.project.blocks] == [("Song", 0, 32)]


def test_cyrillic_names_in_the_windows_code_page(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "w.mid", charset="cp1251"))
    assert svc.project.tracks[0].name == "Мелодия" and svc.project.blocks[1].name == "Тема"


def test_single_track_file_is_split_by_channels(svc, tmp_path):
    mf = mido.MidiFile(type=0, ticks_per_beat=T)
    a, b = track("All", LEAD, ch=0), track("All", BASS, ch=9)
    mf.tracks.append(mido.merge_tracks([a, b]))
    mf.save(tmp_path / "zero.mid")
    svc.cubase_open_project(str(tmp_path / "zero.mid"))
    assert [(t.name, t.role) for t in svc.project.tracks] == [("All ch 1", "other"), ("All ch 10", "rhythm")]


def test_cpr_is_refused_with_instructions(svc, tmp_path):
    (tmp_path / "x.cpr").write_bytes(b"RIFF")
    with pytest.raises(ValueError, match="Export > MIDI File"):
        svc.cubase_open_project(str(tmp_path / "x.cpr"))


DAW = """<?xml version="1.0" encoding="UTF-8"?>
<Project version="1.0"><Application name="Cubase" version="16"/>
<Transport><Tempo value="90" unit="bpm" id="t0"/><TimeSignature numerator="4" denominator="4" id="t1"/></Transport>
<Structure>
 <Track contentType="tracks" id="f" name="Folder">
  <Track contentType="notes" id="a" name="Lead" color="#aabbccff"><Channel role="regular" id="ca"><Devices>
    <Vst3Plugin deviceID="ABC" deviceName="Falcon" deviceRole="instrument" deviceVendor="UVI" id="d1"/></Devices>
    <Mute value="false" id="m1"/><Pan value="0.75" min="0" max="1" unit="normalized" id="p1"/><Volume value="0.5" min="0" max="2" unit="linear" id="v1"/></Channel></Track></Track>
 <Track contentType="audio" id="g" name="Guitar"><Channel role="regular" id="cg"/></Track>
 <Track contentType="audio notes" id="m" name="Master"><Channel role="master" id="cm"/></Track>
</Structure>
<Arrangement id="ar"><Lanes timeUnit="beats" id="l0">
 <Lanes track="a" id="l1"><Clips id="c0">
  <Clip time="4" duration="8" contentTimeUnit="beats" playStart="0" loopStart="0" loopEnd="4" name="Loop"><Lanes id="l2">
     <Notes id="n0"><Note time="0" duration="1" channel="0" key="60" vel="0.787402"/><Note time="3" duration="2" channel="0" key="64" vel="1"/></Notes>
     <Points unit="normalized" id="pp"><Target expression="channelController" channel="0" controller="1"/><RealPoint time="1" value="0.5"/></Points></Lanes></Clip>
  <Clip time="16" duration="4" playStart="2" name="Shifted"><Notes id="n1"><Note time="0" duration="1" channel="0" key="50"/><Note time="2" duration="1" channel="0" key="55"/></Notes></Clip>
  <Clip time="20" duration="4" enable="false"><Notes id="n2"><Note time="0" duration="1" channel="0" key="1"/></Notes></Clip>
  <Clip time="24" duration="3" contentTimeUnit="seconds"><Notes id="n3"><Note time="1" duration="1" channel="0" key="70"/></Notes></Clip>
 </Clips></Lanes>
 <Lanes track="g" id="l3"><Clips id="c1"><Clip time="0" duration="4"><Audio channels="2" sampleRate="48000" duration="4"><File path="a.wav"/></Audio></Clip></Clips></Lanes>
</Lanes><Markers id="mk"><Marker time="0" name="Intro"/><Marker time="16" name="Theme"/></Markers></Arrangement></Project>"""


def test_dawproject_loops_offsets_units_and_mixer(svc, tmp_path):
    with zipfile.ZipFile(tmp_path / "s.dawproject", "w") as z:
        z.writestr("project.xml", DAW)
    r = svc.cubase_open_project(str(tmp_path / "s.dawproject"))
    t = svc.project.tracks[0]
    assert notes(svc, "Lead") == [(60, 4, 1), (64, 7, 1), (60, 8, 1), (64, 11, 1), (55, 16, 1), (70, 25.5, 1.5)]
    assert [(c.start + x.time, x.value) for c in t.clips for x in c.cc] == [(5, 64), (9, 64)]
    assert (t.color, t.volume_db, t.pan, t.instrument.name) == ("#AABBCC", -6.02, .5, "Falcon")
    assert [b.name for b in svc.project.blocks] == ["Intro", "Theme"]
    assert any("Guitar" in x for x in r["not_imported"]) and any("muted" in x for x in r["not_imported"])


def test_own_dawproject_reads_back(svc, tmp_path):
    from nocturne.export import dawproject
    svc.composition_generate(title="Dp", style="dungeon_synth", bars=8, seed=2)
    want = {t.name: sum(len(c.notes) for c in t.clips) for t in svc.project.tracks if any(c.notes for c in t.clips)}
    dawproject.write(svc.project, tmp_path / "own.dawproject")
    svc.cubase_open_project(str(tmp_path / "own.dawproject"))
    assert {t.name: sum(len(c.notes) for c in t.clips) for t in svc.project.tracks} == want


# ---------------------------------------------------------------- editing
def test_write_replaces_only_the_range_and_keeps_controllers(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    r = svc.midi_write_track("Мелодия", [{"pitch": 86, "start": 0, "duration": 4}], block="Тема", relative=True)
    assert (r["removed"], r["written"]) == (4, 1) and Path(r["backup"]).exists()
    assert notes(svc, "Мелодия") == LEAD[:6] + [(86, 16, 4)]
    assert len(svc.project.tracks[0].clips[0].cc) == 2


def test_write_checks_range_and_track(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    with pytest.raises(ValueError, match="outside"):
        svc.midi_write_track("Bass", [{"pitch": 40, "start": 0, "duration": 1}], block="Тема")
    with pytest.raises(KeyError, match="create"):
        svc.midi_write_track("Nope", [])
    assert notes(svc, "Bass") == BASS


def test_generators_do_not_overwrite_imported_parts(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    chords = [h.symbol for h in svc.project.harmony]
    r = svc.composition_develop_block("Тема", seed=5)
    assert "nothing was changed" in r["note"] and notes(svc, "Мелодия") == LEAD and [h.symbol for h in svc.project.harmony] == chords


# ---------------------------------------------------------------- the way back
def edit(s):
    s.midi_write_track("Bass", [{"pitch": 41, "start": 8, "duration": 8, "velocity": 90}], start=8, end=16)
    s.midi_write_track("Choir", [{"pitch": 65, "start": 16, "duration": 8, "velocity": 90}], create=True, role="choir")


def test_only_changes_are_exported_and_nothing_else_is_touched(svc, tmp_path):
    src = Path(song(tmp_path / "s.mid"))
    before = src.read_bytes()
    svc.cubase_open_project(str(src))
    with pytest.raises(ValueError, match="nothing to export"):
        svc.cubase_export_changes()
    edit(svc)
    r = svc.cubase_export_changes()
    d = read_smf(r["midi"])
    assert [t["name"] for t in d["tracks"][1:]] == ["Bass (Nocturne 1)", "Choir (Nocturne 1)"] and r["level"] == "EXPORT_VERIFIED"
    assert not d["tempo"] and not d["time_signatures"] and not d["markers"]  # the open Cubase project keeps its own
    assert [(n["pitch"], n["start"]) for n in d["tracks"][1]["notes"]] == [(38, 0), (36, 4), (41, 8), (34, 16), (38, 24)]
    assert r["changed"][0]["bars"] == [[3, 3]] and r["unchanged"] == ["Мелодия", "Pad"]
    steps = Path(r["steps"]).read_text(encoding="utf-8")
    assert "Bass (Nocturne 1)" in steps and "Save New Version" in steps
    assert json.loads((Path(r["root"]) / "Changes.json").read_text(encoding="utf-8"))["revision"] == 1
    assert src.read_bytes() == before
    r2 = svc.cubase_export_changes(["Choir"])
    assert r2["root"] != r["root"] and [x["name_in_cubase"] for x in r2["new"]] == ["Choir (Nocturne 2)"]


def test_channels_of_the_original_are_kept(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    svc.midi_write_track("Мелодия", [{"pitch": 80, "start": 0, "duration": 1}], start=0, end=2)
    d = read_smf(svc.cubase_export_changes()["midi"])["tracks"][1]
    assert {n["channel"] for n in d["notes"]} == {2} == {c["channel"] for c in d["cc"]}


def test_part_with_several_channels_keeps_them(svc, tmp_path):
    both = track("Keys", [(60, 0, 1)], ch=0)
    both = mido.merge_tracks([both, track("Keys", [(64, 1, 1)], ch=4)])
    svc.cubase_open_project(song(tmp_path / "s.mid", extra=[both]))
    svc.midi_write_track("Keys", [{"pitch": 67, "start": 4, "duration": 1, "channel": 4}], start=4, end=8)
    d = read_smf(svc.cubase_export_changes()["midi"])["tracks"][1]
    assert [(n["pitch"], n["channel"]) for n in d["notes"]] == [(60, 0), (64, 4), (67, 4)]


def test_cutting_at_parts_is_not_a_change(svc, tmp_path):
    """The Cubase rules cut held notes at the sections; the music is the same."""
    from nocturne.compose import cubase_rules
    svc.cubase_open_project(song(tmp_path / "s.mid", lead=[(74, 14, 6)]))
    cubase_rules.apply_all(svc.project)
    assert len(notes(svc, "Мелодия")) == 2
    ch = svc.cubase_list_changes()
    assert not ch["changed"] and not ch["new"]


def test_revert(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    svc.midi_write_track("Bass", [])
    svc.cubase_revert_track("Bass")
    assert notes(svc, "Bass") == BASS and not svc.cubase_list_changes()["changed"]


# ---------------------------------------------------------------- the next round
def test_edits_from_cubase_are_merged(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    edit(svc)
    svc.cubase_export_changes()
    lead2 = LEAD[:-1] + [(76, 24, 6)]
    # in Cubase: melody edited, both old and new bass still there, a new track recorded, tempo raised
    again = song(tmp_path / "s2.mid", lead=lead2, bpm=84, extra=[
        track("Bass (Nocturne 1)", [(38, 0, 4), (36, 4, 4), (41, 8, 8), (34, 16, 8), (38, 24, 8)]), track("Choir (Nocturne 1)", [(65, 16, 8)]), track("Solo", [(90, 0, 1)])])
    r = svc.cubase_update_project(again)
    assert r["updated_from_cubase"] == [{"track": "Мелодия", "bars": [[7, 7]]}] and r["new_from_cubase"] == ["Solo"]
    assert not r["conflicts"] and r["older_revisions_ignored"] == ["Bass"] and r["tempo"] == "taken from Cubase"
    assert notes(svc, "Мелодия") == lead2 and len([t for t in svc.project.tracks if t.name == "Bass"]) == 1
    ch = svc.cubase_list_changes()
    assert not ch["changed"] and not ch["new"] and not ch["tempo_changed"]
    svc.midi_write_track("Bass", [{"pitch": 30, "start": 0, "duration": 1}])
    assert svc.cubase_export_changes()["changed"][0]["name_in_cubase"] == "Bass (Nocturne 2)"


def test_conflict_is_reported_until_decided(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    svc.midi_write_track("Bass", [{"pitch": 41, "start": 0, "duration": 4}], start=0, end=4)
    mine = notes(svc, "Bass")
    theirs = BASS[:-1] + [(45, 24, 8)]
    f = song(tmp_path / "s2.mid", bass=theirs)
    for _ in range(2):
        r = svc.cubase_update_project(f)
        assert [c["track"] for c in r["conflicts"]] == ["Bass"] and notes(svc, "Bass") == mine
    assert svc.cubase_update_project(f, on_conflict="cubase")["updated_from_cubase"][0]["track"] == "Bass"
    assert notes(svc, "Bass") == theirs and Path(r["backup"]).exists()


def test_nocturne_change_survives_an_unchanged_cubase_track(svc, tmp_path):
    f = song(tmp_path / "s.mid")
    svc.cubase_open_project(f)
    svc.midi_write_track("Bass", [{"pitch": 41, "start": 0, "duration": 4}])
    r = svc.cubase_update_project(f)
    assert r["kept_nocturne_changes"] == ["Bass"] and notes(svc, "Bass") == [(41, 0, 4)]
    assert svc.cubase_list_changes()["changed"][0]["track"] == "Bass"


def test_track_missing_from_the_file_is_reported_not_deleted_or_new(svc, tmp_path):
    svc.cubase_open_project(song(tmp_path / "s.mid"))
    mf = mido.MidiFile(tmp_path / "s.mid")
    del mf.tracks[2]  # absent from the export, e.g. muted
    mf.save(tmp_path / "s2.mid")
    r = svc.cubase_update_project(str(tmp_path / "s2.mid"))
    assert r["missing_in_cubase"] == ["Bass"] and notes(svc, "Bass") == BASS and not svc.cubase_list_changes()["new"]


def test_project_that_started_in_nocturne(svc, tmp_path):
    """Composed in Nocturne, exported, one track edited in Cubase: only that track comes back."""
    from nocturne.compose import cubase_rules
    from nocturne.midi.smf import export_project
    svc.composition_generate(title="Own", style="dungeon_synth", root="D", mode="dorian", bars=16, seed=4)
    out = svc.project.model_copy(deep=True)
    cubase_rules.apply_all(out)
    lead = next(t for t in out.tracks if t.role == "lead")
    n = lead.clips[0].notes[0]
    n.pitch += 1
    export_project(out, tmp_path / "back.mid")
    r = svc.cubase_update_project(str(tmp_path / "back.mid"))
    assert [x["track"] for x in r["updated_from_cubase"]] == [lead.name] and not r["conflicts"] and not r["new_from_cubase"]
    assert not r["missing_in_cubase"] and "tempo" not in r
    ch = svc.cubase_list_changes()
    assert not ch["changed"] and not ch["new"]


def test_operations_are_direct_tools():
    for n in ("cubase_open_project", "cubase_update_project", "cubase_export_changes", "midi_read_track", "midi_write_track"):
        assert getattr(NocturneServiceExt, n)._nocturne_op.high_level
