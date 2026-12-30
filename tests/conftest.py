import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

import pytest


@pytest.fixture(autouse=True)
def _known_dice(request, monkeypatch):
    """Without a seed the generators throw dice. Tests get known ones, so that a failure can be repeated; test_170 asks for real ones."""
    if "real_dice" not in request.keywords:
        from nocturne.compose import variety
        n = iter(range(1, 1_000_000))
        monkeypatch.setattr(variety, "fresh_seed", lambda: next(n))
