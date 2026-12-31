"""Nocturne configuration: workspace paths, allowed directories, bridge location. Local-only by default."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def _default_home() -> Path:
    env = os.environ.get("NOCTURNE_HOME")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    # installed layout: <root>/src/nocturne/config.py  -> <root>
    for p in here.parents:
        if (p / "pyproject.toml").exists() and (p / "src" / "nocturne").exists():
            return p
    return Path.home() / "Nocturne"


@dataclass
class Config:
    home: str = field(default_factory=lambda: str(_default_home()))
    workspace: str | None = None  # projects, memory db, audio from Cubase, exports, backups
    allowed_dirs: list[str] = field(default_factory=list)
    library_roots: list[str] = field(default_factory=lambda: ["D:\\", "Z:\\"])
    preset_dirs: list[str] = field(default_factory=list)  # further folders with .vstpreset files
    preset_backup_dir: str | None = None  # second place for backups of the preset catalogue, best on another disk
    http_enabled: bool = False
    http_host: str = "127.0.0.1"
    http_port: int = 8765
    scaler_enabled: bool = False  # the scaler_* operations, the prompt /scaler and their part of the instructions
    cubase_bridge_python: str | None = None  # Python with the neocp package; None = the MusicAI installation

    def __post_init__(self):
        h = Path(self.home)
        self.workspace = self.workspace or str(h / "workspace")
        ws = Path(self.workspace)
        for d in ("projects", "audio", "exports", "backups", "logs", "references", "presets"):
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
        path = Path(path or os.environ.get("NOCTURNE_CONFIG", _default_home() / "config" / "nocturne.json"))
        if path.exists():
            d = json.loads(path.read_text(encoding="utf-8-sig"))
            return Config(**{f.name: d[f.name] for f in fields(Config) if f.name in d})  # keys of other versions are ignored
        return Config()

    def save(self, path: str | Path | None = None) -> Path:
        path = Path(path or Path(self.home) / "config" / "nocturne.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=1), encoding="utf-8")
        return path
