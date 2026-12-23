# DEVELOPMENT_STATE — where work stopped and exact next steps

## State on 2026-12-23: version 0.6.0, branch `feature/cubase-live`
New: refining the project open in Cubase (`cubase_live.py`, `cubase_live_worker.py`, `tests/test_051_cubase_live.py`; `CUBASE_EXPORT.md`).
188 operations, 75 direct tools + 3 discovery tools, 305 unit tests.
Open: try a real project of the owner (after a backup copy) with audio and automation; a project with meter changes; a new track; more than 32 tracks.

## Version 0.5.0, branch `feature/cubase-refine` (on top of `audit/0.4.8`)
New: refining Cubase projects (`src/rmim/cubase_refine.py`, `tests/test_050_cubase_refine.py`, `CUBASE_EXPORT.md`).
185 operations, 73 direct tools + 3 discovery tools, 287 unit tests.
Open: try it with a MIDI file and a DAWproject exported by Cubase 16; repeat the REAPER integration tests; merge
`feature/cubase-refine` into `main` (contains the audit), then run step 1 below.

## Version 0.4.8, branch `audit/0.4.8`
Audit finished: 23 defects fixed, one commit per topic. List, verified and not verified: `AUDIT_2026-12-23.md`.
178 operations, 68 direct tools + 3 discovery tools. 254 unit tests; 7/7 REAPER integration tests.
The code is in git since this audit (`workspace/`, `renders/`, `studio/` and machine-local config are not versioned).

Next steps
1. Merge `audit/0.4.8` into `main`; run `scripts\update.ps1`; restart Claude Desktop, Claude Code and VS Code (running servers keep old code).
2. Import a package with Cyrillic names into Cubase 16: check names, the chords track (press Mute) and scale names, then `cubase_compare_projects`.
3. Repeat timbre profiles and mix analyses that were made from `…_Master.wav` files.
4. Automatic undo for `arranger_edit_reaper` (now: restore from the snapshot).

Decision (2026-12-23, owner): the unused ScaleMapper code stays (`jsfx/`, `_ensure_jsfx`, three blocked `midi_enable_*` operations).
It is not installed or loaded; do not remove it without asking.

---
The rest of this file is the record of session 1 (2026-12-15). Its JSFX and ReaSynth parts no longer apply.

## Done in session 1
All 10 stages implemented in code; 71 tests pass (MCP SDK 1.30 and 2.3). Live REAPER work through the daemon inbox:
environment audit, Lua op library, 3 test pieces pushed and verified note-exact, Padshop parameter scan + timbre profile
from a real render, JSFX white-keys mapping verified, master render analysed, three Cubase packages built (EXPORT_VERIFIED).

REAPER tabs created by RMIM (your original tab was not modified): Dark Cathedral, Black Orbit, Forgotten Kingdom (all
unsaved, ReaSynth placeholders). Renders: `D:\Tools\RMIM\renders\timbre_padshop_init_v1.wav`,
`D:\Tools\RMIM\workspace\renders\Dark_Cathedral_master_reasynth.wav`.

## Installed on Windows (after your approval)
`install.ps1` and the integration suite were launched through REAPER: venv (Python 3.12.10, MCP 2.3.0), JSFX, config,
client snippets, Claude Desktop registration (`%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json`,
backup kept). Unit 71/71, REAPER integration 5/5. Restart Claude Desktop to load the `rmim` server.

## Next steps (in order)
1. Restart Claude Desktop; check that the `rmim` tools appear; ask "RMIM, покажи свои возможности".
2. Extract `RMIM_session1_workspace.zip` into `D:\Tools\RMIM`.
3. Create `.vstpreset` candidates for Padshop/Pigments/HALion (save a few presets from each plugin into
   `Documents\VST3 Presets\...`) → run `workflow_design_instrument(..., mode="PRESET_FIRST")` for drone/pad/choir roles.
4. Replace ReaSynth placeholders in the three test pieces with HALion/Padshop/Falcon/Pigments; build TimbreProfiles for
   each role; regenerate counterpoint timbre-aware; render stems; `workflow_mix_project`.
5. Cubase: import `Black_Orbit_Cubase_Export` via MIDI and via DAWproject; export MIDI from Cubase; `cubase_compare_projects`
   → first `CUBASE_IMPORT_VERIFIED`.
6. Hardware test: arm a track with UCX MIDI input, White Keys in E dorian, record a phrase, `workflow_record_and_harmonize`.
7. Improvements queued: dungeon-synth chord-kind weighting (sus chords still chosen often), audio key detection with
   harmonic-salience weighting, Expression Map XML writer after verifying the format with a Cubase-saved map, Groove Agent
   kit map discovery helper, NeoCP-based Cubase restore adapter (documented MIDI Remote API).
