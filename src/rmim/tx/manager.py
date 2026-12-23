"""Transaction Manager: dry-run / plan preview, snapshot, commit, compensation-based rollback, undo of
RMIM operations, cancellation and partial-recovery reporting.

REAPER offers no multi-command atomicity. RMIM therefore (1) snapshots a copy of the .rpp before
significant changes, (2) records a compensating action for every mutation it performs (delete the
track/items it created, restore previous parameter values, restore previous tempo map / regions),
and (3) reports honestly what was and was not rolled back.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..ir.model import new_id


@dataclass
class Step:
    name: str
    compensation: dict | None  # {"op": lua_op, "args": {...}} replayed on rollback
    result: Any = None
    done: bool = False


@dataclass
class Transaction:
    id: str
    description: str
    dry_run: bool = False
    steps: list[Step] = field(default_factory=list)
    planned: list[dict] = field(default_factory=list)
    snapshot_path: str | None = None
    state: str = "open"  # open | committed | previewed | failed | rolled_back | partially_rolled_back
    error: str | None = None
    started: float = field(default_factory=time.time)
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def as_dict(self) -> dict:
        return {"id": self.id, "description": self.description, "state": self.state, "dry_run": self.dry_run,
                "steps": [{"name": s.name, "done": s.done, "reversible": s.compensation is not None} for s in self.steps],
                "planned": self.planned, "snapshot": self.snapshot_path, **({"error": self.error} if self.error else {})}


class TransactionManager:
    def __init__(self, bridge=None, backup_dir: str | Path | None = None, log_path: str | Path | None = None):
        self.bridge = bridge
        self.backup_dir = Path(backup_dir) if backup_dir else None
        self.log_path = Path(log_path) if log_path else None
        self.history: list[Transaction] = []
        self.current: Transaction | None = None

    # ------------------------------------------------------------------ lifecycle
    def begin(self, description: str, dry_run: bool = False, snapshot: bool = True, require_snapshot: bool = False) -> Transaction:
        """require_snapshot: refuse to start (SNAPSHOT_FAILED) when the backup copy of the .rpp cannot be written."""
        if self.current and self.current.state == "open":
            raise RuntimeError(f"transaction {self.current.id} still open: commit or roll back first")
        tx = Transaction(new_id("tx"), description, dry_run)
        if snapshot and not dry_run and self.bridge is not None and self.backup_dir is not None:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            path = str(self.backup_dir / f"{time.strftime('%Y%m%d-%H%M%S')}_{tx.id}.rpp")
            try:
                r = self.bridge.lua("snapshot_copy", path=path)
                tx.snapshot_path = r.get("snapshot") if r and r.get("written") else None
            except Exception as e:  # noqa: BLE001
                tx.planned.append({"warning": f"snapshot failed: {e}"})
            if require_snapshot and not tx.snapshot_path:
                raise RuntimeError(f"SNAPSHOT_FAILED: nothing was changed; no backup copy at {path} {tx.planned or ''}")
        self.current = tx
        return tx

    def step(self, name: str, action: Callable[[], Any], compensation: Callable[[Any], dict | None] | None = None,
             plan: dict | None = None) -> Any:
        """Run one action. If it (or cancellation) fails, earlier steps are compensated and the transaction is closed as
        `failed`, so the next one can start; the original error is re-raised."""
        tx = self._require()
        if tx.cancel_event.is_set():
            self._fail(tx, "CANCELLED")
            raise RuntimeError("CANCELLED")
        if tx.dry_run:
            tx.planned.append({"step": name, **(plan or {})})
            return None
        try:
            res = action()
            comp = compensation(res) if compensation else None
        except BaseException as e:
            self._fail(tx, f"{name}: {type(e).__name__}: {e}")
            raise
        tx.steps.append(Step(name, comp, res, True))
        return res

    def _compensate(self, tx: Transaction) -> tuple[list[dict], int]:
        """Undo the done steps, newest first. Returns (failures, number of steps undone)."""
        failures, undone = [], 0
        for s in reversed(tx.steps):
            if not s.done:
                continue
            if s.compensation is None:
                failures.append({"step": s.name, "reason": "irreversible (no compensation recorded)"})
                continue
            try:
                self.bridge.lua(s.compensation["op"], **s.compensation.get("args", {}))
                s.done = False
                undone += 1
            except Exception as e:  # noqa: BLE001
                failures.append({"step": s.name, "reason": str(e), "retry": True})
        return failures, undone

    def _fail(self, tx: Transaction, error: str) -> None:
        failures, _ = self._compensate(tx)
        tx.state, tx.error = "failed", error + (f"; not undone: {failures}" if failures else "")
        self.current = None
        self.history.append(tx)
        self._log(tx)

    def commit(self) -> dict:
        tx = self._require()
        tx.state = "committed" if not tx.dry_run else "previewed"
        self.history.append(tx)
        self.current = None
        self._log(tx)
        return tx.as_dict()

    def cancel(self) -> None:
        if self.current:
            self.current.cancel_event.set()

    def rollback(self, tx: Transaction | None = None) -> dict:
        tx = tx or self.current or (self.history[-1] if self.history else None)
        if tx is None:
            return {"rolled_back": False, "reason": "nothing to roll back"}
        failures, undone = self._compensate(tx)
        if not failures:
            tx.state = "rolled_back"
        elif undone or not all(f.get("retry") for f in failures):
            tx.state = "partially_rolled_back"
        else:  # nothing was undone (e.g. another project tab is active): stays undoable
            tx.state = "committed"
        if tx is self.current:
            self.current = None
            self.history.append(tx)
        self._log(tx)
        return {"transaction": tx.as_dict(), "failures": failures,
                "snapshot_for_manual_restore": tx.snapshot_path}

    def undo(self) -> dict:
        for tx in reversed(self.history):
            if tx.state == "committed":
                return self.rollback(tx)
        return {"rolled_back": False, "reason": "no committed RMIM transaction"}

    def _require(self) -> Transaction:
        if not self.current:
            raise RuntimeError("no open transaction")
        return self.current

    def _log(self, tx: Transaction):
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"at": time.time(), **tx.as_dict()}) + "\n")
