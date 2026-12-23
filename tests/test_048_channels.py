"""0.4.8 audit: melodic tracks leave RMIM on MIDI channel 1 (Falcon / Omnisphere listen there), drums keep theirs."""
import pytest

from rmim.ir.model import AftertouchEv, CCEv, Clip, CompositionBlock, NoteEv, PitchBendEv, PluginRef, ProgramEv, Project, Track
from rmim.reaper.sync import build_push_args

FALCON = "VST3i: Falcon (UVI)"


def project(role="lead", ch=4, midi_channel=0):
    return Project(title="Ch", tracks=[Track(name="X", role=role, midi_channel=midi_channel, clips=[Clip(
        length=16, notes=[NoteEv(pitch=60, start=0, duration=1, channel=ch)], cc=[CCEv(time=0, controller=1, value=5, channel=ch)],
        pitch_bend=[PitchBendEv(time=0, value=5, channel=ch)], programs=[ProgramEv(time=0, program=3, channel=ch)],
        aftertouch=[AftertouchEv(time=0, value=3, channel=ch)])])], blocks=[CompositionBlock(name="A", end=16)])


def pushed(p, **kw):
    c = build_push_args(p, **kw)["tracks"][0]["clips"][0]
    return {c["notes"][0][4], c["cc"][0][3], c["pb"][0][2], c["pc"][0][2], c["at"][0][3]}


def test_melodic_track_goes_to_channel_1():
    assert pushed(project()) == {0}


def test_explicit_track_channel_is_respected():
    assert pushed(project(midi_channel=2)) == {2}  # e.g. part 3 of a multitimbral Omnisphere


def test_drum_track_keeps_its_channel():
    assert pushed(project("rhythm", 9, 9)) == {9}


@pytest.mark.parametrize("name", [FALCON, "VST3i: Omnisphere (Spectrasonics)"])
def test_drum_role_on_channel_1_instrument(name):
    assert pushed(project("rhythm", 9, 9), instruments={"rhythm": name}) == {0}
    p = project("rhythm", 9, 9)
    p.tracks[0].instrument = PluginRef(name=name)
    assert pushed(p) == {0}


def test_polymetric_layers_on_separate_tracks_are_audible():
    from rmim.compose.parts import polymetric_sequence
    from rmim.theory.core import Scale
    r = polymetric_sequence(Scale(2, "aeolian"), [{"steps": 5}, {"steps": 7}], bars=2)
    p = Project(title="Poly")
    for i in range(2):
        p.tracks.append(Track(name=f"L{i}", role="sequence", clips=[Clip(length=8, notes=[
            NoteEv(**{k: n[k] for k in ("pitch", "start", "duration", "velocity", "channel")}) for n in r["notes"] if n["channel"] == i])]))
    a = build_push_args(p)
    assert [len(t["clips"][0]["notes"]) > 0 for t in a["tracks"]] == [True, True]
    assert {n[4] for t in a["tracks"] for n in t["clips"][0]["notes"]} == {0}


def test_verification_uses_the_same_rule():
    from rmim.reaper.bridge import Bridge, FakeTransport
    from rmim.reaper.sync import push_project
    r = push_project(Bridge(FakeTransport(), timeout_s=3, lua_ops_path="x"), project())
    assert r["verification"]["level"] == "MIDI_VERIFIED"


def test_cubase_midi_and_dawproject_follow_the_rule(tmp_path):
    from rmim.export import dawproject
    from rmim.export.cubase import export
    from rmim.midi.smf import read_smf
    r = export(project(), tmp_path, "COMPOSITION_ONLY")
    assert r["verification"]["level"] == "EXPORT_VERIFIED"
    from pathlib import Path
    root = Path(r["root"])
    t = read_smf(root / "01_MIDI" / "Full_Project.mid")["tracks"][1]
    assert {x["channel"] for k in ("notes", "cc", "pitch_bend", "programs", "aftertouch") for x in t[k]} == {0}
    notes = dawproject.read_notes(next((root / "13_Cubase_Import").glob("*.dawproject")))
    assert {n["channel"] for v in notes.values() for n in v} == {0}
