"""0.4.8 audit: melodic tracks leave Nocturne on MIDI channel 1 (Falcon / Omnisphere listen there), drums keep theirs."""
import pytest

from nocturne.ir.model import AftertouchEv, CCEv, Clip, CompositionBlock, NoteEv, PitchBendEv, PluginRef, ProgramEv, Project, Track
from nocturne.midi.channels import out_channel, planned_notes

FALCON = "VST3i: Falcon (UVI)"


def project(role="lead", ch=4, midi_channel=0):
    return Project(title="Ch", tracks=[Track(name="X", role=role, midi_channel=midi_channel, clips=[Clip(
        length=16, notes=[NoteEv(pitch=60, start=0, duration=1, channel=ch)], cc=[CCEv(time=0, controller=1, value=5, channel=ch)],
        pitch_bend=[PitchBendEv(time=0, value=5, channel=ch)], programs=[ProgramEv(time=0, program=3, channel=ch)],
        aftertouch=[AftertouchEv(time=0, value=3, channel=ch)])])], blocks=[CompositionBlock(name="A", end=16)])


def pushed(p, instrument=None):
    t = p.tracks[0]
    ch = out_channel(t, instrument)
    return {n["channel"] for n in planned_notes(t, instrument)} | ({ch} if ch is not None else set())


def test_melodic_track_goes_to_channel_1():
    assert pushed(project()) == {0}


def test_explicit_track_channel_is_respected():
    assert pushed(project(midi_channel=2)) == {2}  # e.g. part 3 of a multitimbral Omnisphere


def test_drum_track_keeps_its_channel():
    assert pushed(project("rhythm", 9, 9)) == {9}


@pytest.mark.parametrize("name", [FALCON, "VST3i: Omnisphere (Spectrasonics)"])
def test_drum_role_on_channel_1_instrument(name):
    assert pushed(project("rhythm", 9, 9), name) == {0}
    p = project("rhythm", 9, 9)
    p.tracks[0].instrument = PluginRef(name=name)
    assert pushed(p) == {0}


def test_polymetric_layers_on_separate_tracks_are_audible():
    from nocturne.compose.parts import polymetric_sequence
    from nocturne.theory.core import Scale
    r = polymetric_sequence(Scale(2, "aeolian"), [{"steps": 5}, {"steps": 7}], bars=2)
    p = Project(title="Poly")
    for i in range(2):
        p.tracks.append(Track(name=f"L{i}", role="sequence", clips=[Clip(length=8, notes=[
            NoteEv(**{k: n[k] for k in ("pitch", "start", "duration", "velocity", "channel")}) for n in r["layers"][i]])]))
    a = [planned_notes(t) for t in p.tracks]
    assert all(a) and {n["channel"] for ns in a for n in ns} == {0}


def test_cubase_midi_and_dawproject_follow_the_rule(tmp_path):
    from nocturne.export import dawproject
    from nocturne.export.cubase import export
    from nocturne.midi.smf import read_smf
    r = export(project(), tmp_path, "COMPOSITION_ONLY")
    assert r["verification"]["level"] == "EXPORT_VERIFIED"
    from pathlib import Path
    root = Path(r["root"])
    t = read_smf(root / "01_MIDI" / "Full_Project.mid")["tracks"][1]
    assert {x["channel"] for k in ("notes", "cc", "pitch_bend", "programs", "aftertouch") for x in t[k]} == {0}
    notes = dawproject.read_notes(next((root / "13_Cubase_Import").glob("*.dawproject")))
    assert {n["channel"] for v in notes.values() for n in v} == {0}
