# CHANGELOG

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
