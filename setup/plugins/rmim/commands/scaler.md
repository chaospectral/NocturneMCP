---
description: DMPS mode /scaler - compose, harmonise and modulate inside the open Scaler 3 (Cubase 16 or standalone), verified by readback
argument-hint: "[what to write, in Russian or English]"
---

Work inside the Scaler 3 window that is already open, through the `scaler_*` operations of the RMIM MCP server.
`scaler_compose` is a direct tool; call every other one with `rmim_call(name, args)` and look up its schema with `rmim_describe`.

Request: $ARGUMENTS

1. `scaler_connect(mode="SCALER_FIRST")`. If there is no window, say what to open; plans are still possible.
2. If existing material matters: `scaler_get_state`, `scaler_analyze`.
3. PLAN: fill the structured task yourself (key, mode, style, bars, bpm, tracks, dials 0-10, modulations) and call `scaler_compose`, or the
   matching operation (`scaler_reharmonize`, `scaler_plan_modulation`, `scaler_generate_counterpoint`, `scaler_edit_track`, ...).
4. PREVIEW: show at least three variants, with reasons and scores. Ask which one, and where: Main Track, Sketch lanes, User Tracks.
5. APPLY only after a yes, with `confirm=true`. Tell the user to leave the Scaler window alone while it runs.
6. Report the returned status literally. Only `VERIFIED_IN_SCALER` means it is in Scaler. Offer `scaler_rollback`.

This mode allows an open Cubase. The rule that Cubase stays closed in the REAPER route is not changed by it.