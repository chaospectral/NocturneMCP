"""0.4.8 audit: installer helpers, run for real in Windows PowerShell on temporary folders only."""
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PS = shutil.which("powershell")
pytestmark = pytest.mark.skipif(not PS or sys.platform != "win32", reason="Windows PowerShell only")


@pytest.fixture
def home(tmp_path):
    """A throw-away Nocturne root with the real scripts, so nothing in the user's installation is touched."""
    h = tmp_path / "Nocturne"
    shutil.copytree(ROOT / "scripts", h / "scripts")
    return h


def run(home, code, ok=True, env=None):
    r = subprocess.run([PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                        f". '{home / 'scripts' / '_common.ps1'}'; $Global:NOCTURNE_PY = '{sys.executable}'; {code}"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, env={**os.environ, **(env or {})})
    assert (r.returncode == 0) is ok, r.stdout + r.stderr
    return r.stdout


def text(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- config
def test_reinstall_keeps_user_settings(home):
    f = home / "config" / "nocturne.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"home": "old", "allowed_dirs": ["E:\\Моя музыка"], "http_port": 9000, "custom": 1}), encoding="utf-8")
    run(home, f"Merge-NocturneConfig '{f}' ([ordered]@{{ home='new'; allowed_dirs=@('C:\\d'); http_port=8765; http_host='h' }}) @('home')")
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d == {"home": "new", "allowed_dirs": ["E:\\Моя музыка"], "http_port": 9000, "custom": 1, "http_host": "h"}
    assert list(f.parent.glob("nocturne.json.bak-*"))


def test_new_config_keeps_single_item_lists(home):
    f = home / "config" / "nocturne.json"
    run(home, f"Merge-NocturneConfig '{f}' ([ordered]@{{ home='h'; allowed_dirs=@('C:\\d') }}) @('home')")
    assert json.loads(f.read_text(encoding="utf-8"))["allowed_dirs"] == ["C:\\d"]


ENTRY = "[ordered]@{ type='stdio'; command='py.exe'; args=@('-m','nocturne.gateway.server'); env=[ordered]@{ NOCTURNE_CONFIG='c' } }"


def test_vscode_registration_creates_and_merges(home, tmp_path):
    f = tmp_path / "User" / "mcp.json"
    f.parent.mkdir()
    run(home, f"Set-McpEntry '{f}' 'servers' ({ENTRY})")
    assert json.loads(f.read_text(encoding="utf-8")) == {"servers": {"nocturne": {
        "type": "stdio", "command": "py.exe", "args": ["-m", "nocturne.gateway.server"], "env": {"NOCTURNE_CONFIG": "c"}}}}
    deep = {"a": {"b": {"c": {"d": {"e": {"f": {"g": {"h": {"i": 1}}}}}}}}}
    f.write_text(json.dumps({"inputs": [{"id": "k"}], "servers": {"other": deep}}), encoding="utf-8")
    run(home, f"Set-McpEntry '{f}' 'servers' ({ENTRY})")
    d = json.loads(f.read_text(encoding="utf-8"))
    assert d["servers"]["other"] == deep and d["inputs"] == [{"id": "k"}] and "nocturne" in d["servers"]
    run(home, f"Remove-McpEntry '{f}' 'servers'")
    assert set(json.loads(f.read_text(encoding="utf-8"))["servers"]) == {"other"}


def test_vscode_file_with_comments_is_left_alone(home, tmp_path):
    f = tmp_path / "mcp.json"
    f.write_text('{\n // mine\n "servers": {}\n}', encoding="utf-8")
    run(home, f"Set-McpEntry '{f}' 'servers' ({ENTRY})", ok=False)
    assert "// mine" in f.read_text(encoding="utf-8")


def test_removing_from_config_without_servers_is_harmless(home, tmp_path):
    f = tmp_path / "c.json"
    f.write_text('{"theme":"dark"}', encoding="utf-8")
    run(home, f"Remove-McpEntry '{f}' 'mcpServers'")
    assert json.loads(f.read_text(encoding="utf-8")) == {"theme": "dark"}


def test_workspace_vscode_config_is_valid():
    s = json.loads(text(".vscode/mcp.json"))["servers"]["nocturne"]
    assert s["type"] == "stdio" and s["args"] == ["-m", "nocturne.gateway.server"]
    assert s["command"].startswith("${workspaceFolder}") and "D:" not in json.dumps(s)


# ---------------------------------------------------------------- backup / uninstall / update
def test_backup_is_a_consistent_database_copy(home, tmp_path):
    ws = home / "workspace"
    ws.mkdir()
    con = sqlite3.connect(ws / "memory.sqlite")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("CREATE TABLE t(x)")
    con.execute("INSERT INTO t VALUES (42)")
    con.commit()  # the row is only in the -wal file while the connection is open
    out = tmp_path / "elsewhere"
    code = (home / "scripts" / "backup.ps1")
    run(home, f"& '{code}' -Destination '{out}' -Python '{sys.executable}'")
    con.close()
    with zipfile.ZipFile(next(out.glob("*.zip"))) as z:
        (tmp_path / "copy.sqlite").write_bytes(z.read(next(n for n in z.namelist() if n.endswith("memory.sqlite"))))
    copy = sqlite3.connect(tmp_path / "copy.sqlite")
    assert copy.execute("SELECT x FROM t").fetchall() == [(42,)]
    copy.close()


def test_backup_works_while_the_server_writes_its_log(home, tmp_path):
    """Clients keep nocturne_server.log open: update.ps1 stopped here with a sharing violation."""
    logs = home / "workspace" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    with open(logs / "nocturne_server.log", "a", encoding="utf-8") as f:
        f.write("line")
        f.flush()
        run(home, f"& '{home / 'scripts' / 'backup.ps1'}' -Destination '{tmp_path / 'z'}' -Python '{sys.executable}'")
    with zipfile.ZipFile(next((tmp_path / "z").glob("*.zip"))) as z:
        name = next(n for n in z.namelist() if n.endswith("nocturne_server.log"))
        assert name.replace("\\", "/") == "logs/nocturne_server.log" and z.read(name) == b"line"


def test_uninstall_puts_the_backup_outside_the_folder_it_deletes(home, tmp_path):
    """Full run on a throw-away installation with its own APPDATA."""
    (home / "workspace" / "Song").mkdir(parents=True)
    (home / "workspace" / "Song" / "song.cpr").write_text("mine")
    (home / "workspace" / "projects").mkdir()
    (home / "workspace" / "projects" / "p.json").write_text("{}")
    app = tmp_path / "app"
    store = tmp_path / "local" / "Packages" / "Claude_x" / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json"
    code = app / "Code" / "User" / "mcp.json"
    for f, key in ((store, "mcpServers"), (code, "servers")):
        f.parent.mkdir(parents=True)
        f.write_text(json.dumps({key: {"nocturne": {"command": "x"}, "rmim": {"command": "y"}}}))
    keep = tmp_path / "keep"
    run(home, f"& '{home / 'scripts' / 'uninstall.ps1'}' -RemoveWorkspace -BackupTo '{keep}' -Python '{sys.executable}'",
        env={"APPDATA": str(app), "LOCALAPPDATA": str(tmp_path / "local")})
    assert not (home / "workspace").exists()
    assert next(keep.glob("workspace_*/Song/song.cpr")).read_text() == "mine" and list(keep.glob("*.zip"))
    assert set(json.loads(store.read_text())["mcpServers"]) == set(json.loads(code.read_text())["servers"]) == {"rmim"}  # the older project stays registered


def test_update_does_not_pull_without_a_remote_and_stops_on_errors():
    t = text("scripts/update.ps1")
    assert "git remote" in t and t.count("Assert-ExitCode") >= 2


def test_install_checks_every_pip_call():
    t = text("scripts/install.ps1")
    assert t.count("-m pip install") == len(re.findall(r"-m pip install[^\n]*\n\s*Assert-ExitCode", t))
    assert "RegisterVSCode" in t and "vscode_mcp.json" in t


def test_install_dry_run_changes_nothing(home, tmp_path):
    env = {"APPDATA": str(tmp_path / "app"), "LOCALAPPDATA": str(tmp_path / "local")}
    f = tmp_path / "app" / "Claude" / "claude_desktop_config.json"
    f.parent.mkdir(parents=True)
    f.write_text('{"mcpServers":{"rmim":{"command":"y"}}}', encoding="utf-8")
    before = {p for p in home.rglob("*") if "logs" not in p.parts and p.name != "workspace"}
    out = run(home, f"& '{home / 'scripts' / 'install.ps1'}' -DryRun -RegisterClaudeDesktop", env={**env, "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]})
    assert "nothing is installed" in out and "entry 'nocturne'" in out
    assert {p for p in home.rglob("*") if "logs" not in p.parts and p.name != "workspace"} == before and f.read_text(encoding="utf-8") == '{"mcpServers":{"rmim":{"command":"y"}}}'


def test_stop_checks_that_the_process_is_nocturne():
    assert "nocturne.gateway" in text("scripts/stop.ps1")


def test_setup_package_leaves_out_history_and_backups():
    t = text("setup/package/build_setup.ps1")
    assert "'.git'" in t and "backup_before_*" in t


@pytest.mark.parametrize("f", sorted(p.relative_to(ROOT).as_posix() for d in ("scripts", "setup") for p in (ROOT / d).rglob("*.ps1")))
def test_scripts_parse(f):
    code = f"$e=$null; [void][Management.Automation.Language.Parser]::ParseFile('{ROOT / f}',[ref]$null,[ref]$e); if($e){{$e|Out-String; exit 1}}"
    r = subprocess.run([PS, "-NoProfile", "-Command", code], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout
