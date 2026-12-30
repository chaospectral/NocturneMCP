"""Preset catalogue: one list of sounds for all projects, in the memory database of the workspace.

A row is a .vstpreset file on disk, or a sound that the user named (factory content that lives in the browser of a plug-in).
Measurements, ratings and use in projects hang on the row and survive a new scan, a moved file and a missing drive.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from pathlib import Path

from .intelligence import read_vstpreset

SCHEMA = """
CREATE TABLE IF NOT EXISTS presets(id INTEGER PRIMARY KEY AUTOINCREMENT, plugin TEXT NOT NULL, plugin_key TEXT NOT NULL, name TEXT NOT NULL,
  name_key TEXT NOT NULL, bank TEXT DEFAULT '', path TEXT, path_key TEXT UNIQUE, class_id TEXT, tags TEXT DEFAULT '[]', user_tags TEXT DEFAULT '[]',
  stamp TEXT, content_read INTEGER DEFAULT 0, missing INTEGER DEFAULT 0, rating INTEGER, avoid INTEGER DEFAULT 0, note TEXT DEFAULT '', added REAL, updated REAL);
CREATE INDEX IF NOT EXISTS presets_name ON presets(plugin_key, name_key);
CREATE TABLE IF NOT EXISTS preset_measurements(preset_id INTEGER NOT NULL, result TEXT NOT NULL, profile TEXT NOT NULL, stamp TEXT, created REAL,
  PRIMARY KEY(preset_id, result));
CREATE TABLE IF NOT EXISTS preset_placements(id INTEGER PRIMARY KEY AUTOINCREMENT, preset_id INTEGER NOT NULL, project TEXT NOT NULL, project_key TEXT NOT NULL,
  track TEXT DEFAULT '', role TEXT DEFAULT '', slot INTEGER DEFAULT 0, note TEXT DEFAULT '', patch TEXT, since REAL, until REAL);
CREATE INDEX IF NOT EXISTS preset_placements_project ON preset_placements(project_key);
"""
COLS = ("id", "plugin", "plugin_key", "name", "bank", "path", "class_id", "tags", "user_tags", "stamp", "missing", "rating", "avoid", "note")
UNKNOWN = "unknown plug-in"
CLOUD_ONLY = 0x400000 | 0x1000  # FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS, FILE_ATTRIBUTE_OFFLINE: reading would download the file


def plugin_key(name: str) -> str:
    """'Padshop', 'padshop 2' and 'Padshop 2' are one plug-in; 'HALion' and 'HALion Sonic' are two."""
    name = re.sub(r"\s+v?\d+(\.\d+)*\s*$", "", name.strip(), flags=re.I)
    return re.sub(r"[\W_]", "", name.casefold())


def _path_key(p: str | Path) -> str:
    return os.path.normcase(os.path.abspath(p))


def _stamp(st: os.stat_result) -> str:
    return f"{st.st_size}:{st.st_mtime_ns}"


class PresetCatalogue:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self.db.executescript(SCHEMA)
        if self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='preset_uses'").fetchone():  # 1.5.0 knew only the project
            with self.db:
                self.db.execute("INSERT INTO preset_placements(preset_id,project,project_key,since) SELECT preset_id,project,project_key,created FROM preset_uses")
                self.db.execute("DROP TABLE preset_uses")

    # ---------------------------------------------------------------- reading
    def _rows(self, where: str = "", args: tuple = ()) -> list[dict]:
        out = []
        for r in self.db.execute(f"SELECT {','.join(COLS)} FROM presets {where}", args):
            d = dict(zip(COLS, r))
            d["tags"], d["user_tags"] = json.loads(d["tags"]), json.loads(d["user_tags"])
            d["missing"], d["avoid"] = bool(d["missing"]), bool(d["avoid"])
            out.append(d)
        return out

    def get(self, preset_id: int) -> dict:
        rows = self._rows("WHERE id=?", (preset_id,))
        if not rows:
            raise KeyError(f"no preset with id {preset_id} in the catalogue")
        return rows[0]

    def all(self, plugin: str | None = None) -> list[dict]:
        rows = self._rows("ORDER BY plugin, name")
        if plugin:
            k = plugin_key(plugin)
            if not k:
                raise ValueError("give the name of the plug-in")
            rows = [r for r in rows if r["plugin_key"] == k] or [r for r in rows if k in r["plugin_key"] or r["plugin_key"] in k]
        return rows

    def find(self, plugin: str, name: str) -> list[dict]:
        return self._rows("WHERE plugin_key=? AND name_key=?", (plugin_key(plugin), name.strip().casefold()))

    def profiles(self) -> dict[int, dict]:
        """Newest measurement per preset. stale: the file was saved again after it."""
        out = {}
        for pid, result, prof, stamp, now in self.db.execute(
                "SELECT m.preset_id, m.result, m.profile, m.stamp, p.stamp FROM preset_measurements m JOIN presets p ON p.id=m.preset_id ORDER BY m.created, m.rowid"):
            out[pid] = {"result": result, "profile": json.loads(prof), "stale": stamp is not None and stamp != now}
        return out

    def uses(self) -> dict[int, list[str]]:
        """Projects a preset sounds in now. One that was replaced there does not count."""
        out: dict[int, dict[str, str]] = {}
        for pid, key, project in self.db.execute("SELECT preset_id, project_key, project FROM preset_placements WHERE until IS NULL ORDER BY since, id"):
            out.setdefault(pid, {}).setdefault(key, project)
        return {k: list(v.values()) for k, v in out.items()}

    def placements(self, project: str | None = None, preset_id: int | None = None) -> list[dict]:
        cols = ("id", "preset_id", "plugin", "preset", "project", "track", "role", "slot", "note", "patch", "since", "until")
        q, args = "", []
        for col, v in (("project_key", project.strip().casefold() if project else None), ("preset_id", preset_id)):
            if v is not None:
                q += f" AND u.{col}=?"
                args.append(v)
        return [dict(zip(cols, r)) for r in self.db.execute("SELECT u.id,u.preset_id,p.plugin,p.name,u.project,u.track,u.role,u.slot,u.note,u.patch,u.since,u.until FROM preset_placements u "
                                                            f"JOIN presets p ON p.id=u.preset_id WHERE 1=1{q} ORDER BY u.since, u.id", args)]

    def counts(self) -> dict:
        one = lambda q: self.db.execute(q).fetchone()[0]  # noqa: E731
        return {"presets": one("SELECT COUNT(*) FROM presets WHERE missing=0"), "missing_files": one("SELECT COUNT(*) FROM presets WHERE missing=1"),
                "measured": one("SELECT COUNT(DISTINCT preset_id) FROM preset_measurements"), "rated": one("SELECT COUNT(*) FROM presets WHERE rating IS NOT NULL"),
                "by_plugin": dict(self.db.execute("SELECT MIN(plugin), COUNT(*) FROM presets WHERE missing=0 GROUP BY plugin_key ORDER BY 2 DESC").fetchall())}

    # ---------------------------------------------------------------- writing
    def add(self, plugin: str, name: str) -> dict:
        """A sound without a file, named by the user."""
        plugin, name = plugin.strip(), name.strip()
        if not plugin_key(plugin) or not name:
            raise ValueError("give plug-in and preset by name")
        now = time.time()
        with self.db:
            cur = self.db.execute("INSERT INTO presets(plugin,plugin_key,name,name_key,added,updated) VALUES(?,?,?,?,?,?)",
                                  (plugin, plugin_key(plugin), name, name.casefold(), now, now))
        return self.get(cur.lastrowid)

    def add_measurement(self, preset_id: int, result: str, profile: dict) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO preset_measurements(preset_id,result,profile,stamp,created) VALUES(?,?,?,?,?)",
                            (preset_id, result, json.dumps(profile, ensure_ascii=False, default=str), self.get(preset_id)["stamp"], time.time()))

    def place(self, preset_id: int, project: str, track: str = "", role: str = "", slot: int = 0, note: str | None = None, patch: str | None = None) -> dict:
        """This preset sounds in the project now, on this track (or, without a track, in this role). The one that was there before is closed, not deleted."""
        project, track, role = project.strip(), (track or "").strip(), (role or "").strip()
        if not project:
            raise ValueError("give the name of the project")
        self.get(preset_id)
        now = [p for p in self.placements(project) if p["until"] is None]
        same = lambda p: (p["track"].casefold(), p["slot"]) == (track.casefold(), slot) if track else not p["track"] and bool(role) and p["role"].casefold() == role.casefold()  # noqa: E731
        here = [p for p in now if same(p)]
        mine = [p for p in here if p["preset_id"] == preset_id]
        if not mine and not (track or role):  # nothing new is said about a use that is known
            mine = [p for p in now if p["preset_id"] == preset_id]
        if not mine:  # a use known without its track gets it now
            mine = [p for p in now if p["preset_id"] == preset_id and not p["track"] and (not p["role"] or (track and p["role"].casefold() == role.casefold()))][:1]
        t, replaced = time.time(), [p for p in here if p["preset_id"] != preset_id]
        with self.db:
            self.db.executemany("UPDATE preset_placements SET until=? WHERE id=?", [(t, p["id"]) for p in replaced])
            if mine:
                m = mine[0]
                self.db.execute("UPDATE preset_placements SET track=?, role=?, slot=?, note=?, patch=? WHERE id=?",
                                (track or m["track"], role or m["role"], slot if track else m["slot"], m["note"] if note is None else note, patch or m["patch"], m["id"]))
                pid = m["id"]
            else:
                pid = self.db.execute("INSERT INTO preset_placements(preset_id,project,project_key,track,role,slot,note,patch,since) VALUES(?,?,?,?,?,?,?,?,?)",
                                      (preset_id, project, project.casefold(), track, role, slot, note or "", patch, t)).lastrowid
        return {"placement": next(p for p in self.placements(project) if p["id"] == pid), "replaced": replaced, "known_before": bool(mine)}

    def release(self, placement_ids: list[int], mistake: bool = False) -> None:
        with self.db:
            if mistake:
                self.db.executemany("DELETE FROM preset_placements WHERE id=?", [(i,) for i in placement_ids])
            else:
                self.db.executemany("UPDATE preset_placements SET until=? WHERE id=? AND until IS NULL", [(time.time(), i) for i in placement_ids])

    def update(self, preset_id: int, **values) -> dict:
        if values:
            assert set(values) <= {"rating", "avoid", "note", "user_tags"}
            if "user_tags" in values:
                values["user_tags"] = json.dumps(values["user_tags"], ensure_ascii=False)
            with self.db:
                self.db.execute(f"UPDATE presets SET {','.join(k + '=?' for k in values)}, updated=? WHERE id=?", (*values.values(), time.time(), preset_id))
        return self.get(preset_id)

    # ---------------------------------------------------------------- scan
    def index(self, roots: list[tuple[Path, bool]]) -> dict:
        """Take in every .vstpreset below the roots. The flag tells whether a root has the VST3 layout <vendor>/<plug-in>/<banks...>.
        Files are only read. A file that is gone is marked, never deleted, and only if its folder could be read."""
        files, complete, unreadable, absent = {}, [], [], []
        for root, layout in roots:
            if not root.is_dir():
                absent.append(str(root))
                continue
            errors: list[str] = []
            for d, _, names in os.walk(root, onerror=lambda e: errors.append(str(e.filename))):
                for n in names:
                    if n.lower().endswith(".vstpreset"):
                        f = Path(d) / n
                        files.setdefault(_path_key(f), (f, f.relative_to(root).parts[:-1], layout))
            unreadable += errors
            if not errors:
                complete.append(_path_key(root))
        known = {k: (i, s, bool(r), bool(m)) for k, i, s, r, m in
                 self.db.execute("SELECT path_key,id,stamp,content_read,missing FROM presets WHERE path_key IS NOT NULL")}
        n = {"new": 0, "changed": 0, "unchanged": 0, "moved": 0, "gone": 0, "back": 0}
        names_only, broken, todo = 0, [], []
        for key, (f, parts, layout) in files.items():
            try:
                st = f.stat()
            except OSError:
                unreadable.append(str(f))
                continue
            stamp, cloud = _stamp(st), bool(getattr(st, "st_file_attributes", 0) & CLOUD_ONLY)
            old = known.get(key)
            names_only += cloud
            if old and old[1] == stamp and (old[2] or cloud):
                n["unchanged"] += 1
                if old[3]:
                    n["back"] += 1
                    self.db.execute("UPDATE presets SET missing=0 WHERE id=?", (old[0],))
                continue
            info: dict = {}
            if not cloud:
                try:
                    info = read_vstpreset(f)
                except OSError:
                    unreadable.append(str(f))
                    continue
                if not info["valid"]:
                    broken.append(str(f))
                    continue
            todo.append((key, f, parts, layout, stamp, info, old))
        # a class id names the plug-in of files that lie outside the standard layout
        by_class = dict(self.db.execute("SELECT class_id, plugin FROM presets WHERE class_id IS NOT NULL AND plugin<>?", (UNKNOWN,)).fetchall())
        named = []
        for t in todo:
            parts, layout, info = t[2], t[3], t[5]
            plug = info.get("plugin") or (parts[1] if layout and len(parts) > 1 else None)
            if plug and info.get("class_id"):
                by_class.setdefault(info["class_id"], plug)
            named.append(plug)
        now, unknown = time.time(), 0
        with self.db:
            for (key, f, parts, layout, stamp, info, old), plug in zip(todo, named):
                plug = plug or by_class.get(info.get("class_id")) or UNKNOWN
                unknown += plug == UNKNOWN
                row = {"plugin": plug, "plugin_key": plugin_key(plug), "name": f.stem, "name_key": f.stem.casefold(),
                       "bank": "/".join(parts[2:] if layout else parts), "path": str(f), "path_key": key, "class_id": info.get("class_id"),
                       "tags": json.dumps(info.get("tags", []), ensure_ascii=False), "stamp": stamp, "content_read": int(bool(info)), "missing": 0, "updated": now}
                pid = old[0] if old else self._moved(row, files, complete)
                if pid:
                    n["changed" if old else "moved"] += 1
                    if old and old[3]:
                        n["back"] += 1
                    if not old:  # the same sound at another place keeps its measurements
                        self.db.execute("UPDATE preset_measurements SET stamp=? WHERE preset_id=? AND stamp=(SELECT stamp FROM presets WHERE id=?)", (stamp, pid, pid))
                    self.db.execute(f"UPDATE presets SET {','.join(k + '=?' for k in row)} WHERE id=?", (*row.values(), pid))
                else:
                    n["new"] += 1
                    row["added"] = now
                    self.db.execute(f"INSERT INTO presets({','.join(row)}) VALUES({','.join('?' * len(row))})", tuple(row.values()))
            for key, (pid, _, _, missing) in known.items():
                if not missing and key not in files and any(key.startswith(r.rstrip(os.sep) + os.sep) for r in complete):
                    if self.db.execute("UPDATE presets SET missing=1 WHERE id=? AND path_key=?", (pid, key)).rowcount:
                        n["gone"] += 1
        return {**n, "names_only_in_the_cloud": names_only, "plugin_not_recognised": unknown, "damaged_files": broken[:20], "unreadable": unreadable[:20], "absent_folders": absent}

    def _moved(self, row: dict, files: dict, complete: list[str]) -> int | None:
        """The one row of the same name whose file is no longer there, or that never had a file."""
        def free(k, missing, size):
            if k is None:
                return True
            if k in files or size != row["stamp"].split(":")[0]:
                return False
            return bool(missing) or any(k.startswith(r.rstrip(os.sep) + os.sep) for r in complete)
        hits = [i for i, k, m, s in self.db.execute("SELECT id,path_key,missing,stamp FROM presets WHERE plugin_key=? AND name_key=?", (row["plugin_key"], row["name_key"]))
                if free(k, m, (s or "").split(":")[0])]
        return hits[0] if len(hits) == 1 else None
