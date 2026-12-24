# DEVELOPMENT_STATE

Version 1.0.0, branch `nocturne`, 2026-12-24. Fork of RMIM 0.9.0.

Open, in this order, always on a copy of a Cubase project:
1. `plugin_slots`, `plugin_scan`, `plugin_get_parameters` (read only), then `plugin_set_parameters` with `plugin_restore_state`, `mixing_apply`, `plugin_load`.
2. `sound_test_midi` with a real instrument: import, export, measure.
3. A guitar library: `gie_test_articulations`, export, `gie_measure_articulations`; then a package through `gie_to_project` and `cubase_live_apply`.
4. `mixing_check_stems` on a full export; adjust thresholds if healthy material raises alarms.
5. A project with meter changes, folders, more than 32 tracks; import of a DAWproject.
