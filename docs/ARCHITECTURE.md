# ARCHITECTURE

## Subsystems → modules

| # | Subsystem | Module |
|---|---|---|
| 1-2 | MCP Gateway, Tool Registry | `gateway/server.py`, `registry.py` (schemas from signatures, search, `rmim_call`) |
| 3 | REAPER Bridge | `reaper/bridge.py` (reaper-daemon v3 protocol, lock, ids, timeouts, heartbeat, journal) + `lua/rmim_ops.lua` |
| 4 | Project State Manager | `reaper/sync.py` (push IR, bind GUIDs, read real state, verify) |
| 5 | Musical Project IR | `ir/model.py` (Project, TempoMap, Track, Clip, PluginRef, AutomationLane, CompositionBlock, ChordEv…) |
| 6-15 | Composition, Harmony, Melody, Counterpoint, Bass, Rhythm, Sequencer, Arrangement, Transition, Modulation | `compose/arrangement.py`, `compose/harmony.py`, `compose/melody.py`, `compose/counterpoint.py`, `compose/parts.py` |
| 16 | Style Engine | `compose/styles.py` (14 profiles, blend, expressive params) |
| 17-18 | Plugin Intelligence, Sound Design | `plugins/intelligence.py`, `compose/sound_design.py` |
| 19-20 | Audio Analysis, Reference Analysis | `audio/analysis.py`, `audio/reference.py`, `audio/timbre.py` |
| 21-22 | MIDI Performance, Articulation | `midi/performance.py` (offline; the JSFX is no longer used); articulation tables in export |
| 23 | Automation | `service_ext.py` automation_* + `rmim_ops.lua write_envelope/read_envelopes` |
| 24 | Scaler Integration | `service_ext.py` scaler_* (MIDI routing + plain MIDI exchange) |
| 25-26 | Mixing, Mastering | `audio/mixing.py` |
| 27-28 | Cubase Export, Import Assistant | `export/cubase.py`, `export/dawproject.py`, `export/import_assistant.py` |
| 29 | Verification | `verify/engine.py` (levels, verify_change loop) |
| 30 | Transactions | `tx/manager.py` (dry-run, snapshot, compensation rollback, undo) |
| 31 | Project Memory | `memory/store.py` (SQLite, variants, secret refusal) |
| 32 | Workflow Orchestrator | `service_ext.py` workflow_* |
| — | Theory core | `theory/core.py` (modes incl. user-defined, chords, functions, dissonance), `theory/analysis.py` |

## Data flow of a typical request
1. Client calls `composition_generate` → Style blend → section plan → theme generation → harmonisation (beam search)
   → voicing DP → counterpoint (beam, timbre constraints) → bass/rhythm/sequences → transitions/modulations → automation
   → IR saved + memory facts.
2. `project_push_to_reaper` → transaction begin (snapshot) → one `push_arrangement` Lua call (one undo point) → GUIDs
   bound → `read_rmim_notes` → note-exact compare → `MIDI_VERIFIED`.
3. `sound_design_analyze_timbre` → test MIDI → render (settings restored) → DSP → TimbreProfile stored per role → used
   by counterpoint/melody/bass/rhythm.
4. `cubase_export_project` → package + manifest + checksums → re-read & compare → `EXPORT_VERIFIED`.

## Threading / REAPER main thread
All REAPER API calls run inside REAPER's own Lua (main thread) via the daemon. Python never blocks REAPER except during a
render, which the daemon flags as `busy` in its heartbeat (RMIM extends its timeout while busy).
