---
description: Mode /scaler (off by default in Nocturne) - compose, harmonise and modulate inside the open Scaler 3 (Cubase 16 or standalone), verified by readback
argument-hint: "[what to write, in Russian or English]"
---

These operations are off by default since 1.10.0. If they answer "switched off", say so and name the way on (`"scaler_enabled": true` in `config/nocturne.json`, then restart the client); do not change it unasked.

Work inside the Scaler 3 window that is already open, through the `scaler_*` operations of the Nocturne MCP server.
`scaler_compose` is a direct tool; call every other one with `nocturne_call(name, args)` and look up its schema with `nocturne_describe`.

Request: $ARGUMENTS

1. `scaler_connect(mode="SCALER_FIRST")`. If there is no window, say what to open; plans are still possible.
2. If existing material matters: `scaler_get_state`, `scaler_analyze`.
3. PLAN: fill the structured task yourself (key, mode, style, bars, bpm, tracks, dials 0-10, modulations) and call `scaler_compose`, or the
   matching operation (`scaler_reharmonize`, `scaler_plan_modulation`, `scaler_generate_counterpoint`, `scaler_edit_track`, ...).
4. PREVIEW: show at least three variants, with reasons and scores. Ask which one, and where: Main Track, Sketch lanes, User Tracks.
5. APPLY only after a yes, with `confirm=true`. Tell the user to leave the Scaler window alone while it runs.
6. Report the returned status literally. Only `VERIFIED_IN_SCALER` means it is in Scaler. Offer `scaler_rollback`.
