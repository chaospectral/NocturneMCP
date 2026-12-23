"""0.4.8 audit: a failed step closes the transaction; snapshots and undo report the truth."""
import pytest

from rmim.tx.manager import TransactionManager


class B:
    def __init__(self, fail=(), written=True):
        self.calls, self.fail, self.written = [], set(fail), written

    def lua(self, op, **a):
        self.calls.append(op)
        if op in self.fail:
            raise RuntimeError(f"{op} failed")
        return {"written": self.written, "snapshot": a.get("path")}


def boom():
    raise ValueError("boom")


def test_failed_step_closes_transaction_and_undoes_earlier_steps():
    b = B()
    tm = TransactionManager(b)
    tm.begin("x")
    tm.step("one", lambda: 1, lambda r: {"op": "undo_one"})
    with pytest.raises(ValueError, match="boom"):
        tm.step("two", boom)
    assert b.calls == ["undo_one"] and tm.current is None
    d = tm.history[-1].as_dict()
    assert d["state"] == "failed" and "boom" in d["error"]
    tm.begin("y")


def test_cancelled_transaction_does_not_block_the_next_one():
    tm = TransactionManager(B())
    tm.begin("x")
    tm.cancel()
    with pytest.raises(RuntimeError, match="CANCELLED"):
        tm.step("s", lambda: 1)
    tm.begin("y")


def test_required_snapshot_failure_stops_before_any_change(tmp_path):
    for b in (B(fail=["snapshot_copy"]), B(written=False)):
        tm = TransactionManager(b, tmp_path)
        with pytest.raises(RuntimeError, match="SNAPSHOT_FAILED"):
            tm.begin("edit", require_snapshot=True)
        assert tm.current is None


def test_undo_can_be_retried_after_a_transient_failure():
    b = B(fail=["undo_one"])
    tm = TransactionManager(b)
    tm.begin("x")
    tm.step("one", lambda: 1, lambda r: {"op": "undo_one"})
    tm.commit()
    r = tm.undo()
    assert r["transaction"]["state"] == "committed" and r["failures"]
    b.fail.clear()
    assert tm.undo()["transaction"]["state"] == "rolled_back"


def test_failed_step_is_never_undone_later():
    tm = TransactionManager(B())
    tm.begin("x")
    with pytest.raises(ValueError):
        tm.step("two", boom)
    assert tm.undo()["rolled_back"] is False
