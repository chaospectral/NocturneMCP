# CAPABILITY_MATRIX: what is verified, and how (2026-12-27)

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
| `sound_check_entries`, `mixing_compare_exports`, `mixing_check_levels` | tried on full real exports (126 bars, 17 channels) before and after repairs, UNIT with known faults |
| `melody_dialogue` | UNIT, file read back. With the turns of a real song it gives exactly the two parts that stand in its Cubase project (92 and 73 notes); a run from plan to import: OPEN |
| Triplet patterns in `cubase_pattern_plan` | CUBASE: the plan for the ending of that song matches the nine patterns placed there (166 notes), UNIT |
| `sequence_fade_out` | UNIT; its own notes placed in Cubase: OPEN |
| `cubase_archive_read`, `cubase_archive_compare` | tried on a real archive of 34 tracks: notes equal Cubase's own MIDI export; UNIT |
| `cubase_archive_write` | UNIT; on a copy of that archive written, read back, the other 30 tracks unchanged. Files made by scripts with the same method were imported into Cubase and proved there; a file of this operation itself: OPEN |
| `cubase_tempo_track` | gives point for point the file that was imported into Cubase and read back there (510 steps, 60 to 150 BPM), UNIT |
| Mixing checks with a changing tempo | tried on real exports of 13:54, UNIT |
| `tempo_in_steps`, `hold_s` of `finale_accelerate` | UNIT. On the places of the real song it gives a stair of 9 stages of 26 to 36 s, like the one imported there from a script; its own file in Cubase: OPEN |
| `mixing_check_drive`, `sound_check_phrase_ends`, `before_tempo`, `jumps` | tried on two full real exports (29 channels, before and after repairs) and a real archive, UNIT with known faults |
| `finale_accelerate` | UNIT; the finale of the song came from a script of the same method, notes of this operation in Cubase: OPEN |
| Composition, harmony, counterpoint, styles, transitions | UNIT |
| Guitar engine: riffs, solos, playability, packages | UNIT. Hydra 3.5 and Odin II maps were read in their windows; a run in Cubase: OPEN |
| `gie_to_project` | UNIT; into the open project with the route proved for other tracks |
| Articulation test and its measurement | UNIT with synthetic audio (a switch without effect, a silent one, a muted one); real library: OPEN |
| Guitar chain and string sketch | UNIT (pitch, decay, distortion, filters); not judged by ear |
| Sound tests, palette, EZdrummer kit | UNIT with synthetic audio (wrong tempo, wrong start, silence are refused); real instrument: OPEN |
| Stem checks (lows, mono, dynamics, movement, clicks) | UNIT with known faults; thresholds are working values |
| `workflow_mix_project` | tried on full real exports (39 channels, 18:31) before and after a mix made by hand: finds the same drone, pad and synth solo that had been repaired, and the level lost by it; UNIT with known faults. Treating a mix with it in Cubase: OPEN |
| `sound_profile_*` | tried on three finished pieces (13 to 18 minutes) with their stems; UNIT with known changes of level, tone and width. A new piece made from a profile: OPEN |
| MIDI files and packages | UNIT, compared note by note |
| DAWproject | valid against its schema; import into Cubase: OPEN |
| Installer | dry run and scripts tested on temporary folders; `install.cmd` on a new computer: OPEN |
