# DEVELOPMENT

* Add an operation: write a method on `RMIMService`/`RMIMServiceExt`, decorate with
  `@op(category, summary, high_level=..., mutates_reaper=..., needs_reaper=...)`. Schema, search and `rmim_call` pick it up.
  Use `typing` annotations (they become the JSON schema). Return JSON-serialisable dicts.
* REAPER-side logic: add a function `R.<name>()` to `lua/rmim_ops.lua`, read arguments from `A`, return a table. Call it
  with `bridge.lua("<name>", **args)`. Keep one logical change per call (one undo point). Address tracks by GUID or
  `rmim:<id>`; FX by GUID or `index:<n>`.
* Generators must be deterministic for a seed and must never overwrite `Clip.locked` / non-generated clips.
* Every mutating op must read back and return a `verification` object; never claim more than the checks prove.
* Live REAPER work during development can be driven through the daemon inbox (see `tests/test_reaper_integration.py`).
* Regenerate docs: `python tools/gen_docs.py` (or the snippet in CHANGELOG 0.1.0) to rebuild MCP_TOOLS / API_REFERENCE.

State of development and the exact next steps: `docs/DEVELOPMENT_STATE.md`.
