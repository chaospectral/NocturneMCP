"""0.4.8 audit: the chords track: held chords, user clips, mute."""
import json
from pathlib import Path

from nocturne.compose import cubase_rules as R
from nocturne.export.cubase import export
from nocturne.ir.model import ChordEv, Clip, CompositionBlock, Marker, NoteEv, Project, Track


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


def test_chord_held_across_parts_sounds_in_both():
    p = project("AB")
    p.harmony = [ChordEv(start=0, duration=12, symbol="Dm", root_pc=2, quality="m"), ChordEv(start=12, duration=20, symbol="Gm", root_pc=7, quality="m")]
    c = R.ensure_chords_track(p).clips
    assert [x.name for x in c] == ["A A - Dm Gm", "B B - Gm"]
    assert {(n.start, n.duration) for n in c[1].notes} == {(0, 16)}


def test_user_clip_on_guide_track_is_kept():
    p = project("AB")
    mine = Clip(start=0, length=16, source="user", notes=[NoteEv(pitch=70, start=0, duration=4)])
    p.tracks.append(Track(name="Harmony", role="harmony_guide", clips=[mine]))
    c = R.ensure_chords_track(p).clips
    assert mine.id in [x.id for x in c] and [x.start for x in c] == [0, 16]


def test_mute_is_an_explicit_manual_step(tmp_path):
    r = export(project(), tmp_path, "COMPOSITION_ONLY")
    ts = json.loads((root(r) / "03_Arrangement/Track_Structure.json").read_text(encoding="utf-8"))["tracks"]
    assert {t["name"]: t["mute"] for t in ts} == {"Lead": False, R.CHORDS_TRACK_NAME: True}
    assert any("cannot store mute" in x for x in r["report"]["manual_restore_required"])
    assert "не хранит" in (root(r) / "13_Cubase_Import/Cubase_Steps.md").read_text(encoding="utf-8")
    assert "cannot store mute" in (root(r) / "README_CUBASE_IMPORT.md").read_text(encoding="utf-8")
