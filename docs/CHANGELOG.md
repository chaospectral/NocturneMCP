# CHANGELOG

## Nocturne 1.11.0 — 2027-01-02
Sound profiles: how the finished pieces of an album sound, kept for the next ones. Profile = artist or series, sub-profile = one album.
* `sound_profile_add_piece` measures a final mix (loudness, dynamics, tone in thirds, width, course) and, with `stems_folder` and `roles`, the level, share of time, width and colour of every role. Facts: tempo, keys, form, style blend. Numbers only, no audio.
* `sound_profile_get` gives the range and the middle of all pieces, tempo, keys used so far, style blend, and the rules of the user; `sound_profile_guide` keeps these rules in six lists (wanted, avoid, harmony, form, instruments, mix); `sound_profile_list` shows what is there.
* `sound_profile_compare` and the new argument `sound_profile` of `workflow_mix_project` say what of a new mix lies outside the range of the album, and the smallest step back. Inside the range nothing is proposed.
* Files: `config/sound_profiles/<profile>/<sub-profile>.json`. The first one is Quasar Wind / cd-1 with three pieces.

## Nocturne 1.10.0 — 2026-12-31
The operations of Scaler are off by default. Nocturne writes harmony itself, and in practice Scaler was only a place to put it.
* New setting `scaler_enabled` (default `false`) in `config/nocturne.json`. Off: no `scaler_*` operation, no prompt `scaler`, no word about it in the instructions; a call says how to switch it on. `project_get_capabilities` names it under `switched_off`.
* The code, its tests and documents stay. `scripts/install_scaler.ps1` switches it on. Exports made earlier still work in `cubase_pattern_plan` and `cubase_pattern_bass` (`export_id`).

## Nocturne 1.9.0 — 2026-12-30
Mixing by one word. The process comes from the mix of a real piece (18 minutes, 39 channels).
* `workflow_mix_project` is the whole pass now, for «микшируем», «сводим», «сведи», 'mix it': phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics. One call measures an export and gives a treatment for every track in the order of its chain, with the process to follow in Cubase; without `folder` it gives the process only.
* `before` = the export from before the treatment: what changed on every track, and warnings for lost level, flattened peaks and new clipping.
* Resonances are found without notes: a semitone that sticks out of its neighbours on both sides. What is probably just the note played most is marked and gets no cut.
* `inside` = tracks that already sound in an exported group, so that they do not count twice. `sections`, `tempo` and `bpm` as in the other checks; without them the song is cut into equal parts.
* Changed: the result has `steps` and `treatment` in place of `check`, `analysis` and `plan`. Fader moves only for tracks whose role is known.
* New prompt `mix`, new command `/mix` of the Claude plug-in.
* Fixed: a test of the preset catalogue read the presets of the user when the Documents folder lies in OneDrive.

## Nocturne 1.8.2 — 2026-12-29, released with 1.9.0
The desk after its first run in the real Cubase 16.0.5, on a copy of a project with 34 channels.
* Fixed: with seconds as the main time format of the transport a passage could not be located, with a misleading error and possibly a moved cursor. Now it is said before anything is touched.
* Fixed: `cubase_stop` reported a timeout although Cubase had stopped.
* Fixed: quiet tracks and effect busses were called silent. They are listed as `very_quiet` now.
* Fixed: on a big project Cubase writes its MIDI file late and holds it for a while; reading waits for it now. A look at all plug-ins ends after 40 s and names the tracks it did not reach.
* All tracks are seen, not only the first 32: `cubase_check_sounding`, `cubase_check_before_export`, `cubase_set_switches`.
* `cubase_check_sounding` with `project_path` tells a track that is silent although it has notes from one that has no part in the passage.

## Nocturne 1.8.1 — 2026-12-29, released with 1.9.0
* Fixed: without `root` and `mode` every piece stood in D and in the most usual mode of the style; four drafts of `composition_explore` were all D Phrygian. Now key and mode are thrown as well, seldom those of the latest pieces, and the drafts of one series differ in them. A melody that was given keeps its own key. `boldness=0` still means D and the usual mode.

## Nocturne 1.8.0 — 2026-12-29, released with 1.9.0
After a comparison with yoka-cubase-mcp (AGPL-3.0). Only ideas were taken: no code and no data of that project is in here, everything goes through the bridge that Nocturne has. Tested on a model of Cubase, not in the real one.
* New `cubase_play`, `cubase_stop`: a passage or a section by name, on request in a loop.
* New `cubase_check_sounding`: plays a passage, watches the meters and names the tracks that stay silent. Why: eight tracks were silent for a long time because of a MIDI channel, and nobody noticed.
* New `cubase_check_before_export`: forgotten solo, mutes, armed tracks, cycle, names used twice; with `mixer=true` empty instrument slots and faders.
* New `cubase_set_switches`: mute, solo, record state, read back.
* New `cubase_find_commands`, `cubase_send_command`: key commands by name. What deletes, closes, records, imports or renders is refused.
* New `mastering_check_platform`: what a streaming platform does with a master, with the origin of every figure.
* New `composition_rate`, `composition_taste`: the verdict of the user on pieces and drafts; `composition_explore` stays away from what is like the disliked ones.

## Nocturne 1.7.0 — 2026-12-29, released with 1.9.0
Pieces that do not repeat. Measured before: 20 seeds gave one form, one harmonic rhythm and one drone, and without a seed every call gave the same piece.
* Without `seed` the composing operations throw dice and return the seed they used. `composition_generate`, `composition_develop_block`, `composition_generate_variants`, `harmony_generate_progression`, `harmony_harmonize_melody`, `melody_generate`, `sequence_generate`, the workflows.
* New `boldness` 0..1 in `composition_generate` (0.5 by default): order, number and length of sections, place of the climax, entries, centres and modes, harmonic rhythm, bass, drone, steps of the sequence, tempo. 0 keeps the usual form of the style. What the user gives is kept.
* Harmony is compared with older pieces without regard to key, sevenths or held chords; the search avoids turns of three chords that an older piece has. In a row of 30 pieces of 64 bars the share of worn turns in the last ten fell from 0.60 to 0.04 (dark ambient) and to 0.15 (dark Berlin school).
* New `harmony_learn` (MIDI, DAWproject, folders, the memory of another Nocturne or RMIM), `harmony_history` (leave out sketches), `harmony_check_repetition` (which older piece has the same chain of chords, and in which key).
* New `composition_explore` and `composition_choose`: several drafts far apart in harmony, form, melody and scoring, each with a MIDI file. Only the chosen one becomes a project.
* Fixed: the path of a modulation could be written into a far earlier part of a pad or choir that is silent in the section before.
* `preset_use` and `preset_usage` go through `nocturne_call` now: the list of direct tools stays below 80.

## Nocturne 1.6.0 — 2026-12-29, released with 1.9.0
Which preset sounds where, and a way back for the catalogue. Tested on models of Cubase and on files made by the tests.
* New `preset_use`: a preset on a track (or in a role) of a project. A new sound on the same track puts the former one into the history. `sound_test_measure` with `choose=true` and a named preset records it by itself.
* New `preset_usage`: one project, one preset or all projects; sounds that several projects share. `check_cubase=true` finds tracks without a record, another plug-in and changed settings in the open project. New `preset_release`: a sound was removed, or a record was wrong.
* `preset_search(not_used_in=...)` looks at sounds that are in use now; one that was replaced is free again.
* New `preset_backup`, `preset_backup_list`, `preset_restore`: the catalogue alone in one file, compared after writing. A restore shows first what would be lost, saves the present state, and arrives whole or not at all; the memory of the projects is not touched.
* `preset_index` makes a backup by itself before it changes the catalogue, at most one a day; ten are kept. `preset_backup_dir` in the config adds a second copy, best on another disk.
* Uses recorded by 1.5.0 are taken over at the first start.

## Nocturne 1.5.0 — 2026-12-29, released with 1.9.0
One catalogue of presets for all projects. Tried only on files written by the tests in the layout of the VST3 SDK, not yet on presets of real plug-ins.
* New `preset_index`: takes in every `.vstpreset` with plug-in, bank and the tags of the file. Unchanged files are skipped; a moved file keeps rating and measurements; a file that is gone is marked, not deleted; files that lie only in the cloud are listed by name and not downloaded.
* New `preset_search`: by timbre kind, own ranges, register, words, plug-in, rating, and without the sounds of other projects. Sounds measured on exported audio and guesses by name are two separate lists.
* New `preset_rate`: rating, avoid, note, tags, use in a project. Factory sounds without a file are kept by plug-in and name.
* `sound_test_measure` takes `plugin` and `preset` (or `preset_id`) and keeps the measurement in the catalogue. Before, neither name was stored and a measured sound was known to one project only.
* Fixed: `plugin_list_presets` and `plugin_scan_capabilities` did not look into a Documents folder that OneDrive has moved. Now the folder is read from Windows, with the usual OneDrive names besides. `preset_dirs` in the config adds folders.

## Nocturne 1.4.0 — 2026-12-27
From the repair of version 7 of the same song: an overload in the interlude, notes that broke off, and a last part that should get faster in steps instead of steadily. The checks were tried on its two full exports, before and after the repair.
* New `tempo_in_steps`: a stair of tempi with its rises at places of the arrangement and about `hold_s` seconds on every step. Equal ratios; the bars are chosen by a search over all given places. `finale_accelerate` takes `hold_s` for the same.
* New `mixing_check_drive`: how much of the output of a group (Instrument Stack, bus) no fader and no EQ on its inputs explains. On the song: the drone at bars 117-124 went from -16 to -23 dB, the pad above 400 Hz from -21 to -32 dB, after less level had been sent into the saturator.
* New `sound_check_phrase_ends`: how steeply the sound falls behind the last note before a rest. On the song: 52 torn-off ends in five voices before (worst 16 dB), 14 after (worst 11 dB).
* `mixing_compare_exports` takes `before_tempo`: bar by bar and section by section also when the tempo was changed between the exports.
* `cubase_archive_read` names the bars where a curve jumps, faders in dB. One such leftover jump (-1 to -5.8 dB) had torn off a note.

## Nocturne 1.3.0 — 2026-12-26
From the work on a 14-minute version of a song with a last third that gets faster and more frightening. Reading, tempo and checks were tried on the real files of that song.
* New `cubase_archive_read`: tracks, plug-ins, notes (MIDI parts and patterns) and every automation point of a track archive that Cubase wrote. On the song: 23 tracks with 11 491 notes equal what Cubase writes as MIDI, two of them apart from the octave of their Transpose.
* New `cubase_archive_write`: curves (in dB or 0..1), planned patterns and notes go into a copy of the archive, which is read back and compared; nothing else changes. Importing it replaces drawing by mouse. What is not known about the format is refused.
* New `cubase_archive_compare`: did the import arrive, or what changed between two versions.
* New `cubase_tempo_track`: a tempo that rises or falls as `.smt` for File > Import > Tempo Track, with the time of every bar. Equal to the file that was imported for the song.
* New `finale_accelerate`: sequence in nine densities with short minor-second neighbours, bass, drums and tempo, with a false calm and a bar of near silence.
* `mixing_check_stems`, `mixing_compare_exports`, `mixing_check_levels` take `tempo`: before, bars were cut wrongly as soon as the tempo changed, in projects with their own tempo map too. `mixing_check_levels` takes `phrase` for a rise over many bars.

## Nocturne 1.2.0 — 2026-12-25
From the work on a melody for two Knifonium tracks, a new ending and a heavier mix. The checks were tried on the real exports of that song, the two composing operations on their own output.
* New `melody_dialogue`: splits a melody of one voice between two instruments, question and answer. Legato inside a turn, the strongest velocity on its first note, the entering voice starts half a beat earlier. Writes MIDI and `Dialogue_Steps.md`, tells semitone rubs with other tracks.
* New `sequence_fade_out`: an ending that goes from quarters over triplets to thirty-seconds at constant tempo while velocities fall, with the chords cut for the pattern sequencer and the points of the volume curve.
* `cubase_pattern_plan` knows triplet resolutions (1/4T, 1/8T, 1/16T). Before, such notes were refused. Straight steps still win where both fit.
* New `sound_check_entries`: how abruptly a voice enters and whether a hole opens where two voices change; a rest written in the melody is told apart. On the song: 22 of 22 entries abrupt and 13 holes before the repair, none after it.
* New `mixing_compare_exports`: two exports section by section, with bands and each track against the mix. It names a compressor that lifts quiet bars more than loud ones. On the song it found the rejected version (pad 5 dB, drone 6 dB) and passed the final one.
* New `mixing_check_levels`: level bar by bar, jumps, and whether a fade or a rise is steady, with the tracks that go the other way. Such jumps come from points of automation left where the old ending was.
* Fixed: `mixing_check_overload` called the round top of a slow wave a flat top, because two of its steps were exactly zero. Now a cut needs a corner beside it, or six equal samples and more.

## Nocturne 1.1.0 — 2026-12-25
From the work on an MPE melody and on overloads that no meter showed. Tried on the real project in Cubase 16.0.5 and its exports.
* New `mpe_melody`: a melody with pitch bend, pressure and CC 74 per note as MIDI. Legato holds one note per phrase and glides from pitch to pitch; the file is read back and every written note compared with the pitch that sounds. `MPE_Steps.md` holds the import.
* New `mpe_check`: the same comparison on what Cubase itself writes from the open project (49 notes in 8 held ones, exact).
* New `sound_check_attacks`: the dip before and the rise after every note. Why: separate notes end to end fell by 11.6 dB before every note and sounded struck, whatever the attack of the instrument; as held phrases the dip was 1.5 dB.
* New `sound_check_resonance`: frequencies that are too strong under every note, from partials that no other note shares. It found the hump at 4.5 kHz that an EQ cut at 2.8 kHz had left.
* New `mixing_check_overload`: peaks, flat tops and the noise between the partials per track, alone or against an earlier export. Why: the listener heard overload while no track came near 0 dB; it was made by effects and layers inside two synthesizers.
* Fixed: `plugin_scan` with "acustica" found 9 of 82 plug-ins of Acustica Audio, because Cubase lists most of them under the vendor "Acqua". Both names are now one maker, alone or with other words ("acustica eq"), and for `vendor` in `plugin_load`.
* Tried in Cubase 16.0.5 on a real project, reading only: `plugin_scan`, `plugin_slots`, `plugin_get_parameters`, `cubase_live_status`.

## Nocturne 1.0.0 — 2026-12-24
Fork of RMIM 0.9.0 (https://github.com/chaospectral/Rmim), with its git history. One host: Cubase 16 Pro. RMIM goes on as its own project; both can be installed side by side.

Removed: the REAPER bridge, Lua and JSFX code, transactions in REAPER, rendering in REAPER, REAPER's arranger and colours, live MIDI modes, `CUBASE_LOCK` (it kept Cubase closed for the REAPER route).

Moved to Cubase
* Guitar engine (GIE): `gie_to_project` puts a package into the project (key switches or Expression Map route, tempo and meter checked), `cubase_live_apply` writes it into the open project. `gie_test_articulations` and `gie_measure_articulations` show on exported audio which
  key switches really do something.
* The two guitar effects of RMIM are now computed into WAV files: `guitar_process_audio` (amp, cabinet, EQ, chorus on a dry recording), `guitar_render` (a plucked sketch). `guitar_tone_plan` gives the same chain for inserts.
* Measured sounds: `sound_test_midi` -> export from Cubase -> `sound_test_measure`; `sound_design_evaluate` compares. The start and the tempo of the export are checked first. `ezdrummer_midi` and `ezdrummer_probe` work the same way.
* `palette_status` and `workflow_create_complete_composition` use these measurements.

New, from the work on a finished song in Cubase
* `plugin_scan`, `plugin_slots`, `plugin_load`, `plugin_get_parameters`, `plugin_set_parameters`, `plugin_save_state`, `plugin_restore_state`, `mixing_apply`, `cubase_capture_mixer`, `verify_midi`: through the bridge, changes only with `confirm=true`, read back, with the values before.
* `mixing_check_stems`: tracks that cancel each other in the lows, loss in mono, squashed dynamics, silences, clicks. `mixing_check_movement`: does a pad move while a chord is held. `workflow_mix_project`, `verify_tracks_audible`, `cubase_export_stems`, `audio_encode_mp3`.
* `automation_steps`: planned automation as a table of points to draw. `project_snapshot` and `project_restore` for the Nocturne project.

Fixed: a file whose channels are in opposite phase broke the spectral analysis.

Files: names of RMIM in imported material (`Bass (RMIM 1)`, sections `RMIM: ...`) are understood. The plug-in and fader operations were tested against a model of Cubase; what was tried in the real one is in `CAPABILITY_MATRIX.md`.

---
Everything below is the history of RMIM up to the fork, unchanged. Names, paths and operations are those of RMIM.


## 0.9.0 — 2026-12-24
Sequences and basses as pattern events of Cubase's Melodic Pattern Sequencer. Tried in Cubase Pro 16.0.5 on one project: a sequence (15 patterns, 747 notes) and a bass (14 patterns, 185 notes), both read back note for note.
* New `cubase_pattern_plan`: cuts a one-voice part at chords, Arranger parts and changes of scale, and gives for every pattern steps, resolution, root and scale from the Chord Track, velocities, gates and ties. It names notes outside
  the scale (Cubase would move them) and lengths a pattern cannot hold. `Pattern_Steps.md` holds the order of work that keeps the notes: root and scale go into the empty pattern, because choosing a root later transposes it.
* New `cubase_pattern_bass`: a bass under voices that are already there. Per chord one low tone without seconds, sevenths and tritones against drone, melody, counterpoints and sequence; four grooves, chosen per part or bars.
* New `cubase_pattern_enter`: plays the notes of one pattern into the open Pattern Editor (Step Input), rests and long notes too: a key held while the cursor moves becomes one tied note. Needs `confirm=true`; refused while Cubase plays or records.
* New `cubase_pattern_check`: Cubase writes its own MIDI file, every pattern is compared note by note. It tells apart a missing pattern, a transposition by the root note and notes moved by a wrong scale.
* New `cubase_pattern_sound`: measures the exported audio of the track against the plan: the octave that really sounds, the share of rumble and of clear partials, the fading of long notes. Why: notes and levels of both parts were proved,
  and still two presets with their main octave at 32' played them two octaves too low; the listener found the bass mumbling and the sequence too low.
* `cubase_pattern_plan` can move a part by octaves and warns when it lies on the pitch of another low voice.
* Fixed: a track could not be selected while the bridge still listed deleted tracks. The selection now goes by way of the track before it.
* Making, naming, scaling and placing patterns has no interface in Cubase. It is done by hand or by screen control.

## 0.8.0 — 2026-12-24
From Scaler to Cubase: voices on Cubase instruments, exact MIDI parts, and plans for Chord Track and Arranger Track.
* New `scaler_midi_channels`: reads and sets the MIDI output channel of every Scaler track and reads it again. The Main Track can feed an instrument directly; then a change of its chords is heard at once.
* New `scaler_export_to_cubase`: every voice as exact MIDI, cut at the parts. Scaler strikes a held chord anew in every slot; here it is tied, and voices that move overlap by 1/16. Chord names come from the plan if
  Scaler still holds it. Parts are suggested or given. The steps name the chords that Cubase leaves out by itself: those it has no name for (quartal) and those with the same tones as the chord before.
* New `scaler_check_in_cubase`: Cubase writes its own MIDI file, every voice is compared note by note. It recognises a Chord Track that plays into monitored tracks: seen live, 68 extra notes on each of five tracks.
* Fixed: Escape is sent only while a menu of Scaler is open. In Cubase it closed the window of the plug-in otherwise.
* Chord Track and Arranger Track cannot be written or read by any interface of Cubase. They are made by hand or by screen control, and checked by looking.

## 0.7.3 — 2026-12-24
* Fixed: with five or more tracks the list in Scaler scrolls, and User Tracks scrolled above the pinned Main Track were counted before it. The menus, arming and deleting of the first tracks could then reach
  another track (seen live: two MIDI channels were given to each other's voices). The Main Track now always counts first, as in Scaler's own order.
* A track menu is used only if it belongs to the right kind of track: only the Main Track has no 'Rename Track'. Otherwise it is closed and nothing is chosen.

## 0.7.2 — 2026-12-24
RMIM listens. The notes of a piece were proved, and its listener heard no melody, only thumping: every fader stood at 0 dB.
* New `scaler_check_balance`: takes the audio of every track from Scaler's own Export Audio and measures whether the melody and the other voices stand out from the rest, whether a sound only strikes, whether a
  drone throbs, whether the mix may clip. It suggests sounds or faders. Solo and Mute are used for a moment and put back; the audio files are deleted.
* The same check runs by itself after a verified write, an edit and a change of sounds (`check_sound=false` skips it). A failed measurement never undoes a proved change.
* Fixed: a Cubase project whose name contains 'Scaler' was taken for a Scaler window that waits for an answer.
* New `scaler_set_sounds` (2026-12-24): shows and sets the internal sound, volume and stereo position of Scaler's tracks, read back from the mixer. Scaler opens its sound list at the present sound; the list is paged up as well as down.
* An edited voice keeps its sound, volume and stereo position on the new track. Before, it fell back to Scaler's default sound.

## 0.7.1 — 2026-12-23
What 0.7.0 had not tried in Cubase, tried there, and what that brought to light.
* Rollback in a DAW records deleted or replaced User Tracks again from the stored version and proves them note by note. Before, they were lost.
* Fixed: Sketch failed when the Create page showed another section. All seven lanes are now read at once; a lane with nameless chords no longer counts as empty.
* New `scaler_clear_sketch`: empties only lanes SIE wrote and nobody changed since.
* SIE recognises its own unchanged tracks in a later session, so an edit replaces them instead of leaving a double.
* Auto Voice Leading can be compared in a DAW too, if the chords can be written back exactly.
* After recording with DAW Sync on, the answer says that Scaler misses the first start of the DAW.
* Fixed (2026-12-24): Scaler opens no menu while the mouse pointer is on another monitor (seen with 100 % and 175 %), so nothing could be recorded. The pointer is moved to Scaler's window for the menu and put back.
* Fixed (2026-12-24): the start of a recording drifts with the machine, and whole takes came 1/16 late or lost their first note. Such a take is repeated at the same tempo with the timing corrected by half a 1/16; the correction is kept, for later sessions too.

## 0.7.0 — 2026-12-23
Scaler Intelligence Engine: RMIM works inside a Scaler 3 that is already open and proves every change by reading it back.
* 31 new `scaler_*` operations; `scaler_compose` is a direct tool, the rest go through `rmim_call`. The five REAPER-based ones are unchanged.
* Writing: chords to the Main Track, alternatives to empty Sketch lanes, exact voices to User Tracks. Reading: Scaler's own MIDI export.
* Three harmony variants, three modulations (Seamless, Dark Cinematic, Abyssal), ten voice-leading modes, species/free/imitative counterpoint, scores with reasons.
* Versions, conflict detection, rollback; `VERIFIED_IN_SCALER` only after a note-by-note comparison.
* DMPS mode `/scaler`; `scripts/install_scaler.ps1 -DryRun`, `scaler_doctor.ps1`, `rollback_scaler.ps1`.
* Verified with the standalone Scaler 3.4.0 and, for chords, exact voices and rollback, with the plug-in in Cubase 16 Pro: see `SCALER_REPORT_RU.md`.
* Fixed: Roman numerals in whole-tone, chromatic and other scales without seven degrees.

## 0.6.0 — 2026-12-23
RMIM refines the project that is open in Cubase: no REAPER, no export or import by hand.
* `cubase_live_open`: reads notes, controllers, tempo and markers of the open project; the next call takes over edits made in Cubase.
* `cubase_live_apply`: without `confirm=true` only the plan (tracks, bars, seconds). Then Cubase records the new bars, RMIM puts them in place,
  reads the project back and compares every track. The previous part stays as a track version; a mismatch is undone.
* `cubase_live_status`: tracks, mute/solo/record state, tempo and position. Reads only.
* Uses the NeoCP bridge installed with MusicAI (`cubase_bridge_python` in `config/rmim.json` for another place).
* Found on the way, in the bridge: its default NRPN commands sometimes reach another track (a start of recording muted a track or moved the
  selection) and `command()` fires twice. RMIM uses only its SysEx commands. The MusicAI tools still use the old way.

## 0.5.0 — 2026-12-23
Refining projects that live in Cubase. The `.cpr` is never read or written; the exchange goes through files Cubase exports and imports.
* `cubase_open_project`: MIDI file or DAWproject from Cubase -> RMIM project with tracks, tempo, meter, sections (markers or a given list),
  estimated roles, scales and chords. The original is remembered in `workspace/cubase/<project id>/state.json`.
* `midi_read_track`, `midi_write_track`: read and replace notes of a track in a section or beat range, or create a track. Until now
  generated notes could not be put into the project directly.
* `cubase_list_changes`, `cubase_export_changes`: only the changed and new tracks, as `Lead (RMIM 1)`, without tempo and markers, with
  steps in Russian and the changed bars. `cubase_revert_track` restores the original part.
* `cubase_update_project`: merges later edits made in Cubase track by track; a track changed on both sides is reported as a conflict.
* `composition_develop_block` keeps imported parts, and leaves the harmony alone when nothing was generated.
* MIDI files with Cyrillic names in the Windows code page are read correctly.
* Imported parts that use several MIDI channels keep them.
* `backup.ps1` (and so `update.ps1`) works while RMIM servers are running; it stopped at the open `rmim_server.log`.

## 0.4.8 — 2026-12-23
Audit release. Every fix has a test that fails on 0.4.7; full list with causes: `docs/AUDIT_2026-12-23.md`.

REAPER
* Melodic tracks go out on MIDI channel 1, drums keep theirs, so Falcon and Omnisphere sound (`midi/channels.py`).
* `project_push_to_reaper(new_tab=False)` updates the tracks of the previous push instead of adding copies. The user's names, colours,
  mix, FX and own items stay. Clips edited in REAPER stop the push (`USER_EDITED`) unless `overwrite_edited=true`; `expected_rpp`
  guards against the wrong tab.
* A push is all or nothing; undo also restores replaced clips, tempo, regions and arranger data, and says when the tab is wrong.
* New `audibility` report after a push and new operation `verify_tracks_audible(render=true)`.
* `audio_render` of a track now renders that track. It rendered the whole mix before: repeat timbre profiles, mix analyses and stems
  made from files named `…_Master.wav`.
* Program changes and aftertouch reach REAPER. `save_project_as` gives the tab its file name.
* Only third-party VST3 can be loaded; Rea*, JSFX and VST2 are refused. The installer no longer copies ScaleMapper. The live scale lock
  operations stay but answer `blocked` and name the offline alternative.

Cubase export
* Section files contain their own section; names in any language; equal names no longer overwrite each other; CC-only tracks are written.
* Cutting at parts keeps held notes, pedal, controllers, programs and aftertouch correct in every part.
* Scale names as stored in Cubase 16 (`Myxolydian`); modes and chords without an exact scale are listed for a manual check.
* The chords track keeps chords held across parts and the user's clips; muting it in Cubase is an explicit manual step.
* Verification compares section files too; incremental exports get a new folder; an unknown region is an error.

Transactions, project
* A failed step closes the transaction and undoes earlier steps. In-place changes require a snapshot.
* `palette_write` is all or nothing. `composition_develop_block` updates project harmony and scales and accepts intensity 0.
* Path guard compares folders, not string prefixes.

Installation
* Reinstalling keeps `config/rmim.json`. VS Code: `.vscode/mcp.json`, `install.ps1 -RegisterVSCode`.
* pip, git and test failures are reported. Backups copy the database through SQLite and can be written elsewhere.
* `uninstall.ps1` backs up outside the folder and moves the workspace instead of deleting it.

## 0.4.0 – 0.4.7 — 2026-12
Not recorded at the time. From the code and tests: DMPS palette workflow (`palette_probe`, `palette_status`, `palette_write`),
`production_capture`, guitar engine (GIE) with calibration, slides and re-picking, EZdrummer 3 scan, probe and grooves.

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
