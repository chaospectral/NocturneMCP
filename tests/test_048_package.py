"""0.4.8 audit: nothing in the export package is lost, mixed up or overwritten."""
import json
from pathlib import Path

import pytest

from nocturne.export.cubase import export, verify_package
from nocturne.ir.model import AutoPoint, AutomationLane, ChordEv, Clip, CompositionBlock, Marker, NoteEv, ProgramEv, Project, Track
from nocturne.midi.smf import read_smf


def project(names="ABC", mode="aeolian"):
    p = Project(title="Exp")
    p.blocks = [CompositionBlock(name=n, start=16 * i, end=16 * (i + 1), tonal_center=2, mode=mode) for i, n in enumerate(names)]
    p.markers = [Marker(beat=b.start, end_beat=b.end, name=b.name) for b in p.blocks]
    p.harmony = [ChordEv(start=16 * i, duration=16, symbol="Dm", root_pc=2, quality="m") for i in range(len(names))]
    p.tracks = [Track(name="Lead", role="lead", clips=[Clip(start=0, length=16 * len(names), notes=[
        NoteEv(pitch=60 + i, start=4 * i, duration=2) for i in range(4 * len(names))])])]
    return p


def root(r):
    return Path(r["root"])


def test_section_files_hold_their_sections(tmp_path):
    r = root(export(project(), tmp_path, "COMPOSITION_ONLY"))
    for i, n in enumerate("ABC"):
        t = read_smf(r / f"01_MIDI/Composition_Blocks/{n}.mid")["tracks"]
        assert [x["pitch"] for x in t[1]["notes"]] == [60 + 4 * i + k for k in range(4)]
        assert read_smf(r / f"02_Harmony/Scaler_MIDI/{n}_chords.mid")["tracks"][1]["notes"]


def test_equal_names_do_not_overwrite_each_other(tmp_path):
    p = project("AAB")
    p.tracks.append(p.tracks[0].model_copy(deep=True, update={"id": "trk_2"}))
    p.tracks[1].clips[0].notes = [NoteEv(pitch=30, start=0, duration=1)]
    r = export(p, tmp_path, "COMPOSITION_ONLY")
    assert r["verification"]["level"] == "EXPORT_VERIFIED", [c for c in r["verification"]["checks"] if not c["passed"]]
    man = json.loads((root(r) / "project_manifest.json").read_text(encoding="utf-8"))
    paths = [f["path"] for f in man["files"]]
    assert len(paths) == len(set(paths))
    assert sum(f["kind"] == "smf_block" for f in man["files"]) == 3 and sum(f["kind"] == "smf_track" for f in man["files"]) == 3
    mapping = json.loads((root(r) / "13_Cubase_Import/Track_Mapping.json").read_text(encoding="utf-8"))["tracks"]
    assert len({m["midi_file"] for m in mapping}) == 3 and all((root(r) / m["midi_file"]).exists() for m in mapping)


def test_incremental_export_never_overwrites(tmp_path):
    p = project()
    a = root(export(p, tmp_path, "COMPOSITION_ONLY"))
    old = (a / "01_MIDI/Full_Project.mid").read_bytes()
    p.tracks[0].clips[0].notes[0].pitch = 30
    b = export(p, tmp_path, "INCREMENTAL_EXPORT", previous_manifest=a / "project_manifest.json")
    assert root(b) != a and (a / "01_MIDI/Full_Project.mid").read_bytes() == old
    assert json.loads((root(b) / "project_manifest.json").read_text(encoding="utf-8"))["incremental_diff"]["changed"]


def test_unknown_region_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="Nope"):
        export(project(), tmp_path, "SELECTED_REGIONS", regions=["Nope"])


def test_selected_region_is_really_checked(tmp_path):
    r = export(project(), tmp_path, "SELECTED_REGIONS", regions=["B"])
    assert any(c["check"].startswith("midi_roundtrip:Lead") for c in r["verification"]["checks"])
    full = root(r) / "01_MIDI/Full_Project.mid"
    assert [n["pitch"] for n in read_smf(full)["tracks"][1]["notes"]] == [64, 65, 66, 67]


def test_reverification_uses_the_project_as_the_user_has_it(tmp_path):
    p = project()
    p.tracks[0].clips[0].notes.append(NoteEv(pitch=20, start=0, duration=48))
    r = export(p, tmp_path, "COMPOSITION_ONLY")
    assert verify_package(root(r), p)["level"] == "EXPORT_VERIFIED"


def test_cc_automation_file_has_the_controllers(tmp_path):
    p = project()
    p.tracks[0].automation = [AutomationLane(target="plugin_param", midi_cc=74, points=[AutoPoint(beat=0, value=0), AutoPoint(beat=8, value=1)])]
    r = root(export(p, tmp_path, "EDITABLE_PRODUCTION"))
    assert [c["value"] for c in read_smf(r / "05_Automation/MIDI_CC.mid")["tracks"][1]["cc"]] == [0, 127]


def test_program_change_counts_as_a_clip_change():
    c = Clip(id="c", notes=[NoteEv(pitch=60, start=0, duration=1)])
    h = c.content_hash()
    assert h == "%s" % Clip(id="d", notes=c.notes).content_hash()
    c.programs = [ProgramEv(time=0, program=4)]
    assert c.content_hash() != h
