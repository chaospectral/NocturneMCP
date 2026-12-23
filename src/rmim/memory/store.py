"""Project Memory: persistent local SQLite store per RMIM workspace.

Stores the musical concept, style, scales, harmonic decisions (with reasons), motifs, section links, chosen
timbres and TimbreProfiles, arrangement/harmony/counterpoint variants (A/B/...), audio analyses, rejected
options, change history and Cubase export history. No secrets, tokens or licence keys are ever stored:
values are scanned and refused if they look like credentials.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

SECRET_PAT = re.compile(r"(api[_-]?key|token|secret|password|passwd|licen[cs]e[_-]?key|serial)\s*[:=]|sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}", re.I)

KINDS = ["palette", "production", "concept", "style", "scale", "harmony_decision", "motif", "section_link", "timbre_choice", "timbre_profile",
         "variant", "audio_analysis", "decision", "rejected", "change", "export", "note"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, title TEXT, created REAL, updated REAL, ir_json TEXT, reaper_path TEXT);
CREATE TABLE IF NOT EXISTS memory(id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, kind TEXT, key TEXT, value TEXT,
  reason TEXT, created REAL, superseded INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS mem_idx ON memory(project_id, kind, key);
CREATE TABLE IF NOT EXISTS variants(id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT, family TEXT, label TEXT, payload TEXT,
  created REAL, active INTEGER DEFAULT 0, original INTEGER DEFAULT 0);
"""


class ProjectMemory:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), check_same_thread=False)
        self.db.executescript(SCHEMA)

    # ---------------------------------------------------------------- projects
    def save_project(self, prj) -> None:
        now = time.time()
        self.db.execute("INSERT INTO projects(id,title,created,updated,ir_json,reaper_path) VALUES(?,?,?,?,?,?) "
                        "ON CONFLICT(id) DO UPDATE SET title=excluded.title, updated=excluded.updated, ir_json=excluded.ir_json, reaper_path=excluded.reaper_path",
                        (prj.id, prj.title, now, now, prj.to_json(), prj.reaper_project_path))
        self.db.commit()

    def load_project(self, key: str):
        from ..ir.model import Project
        row = self.db.execute("SELECT ir_json FROM projects WHERE id=? OR title=? ORDER BY updated DESC LIMIT 1", (key, key)).fetchone()
        return Project.from_json(row[0]) if row else None

    def list_projects(self) -> list[dict]:
        return [{"id": r[0], "title": r[1], "updated": r[2]} for r in
                self.db.execute("SELECT id,title,updated FROM projects ORDER BY updated DESC").fetchall()]

    # ---------------------------------------------------------------- facts
    def remember(self, project_id: str, kind: str, key: str, value: Any, reason: str = "", supersede: bool = True) -> int:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        blob = json.dumps(value, ensure_ascii=False, default=str)
        if SECRET_PAT.search(blob) or SECRET_PAT.search(reason or ""):
            raise ValueError("refused: value looks like a secret/credential; RMIM memory never stores secrets")
        if supersede:
            self.db.execute("UPDATE memory SET superseded=1 WHERE project_id=? AND kind=? AND key=? AND superseded=0", (project_id, kind, key))
        cur = self.db.execute("INSERT INTO memory(project_id,kind,key,value,reason,created) VALUES(?,?,?,?,?,?)",
                              (project_id, kind, key, blob, reason, time.time()))
        self.db.commit()
        return cur.lastrowid

    def recall(self, project_id: str, kind: str | None = None, key: str | None = None, include_history: bool = False) -> list[dict]:
        q = "SELECT kind,key,value,reason,created,superseded FROM memory WHERE project_id=?"
        args: list = [project_id]
        if kind:
            q += " AND kind=?"
            args.append(kind)
        if key:
            q += " AND key=?"
            args.append(key)
        if not include_history:
            q += " AND superseded=0"
        q += " ORDER BY created"
        return [{"kind": r[0], "key": r[1], "value": json.loads(r[2]), "reason": r[3], "at": r[4], "superseded": bool(r[5])}
                for r in self.db.execute(q, args).fetchall()]

    def context_summary(self, project_id: str) -> dict:
        """Everything a newly connected MCP client needs so the user never re-explains the concept."""
        facts = self.recall(project_id)
        by: dict[str, list] = {}
        for f in facts:
            by.setdefault(f["kind"], []).append({"key": f["key"], "value": f["value"], "reason": f["reason"]})
        variants = self.list_variants(project_id)
        return {"project_id": project_id, "facts": by, "variants": variants}

    # ---------------------------------------------------------------- variants (A/B, alternatives)
    def add_variant(self, project_id: str, family: str, label: str, payload: Any, original: bool = False, activate: bool = False) -> int:
        cur = self.db.execute("INSERT INTO variants(project_id,family,label,payload,created,active,original) VALUES(?,?,?,?,?,?,?)",
                              (project_id, family, label, json.dumps(payload, default=str), time.time(), 0, int(original)))
        vid = cur.lastrowid
        if activate:
            self.activate_variant(project_id, family, vid)
        self.db.commit()
        return vid

    def activate_variant(self, project_id: str, family: str, vid: int) -> None:
        self.db.execute("UPDATE variants SET active=0 WHERE project_id=? AND family=?", (project_id, family))
        self.db.execute("UPDATE variants SET active=1 WHERE id=?", (vid,))
        self.db.commit()

    def list_variants(self, project_id: str, family: str | None = None) -> list[dict]:
        q = "SELECT id,family,label,active,original,created FROM variants WHERE project_id=?"
        args: list = [project_id]
        if family:
            q += " AND family=?"
            args.append(family)
        return [{"id": r[0], "family": r[1], "label": r[2], "active": bool(r[3]), "original": bool(r[4]), "at": r[5]}
                for r in self.db.execute(q + " ORDER BY id", args).fetchall()]

    def get_variant(self, vid: int) -> Any:
        r = self.db.execute("SELECT payload FROM variants WHERE id=?", (vid,)).fetchone()
        return json.loads(r[0]) if r else None
