# CAPABILITY_MATRIX: what is verified, and how (2026-12-25)

* **CUBASE**: done in Cubase Pro 16.0.5 and read back. *(RMIM)* = with the same code before the fork.
* **MODEL**: tested against a model of Cubase or Scaler with the behaviour that was measured in the real one.
* **UNIT**: automatic test with known material.
* **OPEN**: not tried for real.

| Area | Status |
|---|---|
| Read the open project, replace bars, take back a failed write | CUBASE (RMIM), MODEL |
| Pattern sequencer: enter and check notes, measure the octave and the length of the sound | CUBASE (RMIM), MODEL |
| Scaler 3.4.0: chords, voices, sounds, balance, MIDI channels, export to Cubase | CUBASE (RMIM), MODEL; details in `SCALER_REPORT_RU.md` |
| Plug-ins: list, slots, reading parameters | CUBASE, MODEL |
| Plug-ins: load, set parameters with read-back; faders | MODEL. The commands of the bridge behind them were used by hand in a real project; these operations themselves: OPEN |
| `verify_midi`, `cubase_capture_mixer` | MODEL |
| `mpe_melody`, `mpe_check` | CUBASE (Falcon 27, tempo 60: 49 notes, 8 held, all bends read back), UNIT. Import and moving the part: by hand |
| `sound_check_attacks`, `sound_check_resonance`, `mixing_check_overload` | tried on real exports before and after repairs the user had asked for, UNIT with known faults |
| Composition, harmony, counterpoint, styles, transitions | UNIT |
| Guitar engine: riffs, solos, playability, packages | UNIT. Hydra 3.5 and Odin II maps were read in their windows; a run in Cubase: OPEN |
| `gie_to_project` | UNIT; into the open project with the route proved for other tracks |
| Articulation test and its measurement | UNIT with synthetic audio (a switch without effect, a silent one, a muted one); real library: OPEN |
| Guitar chain and string sketch | UNIT (pitch, decay, distortion, filters); not judged by ear |
| Sound tests, palette, EZdrummer kit | UNIT with synthetic audio (wrong tempo, wrong start, silence are refused); real instrument: OPEN |
| Stem checks (lows, mono, dynamics, movement, clicks) | UNIT with known faults; thresholds are working values |
| MIDI files and packages | UNIT, compared note by note |
| DAWproject | valid against its schema; import into Cubase: OPEN |
| Installer | dry run and scripts tested on temporary folders; `install.cmd` on a new computer: OPEN |
