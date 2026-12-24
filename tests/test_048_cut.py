"""0.4.8 audit: MIDI is cut at the parts so that each part works on its own."""
from pathlib import Path

from nocturne.compose import cubase_rules as R
from nocturne.ir.model import AftertouchEv, CCEv, ChordEv, Clip, CompositionBlock, Marker, NoteEv, PitchBendEv, ProgramEv, Project, Track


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


def test_events_are_cut_at_part_boundaries():
    p = project()
    p.tracks[0].clips = [Clip(start=0, length=48, notes=[NoteEv(pitch=38, start=2, duration=40)],
                              cc=[CCEv(time=1, controller=64, value=127), CCEv(time=33, controller=64, value=0)],
                              pitch_bend=[PitchBendEv(time=3, value=500)], programs=[ProgramEv(time=1, program=5)],
                              aftertouch=[AftertouchEv(time=20, value=9)])]
    assert R.split_clips_at_blocks(p) == 2
    c = p.tracks[0].clips
    assert [[(n.start, n.duration) for n in x.notes] for x in c] == [[(2, 14)], [(0, 16)], [(0, 10)]]
    assert [[(e.time, e.value) for e in x.cc] for x in c] == [[(1, 127)], [(0, 127)], [(0, 127), (1, 0)]]
    assert [[(e.time, e.program) for e in x.programs] for x in c] == [[(1, 5)], [(0, 5)], [(0, 5)]]
    assert [[(e.time, e.value) for e in x.pitch_bend] for x in c] == [[(3, 500)], [(0, 500)], [(0, 500)]]
    assert [[(e.time, e.value) for e in x.aftertouch] for x in c] == [[], [(4, 9)], [(0, 9)]]
    assert R.split_clips_at_blocks(p) == 0


def test_tiny_tail_does_not_become_a_new_note():
    p = project("AB")
    p.tracks[0].clips = [Clip(start=0, length=32, notes=[NoteEv(pitch=60, start=12, duration=4.01)])]
    R.split_clips_at_blocks(p)
    assert [len(c.notes) for c in p.tracks[0].clips] == [1, 0] and p.tracks[0].clips[0].notes[0].duration == 4
