# TESTING

0.8.0 (2026-12-24): 501 tests pass (`tests/gie` included), 188 of them for the Scaler engine (`tests/test_060…063`); the 7 REAPER integration tests were not run.
`tests/scaler_fake.py` is a model of Scaler 3.4.0 with its measured limits: it proves the logic of RMIM, not Scaler. What the real Scaler did
is in `SCALER_REPORT_RU.md`. Use `--basetemp` with a different folder per process when parts of the suite run in parallel.

State on 2026-12-23 (0.6.0): 305 unit tests pass. Live in Cubase 16.0.5 on a test copy (11 tracks, 68 bars, 78 BPM): replaced bars of a melody, of a
sequence with controllers and of a bell track, all other tracks unchanged; a forced failure was undone completely. `tests/test_051_cubase_live.py`
runs the same code against a model of Cubase with the measured quirks.
REAPER: 7/7 REAPER integration tests passed on 0.4.8 and were not repeated (`pytest -m reaper`; new tabs only, instrument
Padshop or `RMIM_TEST_INSTRUMENT`). `tests/test_048_*.py` hold one file per audit topic. The Lua code runs against a REAPER mock and needs
`lupa` (in `requirements.txt`); without it these tests are skipped. The table below is the record of 2026-12-15.

| Suite | File | Needs | Count | Result (2026-12-15) |
|---|---|---|---|---|
| Unit: theory, harmony, melody, counterpoint, parts, styles, performance | tests/test_core.py | nothing | 47 | pass |
| System: IR, SMF round trip, arrangement, transitions, export modes, import assistant, DSP reference values, timbre profile, memory, transactions (FakeTransport), MCP contract | tests/test_system.py | nothing | 24 | pass |
| MCP SDK compatibility | same suites under MCP 1.30 and 2.3 (Linux) and 2.3 on Windows | — | 71 ×3 | pass |
| REAPER integration (push + MIDI verify, param verify_change, render + AUDIO_VERIFIED, export, rollback) | tests/test_reaper_integration.py (`-m reaper`) | Windows + REAPER + daemon | 5 | **5/5 pass** (Windows, REAPER 7.86, 2026-12-15) |
| Live sessions performed during development (through the daemon inbox) | — | REAPER | — | see CAPABILITY_MATRIX (MIDI_VERIFIED ×3 pieces, JSFX mapping, Padshop scan + timbre profile, renders) |

FakeTransport tests are contract tests of RMIM logic, **not** tests of REAPER. Cubase import is not automated (manual
check + `cubase_compare_projects`).
