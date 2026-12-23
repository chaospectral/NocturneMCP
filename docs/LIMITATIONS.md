# LIMITATIONS (honest list)

1. **Cubase:** no .cpr is generated (format undocumented). DAWproject output is XSD-valid but its Cubase 16 import is not
   yet verified on this machine; forum reports show Cubase drops CC64 and plain MIDI tracks in DAWproject — RMIM writes
   instrument tracks and keeps SMF as the reference path. Chord Track, Arranger Track, Expression Maps and plugin
   automation require manual steps (exact checklist generated). No GUI automation of Cubase is performed.
2. **Plugin internals:** only parameters a plugin publishes are reachable. Falcon (program tree), Omnisphere (patch browser,
   unmapped automation), HALion zone editing and Scaler's internal chord logic are not controllable from the host.
   (An open Scaler window can be worked with since 0.7.0, with its own limits: `SCALER_REPORT_RU.md`.)
   Padshop/Arturia factory presets are not enumerated by REAPER; RMIM searches `.vstpreset` files.
3. **Presets:** a REAPER FX chunk is REAPER-only and is labelled as such. A `.vstpreset` is copied only if one exists.
4. **Audio key/chord recognition** from mixed audio is a hint (overtones bias chroma); tempo of ambient material has
   half/double ambiguity. All estimates carry confidences.
5. **Atomicity:** a push restores the previous content when it fails or is undone, but only in the project tab it went to.
   `arranger_edit_reaper` has no automatic undo: restore the snapshot. Elsewhere RMIM uses compensations + `.rpp` snapshots and
   reports irreversible steps (e.g. render settings are restored but not undoable).
6. **Randomly modulated synths** render differently each time; timbre profiles should be built from several renders
   for such patches (call `sound_design_analyze_timbre` repeatedly; variance is visible in the profiles).
7. **Live scale lock, White Keys and input quantize are blocked:** they need a JSFX, and RMIM uses third-party VST3 only. Record
   chromatic, then use `midi_map_to_mode` and `midi_quantize` (non-destructive, new item).
8. **Hardware MIDI keyboard** paths are implemented (REAPER input) but were tested only with synthetic MIDI.
9. **EZdrummer 3 is not installed**; drum maps for Groove Agent kits must be discovered (`rhythm_analyze_drum_mapping`).
10. **ChatGPT** cannot reach a localhost stdio server; it needs an officially supported remote MCP connector, i.e. an
    HTTPS endpoint you expose deliberately (not provided by default; HTTP mode binds to 127.0.0.1 only).
11. The Python side has been tested in Linux (both MCP SDK major versions) and drives the real REAPER through the file
    bridge; its first run **on Windows** happens when you run `install.ps1`.
12. The three test projects of session 1 still contain ReaSynth placeholders; assign your instruments before judging the sound.
13. **Silent tracks:** the check after a push is static. Only `verify_tracks_audible(render=true)` proves sound, e.g. an instrument
    without a loaded patch. Falcon and Omnisphere parts set to other channels must be changed in the plugin.
14. **Repeated push** recognises tracks by the id RMIM stores in the project. Clips written before 0.4.8 have no fingerprint, so the
    first repeated push over them asks for `overwrite_edited=true`.
15. **Cubase scales:** Cubase does not document the notes of Pentatonic, Hungarian, Oriental, Arabian and similar scales. RMIM names the
    nearest known scale and lists the notes to check. MIDI files cannot store mute: mute the chords track by hand.
16. Some plugins ignore some parameters set by the host (Padshop: Master Volume, reverb times); RMIM reports `PARTIALLY_VERIFIED`.
17. **Refining Cubase projects:** only notes, controllers, pitch bend, programs and aftertouch travel (from DAWproject: notes and
    controllers). Audio, automation, plugin settings, the Chord Track, the Arranger Track and expression maps stay in Cubase.
    A renamed track counts as new. `cubase_update_project` does not take over colours, volume, pan or section markers. The import of the
    changes is manual. The readers were tested with files made by the tests and by RMIM; MIDI files written by
    Cubase 16.0.5 are read (0.6.0); no DAWproject from Cubase was available.
18. **Project open in Cubase (0.6.0):** writing takes real time, about 80 s per range plus its length. New tracks must be added by the user (the dialog
    cannot be confirmed). Muted tracks cannot be read or written. Notes may start up to 2 ticks (of 480) late; recorded controllers are smoothed
    (a jump such as a sustain pedal may be reported as a deviation). Tempo changes are not written. Project duration must leave room for about
    twice the music. Not tested: projects with audio, automation that follows events, meter changes, folders, more than 11 tracks.
    After an undone write an unused track version can remain. MusicAI must not be connected at the same time.
