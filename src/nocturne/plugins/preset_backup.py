"""Backups of the preset catalogue: a small SQLite file with the catalogue alone. The memory of the projects is never in it and never touched by a restore."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path

from .catalogue import SCHEMA

TABLES = ("presets", "preset_measurements", "preset_placements")
FORMAT = 1
KEEP_AUTO = 10
AUTO_EVERY_S = 20 * 3600


def _columns(db: sqlite3.Connection, table: str) -> list[str]:
    return [r[1] for r in db.execute(f"PRAGMA table_info({table})")]


def _rows(db: sqlite3.Connection, table: str) -> tuple[list[str], list[tuple]]:
    cols = _columns(db, table)
    return cols, db.execute(f"SELECT {','.join(cols)} FROM {table} ORDER BY {','.join(cols[:2])}").fetchall()


def fingerprint(db: sqlite3.Connection) -> str:
    h = hashlib.sha256()
    for t in TABLES:
        cols, rows = _rows(db, t)
        h.update(json.dumps([t, cols]).encode())
        for r in rows:
            h.update(json.dumps(r, ensure_ascii=False).encode())
    return h.hexdigest()


def counts(db: sqlite3.Connection) -> dict:
    one = lambda q: db.execute(q).fetchone()[0]  # noqa: E731
    return {"presets": one("SELECT COUNT(*) FROM presets"), "rated": one("SELECT COUNT(*) FROM presets WHERE rating IS NOT NULL OR avoid=1 OR note<>''"),
            "measurements": one("SELECT COUNT(*) FROM preset_measurements"), "uses_in_projects": one("SELECT COUNT(*) FROM preset_placements")}


def _open(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def write(db: sqlite3.Connection, folder: Path, label: str = "") -> Path:
    """Write, open again, compare, and only then give the file its name."""
    folder.mkdir(parents=True, exist_ok=True)
    label = re.sub(r"[^\w-]+", "_", label).strip("_")[:60]
    stem = f"presets_{time.strftime('%Y%m%d-%H%M%S')}" + (f"_{label}" if label else "")
    target, i = folder / f"{stem}.sqlite", 1
    while target.exists():
        i += 1
        target = folder / f"{stem}_{i}.sqlite"
    tmp = folder / f".{uuid.uuid4().hex}.tmp"
    try:
        with closing(sqlite3.connect(tmp)) as out:
            out.executescript(SCHEMA + "CREATE TABLE backup_info(key TEXT PRIMARY KEY, value TEXT);")
            for t in TABLES:
                cols, rows = _rows(db, t)
                out.executemany(f"INSERT INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", rows)
            out.executemany("INSERT INTO backup_info VALUES(?,?)", [("format", str(FORMAT)), ("created", str(time.time())), ("fingerprint", fingerprint(db)), ("label", label)])
            out.commit()
        if check(tmp)["fingerprint"] != fingerprint(db):
            raise OSError("the backup does not equal the catalogue")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def check(path: Path) -> dict:
    """What is in a backup. Raises ValueError if it is no backup or damaged."""
    try:
        with closing(_open(path)) as b:
            if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("damaged")
            info = dict(b.execute("SELECT key,value FROM backup_info").fetchall())
            if int(info["format"]) > FORMAT:
                raise ValueError("written by a newer Nocturne")
            if fingerprint(b) != info["fingerprint"]:
                raise ValueError("its content was changed or is damaged")
            return {"created": float(info["created"]), "label": info["label"], "fingerprint": info["fingerprint"], **counts(b)}
    except (sqlite3.Error, KeyError) as e:
        raise ValueError(f"{path.name} is no readable backup of the preset catalogue: {e}") from None
    except ValueError as e:
        raise ValueError(f"{path.name}: {e}") from None


def listing(folder: Path) -> list[dict]:
    out = []
    for f in sorted(folder.glob("presets_*.sqlite")) if folder.is_dir() else []:
        try:
            c = check(f)
            out.append({"file": f.name, "created": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(c["created"])), "at": c["created"], "label": c["label"], "ok": True, "fingerprint": c["fingerprint"],
                        **{k: c[k] for k in ("presets", "rated", "measurements", "uses_in_projects")}})
        except ValueError as e:
            out.append({"file": f.name, "ok": False, "problem": str(e), "at": f.stat().st_mtime})
    return sorted(out, key=lambda x: (-x["at"], x["file"]))


def automatic(db: sqlite3.Connection, folder: Path) -> Path | None:
    """At most one a day, only if something changed; the last ten are kept. Backups that the user asked for are never removed."""
    if not any(counts(db).values()):
        return None
    have = [b for b in listing(folder) if b["ok"]]
    if have and have[0]["fingerprint"] == fingerprint(db):
        return None
    if any(time.time() - b["at"] < AUTO_EVERY_S for b in have if b["label"] == "auto"):
        return None
    f = write(db, folder, "auto")
    for b in [b for b in listing(folder) if b["ok"] and b["label"] == "auto"][KEEP_AUTO:]:
        (folder / b["file"]).unlink(missing_ok=True)
    return f


def difference(db: sqlite3.Connection, path: Path) -> dict:
    """What a restore would change, in the words of the user: sounds, judgements, measurements, uses."""
    def view(d):
        rows = {r[0]: r[1:] for r in d.execute("SELECT id,plugin,name,COALESCE(rating,''),avoid,note,user_tags FROM presets")}
        return {"presets": {(i, *r[:2]) for i, r in rows.items()}, "judgements": {(i, *r) for i, r in rows.items() if r[2] != "" or r[3] or r[4] or r[5] != "[]"},
                "measurements": set(d.execute("SELECT preset_id,result FROM preset_measurements")),
                "uses_in_projects": set(d.execute("SELECT preset_id,project,track,role,slot,COALESCE(until,0) FROM preset_placements"))}
    with closing(_open(path)) as b:
        old, now = view(b), view(db)
    return {k: {"lost": len(now[k] - old[k]), "comes_back": len(old[k] - now[k])} for k in now}


def restore(db: sqlite3.Connection, path: Path) -> None:
    """Replace the catalogue by the backup in one transaction: it arrives whole or nothing changes."""
    want = check(path)["fingerprint"]
    with closing(_open(path)) as b, db:
        for t in TABLES:
            cols, rows = _rows(b, t)
            if set(cols) - set(_columns(db, t)):
                raise ValueError("the backup has columns this Nocturne does not know")
            db.execute(f"DELETE FROM {t}")
            db.executemany(f"INSERT INTO {t}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", rows)
        if fingerprint(db) != want:
            raise ValueError("the restored catalogue does not equal the backup: nothing was changed")
    # another computer or a changed disk: a file that is not here is marked, so that the next scan can find it at its new place
    gone = [(i,) for i, p in db.execute("SELECT id,path FROM presets WHERE path IS NOT NULL AND missing=0").fetchall() if not os.path.exists(p)]
    with db:
        db.executemany("UPDATE presets SET missing=1 WHERE id=?", gone)
