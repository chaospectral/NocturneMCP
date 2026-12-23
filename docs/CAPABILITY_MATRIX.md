# CAPABILITY_MATRIX — what is verified, where, and how (2026-12-15)

> Changes in 0.4.8 are verified in `AUDIT_2026-12-23.md` (sections "Что проверено" / "Что не проверено"). Renders of single tracks before
> 0.4.8 contained the whole mix; results below that used them in a multi-track project need repeating.

Verification venues:
* **LIVE** — executed against the user's running REAPER 7.86 on Windows through reaper-daemon, results read back.
* **UNIT** — pytest in the development container (71 tests pass on MCP SDK 2.3 and on 1.30, the Windows version).
* **WIN** — installed with `install.ps1` on Windows (Python 3.12.10, MCP SDK 2.3.0): 71/71 unit tests and 5/5 REAPER
  integration tests pass from Windows Python. **WIN-PENDING** = implemented, not yet exercised end-to-end on Windows.
* **NOT VERIFIED** — no real test possible here (Cubase GUI, hardware keyboard).

| Area | Capability | Status | Evidence |
|---|---|---|---|
| Bridge | file protocol, ids, timeouts, heartbeat, structured errors, journal | LIVE + UNIT | 20+ live commands, `get_context`, `run_script` replies |
| Bridge | `rmim_ops.lua` op library (project info, tracks, clips, notes, regions, tempo, FX, envelopes, render, rollback ops) | LIVE | project_info, push_arrangement ×3, read_rmim_notes ×3, fx_add/fx_params/fx_presets, render_tracks ×2 |
| IR | tempo map incl. ramps, bars/beats, stable ids, hashes | UNIT | test_tempo_map_ramps_and_bars |
| Composition | full multi-section pieces (3 test projects) | LIVE | Dark Cathedral 526 notes / Black Orbit 4 594 / Forgotten Kingdom 1 100 — **all notes exact** in REAPER (MIDI_VERIFIED) |
| Harmony | mode detection with ambiguity, harmonisation variants, voicing DP, voice-leading analysis, modulation strategies | UNIT | test_core (harmony/modulation tests) |
| Melody | motif + phrase plan, 15 developments, alternative endings, question/answer, seed reproducibility | UNIT | test_all_developments, test_melody_reproducible |
| Counterpoint | 7 roles, timbre-aware min durations, masking penalty, metrics | UNIT + LIVE data | Black Orbit counter-line generated with the **measured Padshop profile** |
| Bass / rhythm / sequencer | 9 bass kinds, 9 rhythm kinds, euclid, polymeter, mutation, arpeggiator | UNIT + LIVE | pushed in Black Orbit / Forgotten Kingdom |
| Arrangement / transitions | sections, intensity curve, entries/exits, 8+ transition kinds with logic/effect, modulation paths | UNIT + LIVE | modulations realised in all three pieces |
| Styles | 14 profiles, blending, 13 expressive parameters | UNIT | test_styles_and_blend |
| Plugin intelligence | inventory (256 FX, 61 instruments), real parameter scan (Padshop: 634 params with names/displays/toggles/steps), preset enumeration | LIVE | fx_params / fx_presets replies |
| Plugin intelligence | Padshop programs via REAPER API | LIVE: **0 reported** | → use .vstpreset files (implemented, WIN-PENDING) |
| Sound design | test-MIDI plan → REAPER render → TimbreProfile | LIVE | Padshop init: attack 0.12 s, sustain −2.4 dB, mono, centroid 285 Hz, chord +6.5 dB, short notes speak |
| Sound design | PRESET_FIRST audition / CUSTOM_SYNTHESIS loop | UNIT logic, WIN-PENDING live | needs .vstpreset candidates / bridge from Windows Python |
| Audio analysis | LUFS (BS.1770, ref values exact), true peak, ADSR, YIN pitch, spectra, MFCC, chroma, HPSS, onsets, stereo, masking | UNIT + LIVE file | ITU reference tones: −23.01 / −20.00 LUFS; Dark Cathedral master render analysed |
| Reference analysis | tempo, key hypotheses, structure | UNIT + LIVE file | tempo 68.6 vs true 60 (conf. 0.21); key from audio **unreliable** on overtone-rich synths (G dorian vs true D phrygian) — reported as hint only |
| MIDI performance | White Keys / scale lock / input quantize JSFX | blocked since 0.4 (offline mapping instead); was LIVE | REAPER output `[62,63,65,67,69,70,72,74]`, black key dropped = Python reference |
| MIDI performance | stuck-note safety, panic, quantize (triplets/dotted/swing/strength/groove) | UNIT | test_no_stuck_notes_on_mode_change, test_quantize_variants |
| MIDI performance | hardware keyboard recording | NOT VERIFIED | synthetic stream only (Forgotten Kingdom test) |
| Automation | volume envelopes written + read back | LIVE | 16/13/9 points per track in pushes |
| Automation | semantic lanes → bind to real param → write FX envelope | UNIT logic, WIN-PENDING live | |
| Mixing / mastering | stem analysis, masking matrix, role gain plan, true-peak limited preview | UNIT + LIVE file | Dark Cathedral: placeholder ReaSynth mix peaks +6.8 dBFS; preview −20 LUFS / −10.4 dBTP |
| Scaler | routing source→Scaler→target, capture, Scaler MIDI blocks | code only, WIN-PENDING | no API to Scaler internals (stated) |
| Cubase export | FULL_HYBRID and 7 other modes, manifest, checksums, DAWproject XSD-valid, import assistant, incremental diff | UNIT + package build | 3 packages: 19/19, 21/21, 19/19 checks → EXPORT_VERIFIED |
| Cubase import | DAWproject / MIDI import into Cubase 16 | **NOT VERIFIED** | requires a test in Cubase (`cubase_compare_projects` compares a re-exported MIDI) |
| Transactions | compensation rollback, snapshots, undo | UNIT + WIN live | test_rollback_removes_pushed_tracks passed in REAPER |
| Memory | SQLite memory, variants A/B, secret refusal | UNIT | test_memory_refuses_secrets |
| MCP | one server, 56 direct tools, 156 ops, resources, prompts, stdio, loopback HTTP | UNIT (SDK 1.30 + 2.3) | test_mcp_contract |
| Installer / scripts | install, doctor, health, update, uninstall, start/stop, backup | WIN | install.ps1 + doctor.ps1 ran; fixed during the run: Claude Desktop MSIX config path, UTF-8 BOM, PS 5 quoting |
