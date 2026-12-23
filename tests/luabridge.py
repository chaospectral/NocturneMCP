"""Bridge double that runs the REAL lua/rmim_ops.lua against the in-memory REAPER mock (needs lupa)."""
import json
from pathlib import Path

import lupa

ROOT = Path(__file__).resolve().parents[1]
MOCKS = [ROOT / "tests" / "lua" / n for n in ("reaper_mock.lua", "reaper_mock_push.lua")]


class LuaBridge:
    fake = True

    def __init__(self):
        self.L = lupa.LuaRuntime(unpack_returned_tuples=True)
        for m in MOCKS:
            self.L.execute(m.read_text(encoding="utf-8"))
        self.ops = (ROOT / "lua" / "rmim_ops.lua").read_text(encoding="utf-8")
        self.fn = self.L.eval("function(src, a) _G.args = a; return load(src, 'rmim_ops')() end")
        self.M = self.L.eval("MOCK_state()")
        self.calls: list[str] = []

    def lua(self, op, timeout_s=60, **args):
        self.calls.append(op)
        args = json.loads(json.dumps(args))  # what the file bridge does: anything not JSON must fail here too
        r = self._py(self.fn(self.ops, self._lt({"op": op, **args})))
        self.L.eval("MOCK_run_deferred()")
        return r

    def health(self):
        return {"connected": True}

    def _lt(self, v):
        if isinstance(v, list):
            return self.L.table_from([self._lt(x) for x in v])
        if isinstance(v, dict):
            return self.L.table_from({k: self._lt(x) for k, x in v.items() if x is not None})
        return v

    def _py(self, v):
        if lupa.lua_type(v) == "table":
            keys = list(v.keys())
            if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
                return [self._py(v[k]) for k in sorted(keys)]
            return {k: self._py(x) for k, x in v.items()} if keys else []
        return v

    # ---- state helpers
    def tracks(self):
        return list(self.M.tracks.values())

    def names(self):
        return [t.name for t in self.tracks()]

    def notes(self, i):
        """[(pitch, start_qn, dur_qn, channel)] of track i, sorted by start."""
        out = []
        for it in self.tracks()[i]["items"].values():
            for n in (it.ev.values() if it.ev else []):
                out.append((n.p, round(it.pos * 2 + n.s / 960, 3), round((n.e - n.s) / 960, 3), n.ch))
        return sorted(out, key=lambda x: (x[1], x[0]))
