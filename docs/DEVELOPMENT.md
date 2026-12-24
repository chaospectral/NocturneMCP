# DEVELOPMENT

* Add an operation: a method on one of the service classes with `@op(category, summary, high_level=..., needs_cubase=..., mutates_cubase=...)`. Schema, search and `nocturne_call` pick it up. Type annotations become the JSON schema. Return JSON-serialisable dicts.
* Anything that changes the open project: without `confirm` only the plan; then change, read back, report `applied` per item; keep the values before.
* New commands for Cubase go into `cubase_live_worker.py`. It runs in another Python: only the standard library, `mido` and `neocp`, no import of Nocturne. Extend `FakeStudio` (`tests/test_100_cubase_ops.py`) or `FakeCubase` (`tests/test_051_cubase_live.py`) by what the real Cubase did, not by what would be handy.
* Generators are deterministic for a seed and never touch `Clip.locked`.
* Rebuild `MCP_TOOLS.md`, `API_REFERENCE.md` and `SCALER_CAPABILITY_MATRIX.md`: `python tools/gen_docs.py`.
* `tests/test_048_policy.py` keeps the other host out and finds texts that name a missing operation.

Next steps: `DEVELOPMENT_STATE.md`.
