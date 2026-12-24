"""0.4.8 audit: composition_develop_block keeps project harmony, scales and user clips consistent."""
from nocturne.config import Config
from nocturne.ir.model import Clip, NoteEv
from nocturne.service_ext import NocturneServiceExt


def cfg(tmp_path, **kw):
    return Config(home=str(tmp_path), workspace=str(tmp_path / "ws"), library_roots=[], **kw)


def make(tmp_path):
    s = NocturneServiceExt(cfg(tmp_path))
    s.composition_generate(title="Dev", style="dungeon_synth", bars=16, seed=1, sections=[
        {"name": "One", "function": "theme_a", "bars": 8}, {"name": "Two", "function": "theme_b", "bars": 8}])
    return s


def test_develop_block_accepts_zero_intensity(tmp_path):
    s = make(tmp_path)
    s.composition_develop_block("One", intensity=0.0)
    assert s.project.block("One").intensity == 0.0


def test_develop_block_updates_project_harmony(tmp_path):
    s = make(tmp_path)
    s.composition_develop_block("Two", seed=9, root="G", mode="dorian")
    b = s.project.block("Two")
    assert b.tonal_center == 7
    inside = [h for h in s.project.harmony if b.start <= h.start < b.end]
    assert [(h.start, h.symbol) for h in inside] == [(h.start, h.symbol) for h in b.harmony]
    assert [(x.root_pc, x.mode) for x in s.project.scales if x.start == b.start] == [(7, "dorian")]
    assert [h for h in s.project.harmony if h.start < b.start]


def test_develop_block_keeps_user_clip_and_does_not_stack(tmp_path):
    s = make(tmp_path)
    b = s.project.block("One")
    lead = next(t for t in s.project.tracks if t.role == "lead")
    lead.clips = [c for c in lead.clips if c.block_id != b.id] + [
        Clip(start=b.start, length=4, block_id=b.id, locked=True, source="user", notes=[NoteEv(pitch=60, start=0, duration=1)])]
    s.composition_develop_block("One", seed=3)
    assert len([c for c in lead.clips if c.block_id == b.id]) == 1
