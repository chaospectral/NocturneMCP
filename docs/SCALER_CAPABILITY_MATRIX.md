# Scaler Capability Matrix

Измерено: Scaler 3 v3.4.0, отдельное приложение, Windows 11, 2026-12-23.
Четвёртый столбец — плагин в Cubase 16 Pro, тот же день. `MANUAL` в нём значит «там ещё не проверено»: Nocturne сменит статус, когда подтвердит операцию чтением (`scaler_capabilities`).

| Операция | Чтение | Запись | В Cubase 16: чтение / запись | Как проверено |
|---|---|---|---|---|
| `main_track_chords` | NATIVE_VERIFIED | MIDI_VERIFIED | NATIVE_VERIFIED / MIDI_VERIFIED | Write: Detect MIDI import -> Add to Main Track; read: Export MIDI, Multi Track. 128 chords / 512 notes exact |
| `main_track_chord_lengths` | NATIVE_VERIFIED | UI_VERIFIED | NATIVE_VERIFIED / UI_VERIFIED | Double / Half Length on all chords; 1/2, 1, 2 and 4 bars exact. One length per import: longer chords are repeated slots |
| `main_track_rhythm_velocity` | NATIVE_VERIFIED | UNSUPPORTED | MANUAL / UNSUPPORTED | Imported chords become equal blocks, velocity 110. Exact rhythm goes to a User Track |
| `user_track_notes` | NATIVE_VERIFIED | MIDI_VERIFIED | NATIVE_VERIFIED / MIDI_VERIFIED | Real-time recording from a MIDI port into an armed User Track; pitch, start, velocity exact and lengths unambiguous on a 1/16 grid at 100, 240 and 480 BPM (up to 1612 notes in one track). The window has to be active only at the start and at the end of a take |
| `user_track_create_rename_delete` | UI_VERIFIED | UI_VERIFIED | UI_VERIFIED / UI_VERIFIED | Motions > Create User Track, track menu. At most 13 tracks (Main Track included) are visible to UI Automation; more are refused beforehand |
| `track_sound_volume_pan` | MANUAL | MANUAL | UI_VERIFIED / UI_VERIFIED | Mixer strip and panel 'Sounds' > Internal Sounds (50 sounds of 3.4.0), read back from the strip. Tried in Cubase 16 on 2026-12-24, not in the standalone. About six strips are in view; instrument plug-ins are chosen by hand |
| `audio_export` | MANUAL | — | NATIVE_VERIFIED / — | Export Audio, range Arrangement, one track at a time with Solo and Mute; faster than real time (4:40 in 11 s). SIE measures masking on it and deletes the files. Tried in Cubase 16 on 2026-12-24, not in the standalone |
| `independent_tracks` | NATIVE_VERIFIED | MIDI_VERIFIED | NATIVE_VERIFIED / MIDI_VERIFIED | User Tracks stayed identical after the Main Track was cleared and replaced |
| `sketch_lanes` | UI_VERIFIED | MIDI_VERIFIED | UI_VERIFIED / MIDI_VERIFIED | Seven lanes, 8 chords each. Reading gives chord names only, not notes. SIE clears only lanes it wrote. Lane 6 was once shown with three cells taken but no names, in Cubase and in the standalone, and empty the next day; a lane that looks like that counts as taken |
| `sketch_to_main` | — | MANUAL | — / MANUAL | Scaler's own 'Add to Main Track' in Section C; SIE writes the chosen variant to the Main Track directly instead |
| `detect_scale` | UI_VERIFIED | — | MANUAL / — | Scale name shown by Scaler after detection |
| `tempo` | UI_VERIFIED | UI_VERIFIED | UI_VERIFIED / UI_VERIFIED | Global tempo field; locked while DAW Sync is on |
| `transport` | — | UI_VERIFIED | UI_VERIFIED / UI_VERIFIED | Rewind, play, stop |
| `daw_sync` | — | — | UI_VERIFIED / UI_VERIFIED | Plug-in only: menu of the Play button. SIE switches it off while it records and on again afterwards. In Cubase 16 Scaler follows start and stop (tried from bar 1), but misses the first start after it was stopped with its own button |
| `auto_voice_leading` | NATIVE_VERIFIED | UI_VERIFIED | NATIVE_VERIFIED / UI_VERIFIED | Button in the chord editor when chords are selected; the result is read by MIDI export and compared with Nocturne |
| `voice_grouping_motion_humanize` | UI_VERIFIED | MANUAL | MANUAL / MANUAL | Switch state is readable; not driven by SIE because it changes playback of exact notes |
| `motion_tracks` | NATIVE_VERIFIED | MANUAL | MANUAL / MANUAL | Exported with the arrangement; choosing a Motion is left to the user |
| `explore_colors_circle_modulation_pages` | — | MANUAL | — / MANUAL | Pages open and their buttons are named; results are musical suggestions for the user, SIE has its own engine |
| `midi_editor_note_edit` | — | UNSUPPORTED | — / UNSUPPORTED | Notes in the editor have no accessible elements. Edits are made by writing a new verified track |
| `midi_channel_per_track` | MANUAL | MANUAL | UI_VERIFIED / UI_VERIFIED | Track menu > MIDI Output Channel, set and read again per track (scaler_midi_channels). Tried in Cubase 16 on 2026-12-24, not in the standalone. The output device is left to the user |
| `chord_set_export` | NATIVE_VERIFIED | — | MANUAL / — | Export Chord Set (XML, notes only) |
| `user_preset_export` | — | MANUAL | — / MANUAL | Works only after saving a preset to the user's library; not done automatically |
| `full_state_backup` | NATIVE_VERIFIED | NATIVE_VERIFIED | MANUAL / MANUAL | Standalone only: Options > Save / Load a saved state. Restore proved by identical export. In a DAW the project holds the state |
| `drag_and_drop_out` | — | MANUAL | — / MANUAL | Dragging MIDI to the DAW needs the mouse |
| `undo` | — | UI_VERIFIED | — / MANUAL | Undo / Redo buttons; SIE uses its own versions instead |
