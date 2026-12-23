"""RMIM configuration: workspace paths, allowed directories, bridge location. Local-only by default."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path


def _default_home() -> Path:
    env = os.environ.get("RMIM_HOME")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # installed layout: <root>/src/rmim/config.py  -> <root>
    for p in here.parents:
        if (p / "pyproject.toml").exists() and (p / "lua").exists():
            return p
    return Path.home() / "RMIM"


@dataclass
class Config:
    home: str = field(default_factory=lambda: str(_default_home()))
    reaper_daemon_root: str | None = None
    lua_ops_path: str | None = None
    workspace: str | None = None  # projects, memory db, renders, exports, backups
    allowed_dirs: list[str] = field(default_factory=list)
    library_roots: list[str] = field(default_factory=lambda: ["D:\\", "Z:\\"])
    http_enabled: bool = False
    http_host: str = "127.0.0.1"
    http_port: int = 8765
    bridge_timeout_s: float = 60.0
    render_sample_rate: int = 48000
    cubase_bridge_python: str | None = None  # Python with the neocp package; None = the MusicAI installation

    def __post_init__(self):
        h = Path(self.home)
        self.workspace = self.workspace or str(h / "workspace")
        self.lua_ops_path = self.lua_ops_path or str(h / "lua" / "rmim_ops.lua")
        if not self.reaper_daemon_root:
            from .reaper.bridge import default_daemon_root
            r = default_daemon_root()
            self.reaper_daemon_root = str(r) if r else None
        ws = Path(self.workspace)
        for d in ("projects", "renders", "exports", "backups", "logs", "references", "presets"):
            (ws / d).mkdir(parents=True, exist_ok=True)
        if not self.allowed_dirs:
            self.allowed_dirs = [str(ws)]

    @property
    def ws(self) -> Path:
        return Path(self.workspace)

    def check_path(self, p: str | Path, must_exist: bool = False, for_write: bool = False) -> Path:
        """File operations are restricted to allowed directories (+ reading of library roots)."""
        rp = Path(p).expanduser().resolve()
        roots = [Path(a).resolve() for a in self.allowed_dirs]
        if not for_write:
            roots += [Path(a) for a in self.library_roots if Path(a).exists()]
        if not any(rp.is_relative_to(r) for r in roots):
            raise PermissionError(f"path outside allowed directories: {rp} (allowed: {[str(r) for r in roots]})")
        if must_exist and not rp.exists():
            raise FileNotFoundError(str(rp))
        return rp

    @staticmethod
    def load(path: str | Path | None = None) -> "Config":
        path = Path(path or os.environ.get("RMIM_CONFIG", _default_home() / "config" / "rmim.json"))
        if path.exists():
            return Config(**json.loads(path.read_text(encoding="utf-8-sig")))
        return Config()

    def save(self, path: str | Path | None = None) -> Path:
        path = Path(path or Path(self.home) / "config" / "rmim.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")
        return path
