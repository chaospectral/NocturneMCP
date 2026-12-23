# LIMITATIONS (honest list)

1. **Cubase:** no .cpr is generated (format undocumented). DAWproject output is XSD-valid but its Cubase 16 import is not
   yet verified on this machine; forum reports show Cubase drops CC64 and plain MIDI tracks in DAWproject — RMIM writes
   instrument tracks and keeps SMF as the reference path. Chord Track, Arranger Track, Expression Maps and plugin
   automation require manual steps (exact checklist generated). No GUI automation of Cubase is performed.
2. **Plugin internals:** only parameters a plugin publishes are reachable. Falcon (program tree), Omnisphere (patch browser,
   unmapped automation), HALion zone editing and Scaler's internal chord logic are not controllable from the host.
   Padshop/Arturia factory presets are not enumerated by REAPER; RMIM searches `.vstpreset` files.
3. **Presets:** a REAPER FX chunk is REAPER-only and is labelled as such. A `.vstpreset` is copied only if one exists.
4. **Audio key/chord recognition** from mixed audio is a hint (overtones bias chroma); tempo of ambient material has
   half/double ambiguity. All estimates carry confidences.
5. **Atomicity:** REAPER cannot roll back multi-step operations atomically. RMIM uses compensations + `.rpp` snapshots and
   reports irreversible steps (e.g. render settings are restored but not undoable).
6. **Randomly modulated synths** render differently each time; timbre profiles should be built from several renders
   for such patches (call `sound_design_analyze_timbre` repeatedly; variance is visible in the profiles).
7. **Live input quantize** can only delay notes (adds latency up to one grid step); record-time and post-record
   quantize are separate and non-destructive (new item).
8. **Hardware MIDI keyboard** paths are implemented (REAPER input + JSFX) but were tested only with synthetic MIDI.
9. **EZdrummer 3 is not installed**; drum maps for Groove Agent kits must be discovered (`rhythm_analyze_drum_mapping`).
10. **ChatGPT** cannot reach a localhost stdio server; it needs an officially supported remote MCP connector, i.e. an
    HTTPS endpoint you expose deliberately (not provided by default; HTTP mode binds to 127.0.0.1 only).
11. The Python side has been tested in Linux (both MCP SDK major versions) and drives the real REAPER through the file
    bridge; its first run **on Windows** happens when you run `install.ps1`.
12. Placeholder instruments: the three test projects use ReaSynth so they render anywhere; assign your instruments
    (`workflow_design_instrument`) before judging the sound.
