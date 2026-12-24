"""0.4.8 audit: a folder whose name merely starts like an allowed one is not allowed."""
import pytest

from nocturne.config import Config


def cfg(tmp_path, **kw):
    return Config(home=str(tmp_path), workspace=str(tmp_path / "ws"), library_roots=[], **kw)


def test_sibling_folder_with_same_prefix_is_outside(tmp_path):
    c = cfg(tmp_path)
    with pytest.raises(PermissionError):
        c.check_path(tmp_path / "ws_other" / "x", for_write=True)
    assert c.check_path(tmp_path / "ws" / "a" / "b.mid", for_write=True)
    assert c.check_path(tmp_path / "WS" / "b.mid", for_write=True)  # Windows paths ignore case
