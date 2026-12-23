"""0.4.8 audit: palette_write is all or nothing."""
import pytest

pytest.importorskip("lupa")
from test_048_push import svc  # noqa: E402,F401


def prepare(s, tmp_path):
    b, p = s.bridge, s.project
    made = b.lua("create_tracks", tracks=[{"name": "L"}, {"name": "P"}])["created"]
    for role, t in zip(("lead", "pad"), made):
        s.memory.remember(p.id, "palette", role, {"track": t["guid"], "profile": {}})
    rpp = tmp_path / "palette.rpp"
    rpp.write_text("x")
    b.M.path = str(rpp)
    p.tempo_map.points[0].bpm = 120
    s.palette_status = lambda *a: {"PALETTE_READY": True}
    return str(rpp)


def test_palette_write(svc, tmp_path):
    rpp = prepare(svc, tmp_path)
    assert svc.palette_write(rpp)["midi"]["level"] == "MIDI_VERIFIED"
    assert len(svc.bridge.names()) == 3


def test_failure_in_the_middle_leaves_the_palette_empty(svc, tmp_path):
    rpp = prepare(svc, tmp_path)
    b = svc.bridge
    b.M.inserted, b.M.fail_insert_at = 0, 5  # 2 chord items, 2 lead items, then the pad fails
    with pytest.raises(RuntimeError, match="restored to empty"):
        svc.palette_write(rpp)
    assert b.names() == ["L", "P"] and b.notes(0) == b.notes(1) == []
    assert all(len(list(e.pts.values())) == 0 for t in b.tracks() for e in t.envs.values())
