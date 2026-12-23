"""Verification Engine: Read Before -> Execute -> Read After -> Compare -> Verify -> Report.

A result never claims a level higher than the checks actually performed.
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Callable


class Level(str, Enum):
    FAILED = "FAILED"
    NOT_VERIFIED = "NOT_VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    COMMAND_VERIFIED = "COMMAND_VERIFIED"
    STATE_VERIFIED = "STATE_VERIFIED"
    MIDI_VERIFIED = "MIDI_VERIFIED"
    AUDIO_VERIFIED = "AUDIO_VERIFIED"
    MUSICAL_VALIDATION_COMPLETED = "MUSICAL_VALIDATION_COMPLETED"
    EXPORT_VERIFIED = "EXPORT_VERIFIED"
    CUBASE_IMPORT_VERIFIED = "CUBASE_IMPORT_VERIFIED"


class VerificationResult:
    def __init__(self, operation: str):
        self.operation = operation
        self.checks: list[dict] = []
        self.level = Level.NOT_VERIFIED
        self.started = time.time()
        self.notes: list[str] = []

    def add_check(self, name: str, passed: bool, evidence: Any = None, level_if_passed: Level | None = None):
        self.checks.append({"check": name, "passed": bool(passed), "evidence": evidence,
                            "level": level_if_passed.value if level_if_passed else None})

    def finish(self, target: Level) -> "VerificationResult":
        if not self.checks:
            self.level = Level.NOT_VERIFIED
        elif all(c["passed"] for c in self.checks):
            self.level = target
        elif any(c["passed"] for c in self.checks):
            self.level = Level.PARTIALLY_VERIFIED
        else:
            self.level = Level.FAILED
        return self

    def as_dict(self) -> dict:
        return {"operation": self.operation, "level": self.level.value, "passed": sum(c["passed"] for c in self.checks),
                "total": len(self.checks), "checks": self.checks, "notes": self.notes, "elapsed_s": round(time.time() - self.started, 3)}


def verify_change(read: Callable[[], Any], execute: Callable[[], Any], compare: Callable[[Any, Any, Any], tuple[bool, Any]],
                  operation: str, target: Level = Level.STATE_VERIFIED) -> dict:
    """Generic closed loop. `compare(before, exec_result, after)` -> (passed, evidence)."""
    vr = VerificationResult(operation)
    before = read()
    try:
        res = execute()
        vr.add_check("command", True, {"reply": res} if not isinstance(res, dict) else {k: res[k] for k in list(res)[:8]}, Level.COMMAND_VERIFIED)
    except Exception as e:  # noqa: BLE001
        vr.add_check("command", False, {"error": str(e)})
        vr.finish(target)
        vr.notes.append("command failed; state may still have changed if the error came after execution")
        return {"before": before, "after": None, "verification": vr.as_dict()}
    after = read()
    ok, ev = compare(before, res, after)
    vr.add_check("state_compare", ok, ev, target)
    vr.finish(target)
    return {"before": before, "after": after, "verification": vr.as_dict()}


def verify_param_change(before: dict, requested: dict[int, float], after: dict, tol: float = 1e-3) -> tuple[bool, dict]:
    ev = {}
    ok = True
    for idx, val in requested.items():
        b, a = before.get(idx), after.get(idx)
        applied = a is not None and abs(a - val) <= tol
        ev[idx] = {"before": b, "requested": val, "after": a, "applied": applied}
        ok &= applied
    return ok, ev


def verify_envelope(planned: list[tuple[float, float]], actual: list[list[float]], tol_qn: float = 1e-3, tol_v: float = 1e-3) -> tuple[bool, dict]:
    missing = []
    for qn, v in planned:
        if not any(abs(a[0] - qn) <= tol_qn and abs(a[1] - v) <= tol_v for a in actual):
            missing.append([qn, v])
    return not missing, {"planned": len(planned), "actual": len(actual), "missing": missing[:20]}
