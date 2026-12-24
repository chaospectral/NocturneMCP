"""Install and rollback scripts of the Scaler engine: a dry run changes nothing, a rollback works on a copy."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows scripts")


def ps(script, *args):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "scripts" / script), *map(str, args)], capture_output=True, text=True, errors="replace", timeout=90)


def test_install_dry_run_changes_nothing(tmp_path):
    c = tmp_path / "nocturne.json"
    c.write_text('{"mine": 1}')
    b = ROOT / "workspace" / "backups"
    before = sorted(b.glob("*")) if b.exists() else []
    r = ps("install_scaler.ps1", "-DryRun", "-ConfigPath", c)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "nothing was changed" in r.stdout and c.read_text() == '{"mine": 1}' and (sorted(b.glob("*")) if b.exists() else []) == before


def test_broken_config_stops_before_any_change(tmp_path):
    c = tmp_path / "nocturne.json"
    c.write_text("{ not json")
    r = ps("install_scaler.ps1", "-ConfigPath", c, "-SkipTests")
    assert r.returncode != 0 and c.read_text() == "{ not json"


def test_rollback_on_a_copy(tmp_path):
    z = tmp_path / "code.zip"
    assert subprocess.run([sys.executable, str(ROOT / "scripts" / "code_archive.py"), str(z)], capture_output=True).returncode == 0
    pkg = tmp_path / "copy" / "src" / "nocturne"
    pkg.mkdir(parents=True)
    (pkg / "broken.py").write_text("x")
    assert ps("rollback_scaler.ps1", "-Archive", z, "-Root", tmp_path / "copy", "-DryRun").returncode == 0
    assert (pkg / "broken.py").exists()
    r = ps("rollback_scaler.ps1", "-Archive", z, "-Root", tmp_path / "copy")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (pkg / "scaler" / "ops.py").exists() and not (pkg / "broken.py").exists()
    kept = [p for p in (ROOT / "workspace" / "backups").glob("replaced_*") if (p / "nocturne" / "broken.py").exists()]
    assert kept, "the replaced program is kept"
    for p in kept:
        shutil.rmtree(p)
