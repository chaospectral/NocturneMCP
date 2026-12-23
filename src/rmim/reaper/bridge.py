"""Single controlled REAPER Bridge.

RMIM talks to REAPER through one channel: the reaper-daemon v3 file protocol (Lua bridge running
inside REAPER's main thread, so every API call is main-thread safe and wrapped in an undo block).
RMIM adds on top: a process-wide command lock (no conflicting commands), unique timestamped ids,
timeouts, heartbeat/disconnect detection, reconnect waiting, an idempotency journal for mutations,
structured errors, and batching. REAPER-side logic RMIM needs beyond the daemon's verbs lives in
lua/rmim_ops.lua and runs through `run_script` (one undo point per RMIM operation).
"""
from __future__ import annotations

import json
import os
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

READ_ONLY = {"get_context", "scan_fx", "get_fx_parameters", "get_tempo_markers", "get_render_settings", "get_items", "get_track_routing",
             "get_selected_track", "get_capture_preflight", "get_midi_notes", "list_actions", "get_fx_param_automation",
             "get_mix_snapshot", "discover_drum_map"}


class BridgeError(Exception):
    def __init__(self, code: str, message: str = "", details: Any = None, command_id: str | None = None, may_have_executed: bool = False):
        super().__init__(f"{code}: {message}")
        self.code, self.message, self.details, self.command_id, self.may_have_executed = code, message, details, command_id, may_have_executed

    def as_dict(self) -> dict:
        return {"ok": False, "error": {"code": self.code, "message": self.message, "details": self.details},
                "command_id": self.command_id, "may_have_executed": self.may_have_executed}


def _local_now() -> datetime:
    return datetime.now().astimezone()


def make_id(prefix: str = "agent") -> str:
    return f"{prefix}-{_local_now().strftime('%Y-%m-%dT%H-%M-%S')}-{secrets.token_hex(6)}"


class Transport:
    """Abstract transport (FileTransport for real REAPER, FakeTransport for tests)."""

    def submit(self, command: dict) -> None: ...

    def poll(self, command_id: str) -> dict | None: ...

    def heartbeat(self) -> dict | None: ...

    def describe(self) -> dict:
        return {"transport": type(self).__name__}


class FileTransport(Transport):
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.inbox, self.outbox = self.root / "inbox", self.root / "outbox"
        cfg = self.root / "bridge" / "bridge_config.json"
        self.config = json.loads(cfg.read_text(encoding="utf-8")) if cfg.exists() else {}

    def submit(self, command: dict) -> None:
        if self.config.get("auth_token"):
            command["token"] = self.config["auth_token"]
        self.inbox.mkdir(parents=True, exist_ok=True)
        tmp = self.inbox / f"{command['id']}.json.tmp"
        dst = self.inbox / f"{command['id']}.json"
        tmp.write_text(json.dumps(command), encoding="utf-8")
        os.replace(tmp, dst)  # publish atomically (protocol rule)

    def poll(self, command_id: str) -> dict | None:
        f = self.outbox / f"{command_id}.json"
        if not f.exists():
            return None
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None  # partially written; try again next tick
        try:
            f.unlink()  # the reader owns outbox cleanup
        except OSError:
            pass
        return data

    def heartbeat(self) -> dict | None:
        f = self.root / "bridge" / "heartbeat.json"
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def describe(self) -> dict:
        return {"transport": "reaper-daemon file protocol v3", "root": str(self.root),
                "gates": {k: self.config.get(k) for k in ("allow_audio_writes", "allow_project_save", "allow_script_execution",
                                                          "allow_preference_writes", "allow_risk_level_3")}}


@dataclass
class Bridge:
    transport: Transport
    timeout_s: float = 30.0
    poll_s: float = .05
    stale_heartbeat_s: float = 6.0
    journal_path: Path | None = None
    lua_ops_path: str | None = None
    _lock: threading.RLock = field(default_factory=threading.RLock)
    last_error: dict | None = None
    stats: dict = field(default_factory=lambda: {"sent": 0, "ok": 0, "failed": 0, "timeouts": 0})

    # ------------------------------------------------------------------ health
    def health(self) -> dict:
        hb = self.transport.heartbeat()
        if not hb:
            return {"connected": False, "reason": "no heartbeat file: is the reaper-daemon bridge script running inside REAPER?"}
        alive = hb.get("alive_at")
        age = None
        if alive:
            try:
                t = datetime.fromisoformat(alive.replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - t).total_seconds()
            except ValueError:
                pass
        busy = hb.get("busy")
        connected = age is not None and (age < self.stale_heartbeat_s or bool(busy))
        return {"connected": connected, "heartbeat_age_s": None if age is None else round(age, 2), "busy": busy,
                "project": hb.get("project_name"), "bridge_version": hb.get("bridge_version"), **self.transport.describe()}

    def wait_connected(self, max_wait_s: float = 20.0) -> dict:
        """Reconnect logic: wait (with backoff) until the heartbeat is fresh again."""
        t0, delay = time.time(), .25
        while True:
            h = self.health()
            if h["connected"]:
                return h
            if time.time() - t0 > max_wait_s:
                raise BridgeError("BRIDGE_DISCONNECTED", "REAPER bridge heartbeat is stale or missing", h)
            time.sleep(delay)
            delay = min(2.0, delay * 1.6)

    # ------------------------------------------------------------------ commands
    def send(self, type_: str, payload: dict | None = None, *, timeout_s: float | None = None, dry_run: bool = False,
             idempotency_key: str | None = None, require_connected: bool = True) -> dict:
        with self._lock:  # one command at a time across the whole server
            if require_connected:
                self.wait_connected(5.0)
            if idempotency_key and not type_ in READ_ONLY:
                prev = self._journal_lookup(idempotency_key)
                if prev is not None:
                    return {**prev, "idempotent_replay": True}
            cid = make_id()
            cmd = {"id": cid, "version": 3, "type": type_, "created_by": "rmim", "created_at": _local_now().isoformat(),
                   "dry_run": dry_run, "payload": payload or {}}
            self.transport.submit(cmd)
            self.stats["sent"] += 1
            deadline = time.time() + (timeout_s or self.timeout_s)
            while time.time() < deadline:
                rep = self.transport.poll(cid)
                if rep is not None:
                    if rep.get("ok"):
                        self.stats["ok"] += 1
                        if idempotency_key:
                            self._journal_store(idempotency_key, rep)
                        return rep
                    self.stats["failed"] += 1
                    err = rep.get("error") or {}
                    self.last_error = {"command": type_, "id": cid, **err}
                    raise BridgeError(err.get("code", "BRIDGE_FAILED"), str(err.get("details", "")), err, cid,
                                      may_have_executed=type_ not in READ_ONLY)
                hb = self.transport.heartbeat() or {}
                if hb.get("busy"):  # rendering: extend deadline while the bridge reports busy
                    deadline = max(deadline, time.time() + 2)
                time.sleep(self.poll_s)
            self.stats["timeouts"] += 1
            raise BridgeError("TIMEOUT", f"no reply for {type_} within {timeout_s or self.timeout_s}s", None, cid,
                              may_have_executed=type_ not in READ_ONLY)

    def batch(self, commands: list[dict], **kw) -> dict:
        """Several daemon commands in one undo block (daemon `batch`)."""
        return self.send("batch", {"commands": commands}, **kw)

    def lua(self, op: str, timeout_s: float = 60.0, **args) -> Any:
        """Run one RMIM Lua op (one undo point). Returns the Lua return value."""
        if not self.lua_ops_path:
            raise BridgeError("CONFIG", "lua_ops_path not configured")
        rep = self.send("run_script", {"path": self.lua_ops_path, "args": {"op": op, **args}, "timeout_seconds": int(timeout_s)},
                        timeout_s=timeout_s + 10)
        data = rep.get("data", {})
        return data.get("return_value")

    # ------------------------------------------------------------------ journal
    def _journal_lookup(self, key: str) -> dict | None:
        if not self.journal_path or not self.journal_path.exists():
            return None
        for line in self.journal_path.read_text(encoding="utf-8").splitlines()[-500:]:
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("key") == key:
                return e.get("reply")
        return None

    def _journal_store(self, key: str, reply: dict) -> None:
        if not self.journal_path:
            return
        self.journal_path.parent.mkdir(parents=True, exist_ok=True)
        with self.journal_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": key, "at": time.time(), "reply": {k: reply.get(k) for k in ("id", "ok", "type", "data")}}) + "\n")


class FakeTransport(Transport):
    """In-memory REAPER double for unit tests: implements a subset of commands & rmim ops on a dict model.
    It is NOT evidence that real REAPER works; integration tests use FileTransport."""

    def __init__(self):
        self.tracks: list[dict] = []
        self.regions: list[dict] = []
        self.tempo: list[dict] = [{"qn": 0, "bpm": 120, "num": 4, "den": 4, "linear": False}]
        self.replies: dict[str, dict] = {}
        self.hb = {"alive_at": datetime.now(timezone.utc).isoformat(), "project_name": "Fake", "bridge_version": 3}
        self.fail_next: str | None = None
        self.undo: list[str] = []

    def heartbeat(self):
        self.hb["alive_at"] = datetime.now(timezone.utc).isoformat()
        return self.hb

    def poll(self, cid):
        return self.replies.pop(cid, None)

    def _track(self, guid):
        for t in self.tracks:
            if t["guid"] == guid:
                return t
        raise KeyError(guid)

    def submit(self, cmd):
        cid = cmd["id"]
        if self.fail_next:
            code, self.fail_next = self.fail_next, None
            self.replies[cid] = {"id": cid, "ok": False, "type": cmd["type"], "error": {"code": code, "details": "injected"}}
            return
        try:
            data = self._exec(cmd["type"], cmd["payload"])
            self.replies[cid] = {"id": cid, "ok": True, "type": cmd["type"], "data": data}
        except Exception as e:  # noqa: BLE001
            self.replies[cid] = {"id": cid, "ok": False, "type": cmd["type"], "error": {"code": "SCRIPT_ERROR", "details": str(e)}}

    def _exec(self, typ, p):
        if typ == "get_context":
            return {"tracks": [{"guid": t["guid"], "name": t["name"]} for t in self.tracks], "project_name": "Fake", "tempo": self.tempo[0]["bpm"]}
        if typ != "run_script":
            return {"echo": typ}
        a = p["args"]
        op = a["op"]
        self.undo.append(op)
        if op == "project_info":
            return {"return_value": {"tracks": [{"guid": t["guid"], "name": t["name"], "index": i, "items": len(t["items"]), "fx": t["fx"]}
                                                for i, t in enumerate(self.tracks)],
                                     "markers": self.regions, "tempo_markers": self.tempo, "tabs": [{"index": 0, "path": ""}], "current_path": ""}}
        if op == "new_project_tab":
            self.tracks, self.regions = [], []
            return {"return_value": {"tracks": []}}
        if op == "create_tracks":
            out = []
            for t in a["tracks"]:
                g = "{" + secrets.token_hex(8).upper() + "}"
                self.tracks.append({"guid": g, "name": t["name"], "items": [], "fx": [], "env": {}, "rmim_id": t.get("rmim_id")})
                out.append({"name": t["name"], "guid": g, "rmim_id": t.get("rmim_id")})
            return {"return_value": {"created": out}}
        if op == "insert_clip":
            t = self._track(a["track"])
            if a.get("replace_rmim_clip"):
                t["items"] = [i for i in t["items"] if i["clip"] != a.get("rmim_clip_id")]
            item = {"clip": a.get("rmim_clip_id"), "start": a["start_qn"], "len": a["length_qn"],
                    "notes": [[n[0], a["start_qn"] + n[1], n[2], n[3], n[4] if len(n) > 4 else 0] for n in a.get("notes", [])]}
            t["items"].append(item)
            return {"return_value": {"item_guid": "{ITEM}", "notes_requested": len(a.get("notes", [])), "notes_inserted": len(item["notes"]),
                                     "notes_in_take": len(item["notes"])}}
        if op == "read_track_notes":
            t = self._track(a["track"])
            notes = [n + [i["clip"]] for i in t["items"] for n in i["notes"]]
            return {"return_value": {"notes": notes, "count": len(notes),
                                     "items": [{"rmim_clip": i["clip"], "start_qn": i["start"], "end_qn": i["start"] + i["len"]} for i in t["items"]]}}
        if op == "set_regions":
            if a.get("clear_prefix"):
                self.regions = [r for r in self.regions if not r["name"].startswith(a["clear_prefix"])]
            for r in a.get("regions", []):
                self.regions.append({"name": r["name"], "pos_qn": r["start_qn"], "end_qn": r.get("end_qn"), "region": r.get("end_qn") is not None})
            return {"return_value": {"added": a.get("regions", [])}}
        if op == "set_tempo_map":
            self.tempo = [{"qn": x["qn"], "bpm": x["bpm"], "linear": x.get("linear", False)} for x in a["points"]]
            return {"return_value": self.tempo}
        if op == "write_envelope":
            t = self._track(a["track"])
            key = a["target"] + str(a.get("fx", "")) + str(a.get("param", ""))
            pts = t["env"].setdefault(key, [])
            if a.get("clear"):
                pts.clear()
            pts += [[x[0], x[1], {"linear": 0, "slow": 2, "square": 1}.get(x[2] if len(x) > 2 else "linear", 0), 0] for x in a["points"]]
            pts.sort()
            return {"return_value": {"envelope": key, "points": pts}}
        if op == "fx_add":
            t = self._track(a["track"])
            g = "{FX" + secrets.token_hex(4).upper() + "}"
            t["fx"].append({"name": a["name"], "guid": g, "params": {i: .5 for i in range(8)}})
            return {"return_value": {"index": len(t["fx"]) - 1, "name": a["name"], "guid": g, "params": 8}}
        if op == "fx_params":
            t = self._track(a["track"])
            fx = next(f for f in t["fx"] if f["guid"] == a["fx"])
            return {"return_value": {"count": 8, "params": [{"index": i, "name": f"Param {i}", "normalized": v, "display": f"{v:.2f}"}
                                                            for i, v in fx["params"].items()], "preset": "", "preset_count": 0}}
        if op == "fx_set_params":
            t = self._track(a["track"])
            fx = next(f for f in t["fx"] if f["guid"] == a["fx"])
            res = []
            for v in a["values"]:
                before = fx["params"][v["index"]]
                fx["params"][v["index"]] = v["normalized"]
                res.append({"index": v["index"], "before": before, "requested": v["normalized"], "after": v["normalized"], "applied": True})
            return {"return_value": {"results": res}}
        if op == "push_arrangement":
            if a.get("new_tab"):
                self.tracks, self.regions = [], []
            if a.get("tempo"):
                self.tempo = [{"qn": x["qn"], "bpm": x["bpm"], "linear": x.get("linear", False)} for x in a["tempo"]["points"]]
            res = {"tracks": [], "regions": []}
            for t in a.get("tracks", []):
                tr = next((x for x in self.tracks if x.get("rmim_id") and x["rmim_id"] == t.get("rmim_id")), None)
                action = "updated" if tr else "created"
                if tr:
                    tr["items"] = [i for i in tr["items"] if not str(i["clip"]).startswith("clip_")]
                else:
                    tr = {"guid": "{" + secrets.token_hex(8).upper() + "}", "name": t["name"], "items": [], "fx": [], "env": {},
                          "rmim_id": t.get("rmim_id")}
                    self.tracks.append(tr)
                info = {"rmim_id": t.get("rmim_id"), "name": t["name"], "guid": tr["guid"], "clips": [], "action": action}
                for c in t.get("clips", []):
                    tr["items"].append({"clip": c["id"], "start": c["start_qn"], "len": c["length_qn"],
                                        "notes": [[n[0], c["start_qn"] + n[1], n[2], n[3], n[4] if len(n) > 4 else 0] for n in c["notes"]]})
                    info["clips"].append({"id": c["id"], "item_guid": "{ITEM}", "notes_requested": len(c["notes"]), "notes_inserted": len(c["notes"])})
                res["tracks"].append(info)
            for r in a.get("regions") or []:
                self.regions.append({"name": r["name"], "pos_qn": r["start_qn"], "end_qn": r.get("end_qn")})
            return {"return_value": res}
        if op == "track_health":
            return {"return_value": {"tracks": [{"rmim_id": t["rmim_id"], "guid": t["guid"], "name": t["name"], "volume": 1, "main_send": True,
                                                 "notes": sum(len(i["notes"]) for i in t["items"])} for t in self.tracks if t.get("rmim_id")]}}
        if op == "delete_tracks":
            gs = set(a.get("guids", []))
            before = len(self.tracks)
            self.tracks = [t for t in self.tracks if t["guid"] not in gs]
            return {"return_value": {"deleted": before - len(self.tracks)}}
        if op == "delete_clips":
            t = self._track(a["track"])
            ids = set(a.get("clip_ids", []))
            t["items"] = [i for i in t["items"] if i["clip"] not in ids]
            return {"return_value": {"deleted": len(ids)}}
        if op == "snapshot_copy":
            return {"return_value": {"snapshot": a["path"], "written": True}}
        raise KeyError(f"fake transport has no op {op}")


def default_daemon_root() -> Path | None:
    for c in [os.environ.get("RMIM_REAPER_DAEMON"), r"D:\Tools\reaper-daemon", str(Path.home() / "reaper-daemon")]:
        if c and (Path(c) / "bridge").exists():
            return Path(c)
    return None
