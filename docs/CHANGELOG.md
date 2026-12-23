# CHANGELOG

## 0.3.1 — 2026-12-17
One-command setup from scratch (`setup/`): `install.cmd` in RMIM_Setup.zip runs `setup/bootstrap.ps1` — Python 3.12, Git,
REAPER, SWS 2.14.0.7, reaper-daemon (pinned commit) with autoload and gates, RMIM, MusicAI, and Claude plugins
(rmim, musicai) rewritten for the chosen folder. `-DryRun`, `-Yes`, `-InstallRoot`, `-SkipMusicAI`, `-SafeGates`,
`-RegisterClaudeDesktop`. `setup/package/make_setup.cmd` rebuilds the archive from an installed machine.

## 0.3.0 — 2026-12-16
REAPER Arranger analog and colours (standing rule for all projects).
* Parts = coloured regions named like Cubase Arranger events; play order = SWS Region Playlist "Arranger Chain 1",
  written into the saved project and verified by save/reload (format from the SWS sources).
* Part edits with all content: duplicate, move, delete, reorder (`rmim_ops.lua` arranger_edit; constant tempo).
* Colours: tracks by role (mixer strips follow), items shaded by part, regions by part; one palette shared with the
  Cubase export (`compose/colors.py`).
* SWS discovery: `sws_info` lists real action names; actions are run by exact name only.
* `project_push_to_reaper` sets up arranger + colours automatically; `project_info` reports track colour and rmim_id.
* SWS playlist chunk goes into `<EXTENSIONS>` (found on a project saved by SWS 2.14.0.7); colouring cuts MIDI items
  at part boundaries; FX returns are matched before instruments in the colour rules ("FX05 Long Snare Hall").
* Tests: Lua ops run against an in-memory REAPER mock (`tests/lua/reaper_mock.lua`, needs `lupa`).

## 0.2.0 — 2026-12-16
Standing REAPER -> Cubase rules for all projects (`compose/cubase_rules.py`).
* Muted MIDI track `CHORDS to Cubase (muted)` with block chords, one item per section; mute is now pushed to REAPER
  (`build_push_args` -> `B_MUTE` in `push_arrangement`); no instrument is loaded on it.
* Explicit Cubase Chord Track scales per chord span (`02_Harmony/Cubase_Chord_Track_Scales.json`, Automatic Scales OFF).
* MIDI clips cut at Arranger parts before push and export; `Sections.json` gains `arranger_event_name`,
  `split_midi_at_bars`; new `02_Harmony/Chords_to_Cubase.mid` and `13_Cubase_Import/Cubase_Steps.md`.
* Export works on a copy of the IR; server instructions and `export_to_cubase` prompt carry the rules.
* Tests: `tests/test_cubase_rules.py` (5).

## 0.1.0 — 2026-12-15
First working version.
* Unified MCP gateway (56 direct tools, 156 operations, resources, prompts; MCP SDK 1.x and 2.x).
* Single REAPER bridge on reaper-daemon v3 + `rmim_ops.lua` (push/read/verify, FX, envelopes, renders, rollback ops).
* Theory core (24 built-in modes + user modes, chords, functions, dissonance), mode detection with ambiguity.
* Harmony (beam-search harmonisation with variants, voicing DP, voice-leading analysis, 5 modulation strategies).
* Melody (motif/phrase plan, 15 developments), Counterpoint (7 roles, timbre-aware), Bass, Rhythm, Sequencer.
* Arrangement / transitions / modulation inside a DAW-independent IR; 14 style profiles + blending.
* Audio intelligence (BS.1770 loudness, true peak, ADSR, YIN, spectra, MFCC, chroma, HPSS, stereo, masking),
  TimbreProfiles from real renders, reference analysis, mix plan, master preview.
* Live scale-lock / White Keys / input-quantize JSFX (verified identical to Python reference in REAPER).
* Cubase export (8 modes, DAWproject, manifest, checksums, import assistant, incremental diff, verification report).
* Project memory (SQLite) with variants; compensation-based transactions; PowerShell install/maintenance scripts.
* Test projects: Dark Cathedral, Black Orbit, Forgotten Kingdom (all pushed to REAPER and verified note-exact).
