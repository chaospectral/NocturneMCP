# DEVELOPMENT_STATE

Version 1.11.0, branch `nocturne`, 2027-01-02. Fork of RMIM 0.9.0.

Open, in this order, always on a copy of a Cubase project:
0. The desk: proved in Cubase 16.0.5 on 2026-12-29 are play, stop, check_sounding, set_switches (mute), send_command and check_before_export. Open: a loop, solo and record state, `project_path` of check_sounding.
1. `plugin_set_parameters` with `plugin_restore_state`, `mixing_apply`, `plugin_load`.
2. `sound_test_midi` with a real instrument: import, export, measure.
3. A guitar library: `gie_test_articulations`, export, `gie_measure_articulations`; then a package through `gie_to_project` and `cubase_live_apply`.
4. `mixing_check_stems` on a full export; adjust thresholds if healthy material raises alarms. (The other `mixing_check_*` and `mixing_compare_exports` were tried on full exports of 17 channels.)
   `workflow_mix_project` was measured on three exports of one song (39 channels) whose mix had been made by hand; the pass from the word of the user to the finished mix with 1.9.0 itself: open.
5. `mpe_melody` with another MPE instrument than Falcon 27 and another tempo than 60.
6. `melody_dialogue` and `sequence_fade_out` from the plan to the placed parts. The dialogue and the ending of the song were made with scripts of the same method, before these operations existed.
7. A file of `cubase_archive_write` imported into Cubase (curves, patterns, notes), then `cubase_archive_compare`; `finale_accelerate` from the plan to the placed parts. The finale of the song was made with scripts of the same method.
   Likewise a stair of `tempo_in_steps`: the one in the song came from a script of the same method and was imported there.
   Sound profiles (1.11.0): Quasar Wind / cd-1 was measured from three real pieces and their stems; composing and mixing a new piece from it: open.
8. A project with meter changes, folders, more than 32 tracks; import of a DAWproject.
