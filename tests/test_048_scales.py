"""0.4.8 audit: real Cubase scale names or an explicit note."""
from pathlib import Path

import pytest

from nocturne.compose import cubase_rules as R
from nocturne.export.cubase import export
from nocturne.ir.model import ChordEv, Clip, CompositionBlock, Marker, NoteEv, Project, Track
from nocturne.theory.core import MODES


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


CUBASE_16_LABELS = {"Major", "Lydian", "Harmonic Minor", "Melodic Minor", "Pentatonic", "Whole Tone", "Dorian", "Phrygian", "Myxolydian",
                    "Aeolian (nat. minor)", "Locrian"}  # as stored in Cubase 16.exe


@pytest.mark.parametrize("mode", sorted(MODES))
def test_every_mode_gives_a_real_cubase_scale_or_says_so(mode):
    p = project("A", mode)
    p.harmony = [ChordEv(start=0, duration=16, symbol="D", root_pc=2, quality="", voicing=[50])]
    s = R.scale_plan(p)[0]
    assert s["cubase_scale"] in CUBASE_16_LABELS
    if not s["exact"]:
        assert s["note"] and s["scale_pcs"]


def test_chord_outside_every_mode_is_flagged():
    p = project("A")
    p.harmony = [ChordEv(start=0, duration=16, symbol="cluster", root_pc=2, quality="m", voicing=[60, 61, 62, 63, 64])]
    s = R.scale_plan(p)[0]
    assert s["exact"] is False and s["outside_pcs"]


def test_block_without_tonal_centre_does_not_break_push_or_export(tmp_path):
    p = project("AB")
    p.blocks[1].tonal_center = p.blocks[1].mode = None
    plan = R.scale_plan(p)
    assert plan[0]["cubase_root"] == "D" and plan[-1]["cubase_root"] is None and plan[-1]["note"]
    assert "вручную" in R.cubase_steps_md(p)
    assert export(p, tmp_path, "COMPOSITION_ONLY")["verification"]["level"] == "EXPORT_VERIFIED"
