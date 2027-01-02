# MCP_TOOLS — Nocturne operations

Total operations: **249**, direct tools: **77 + 3 discovery tools**. Off by default: **38 operations of Scaler** (`scaler_enabled` in `config/nocturne.json`).


## arrangement

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `arrangement_analyze` |  |  | Dramaturgy analysis: intensity curve, entries/exits, climax position, contrast, verbatim repetition. |
| `arrangement_compare_variants` |  |  | Compare stored arrangement/harmony variants of the project. |
| `arrangement_create` | ✔ |  | Create a full arrangement (form A/B/C/D…, intensity curve, instrument entries/exits, transitions) — alias of composition_generate with an explicit section plan. |
| `arrangement_develop_section` |  |  | Develop one section (new seed / intensity / mode), keeping user-edited parts. |
| `arrangement_orchestrate` |  |  | Show orchestration per section (which roles play, registers, densities) and role thresholds. |
| `arrangement_suggest_improvements` |  |  | Concrete improvement suggestions for the arrangement. |

## audio

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `audio_analyze` | ✔ |  | Full measurement of an audio file (loudness, true peak, dynamics, spectrum, MFCC, chroma, HPSS, onsets, stereo, clipping, DC). |
| `audio_analyze_dynamics` |  |  | Dynamics: LUFS-I/short-term/momentary, LRA, RMS, peak, true peak, crest, dynamic range. |
| `audio_analyze_spectrum` |  |  | Spectral analysis only (centroid, roll-off, flatness, flux, bands, MFCC, chroma). |
| `audio_analyze_stereo` |  |  | Stereo: correlation, balance, side/mid, mono compatibility. |
| `audio_compare` |  |  | Compare two renders (before/after or A/B): loudness, peak, spectrum bands, MFCC timbre distance, correlation. |
| `audio_detect_masking` |  |  | Spectral masking between two renders (per band overlap and dominance). |
| `audio_encode_mp3` |  |  | Make an MP3 of an exported WAV for listening elsewhere; the file is read back. |
| `sound_check_attacks` |  |  | How hard are the notes struck? On the exported audio of ONE track: by how many dB the sound falls before each note, how fast it rises after it, whether the line is legato. Tells apart a short attack of the instrument from a voice that starts anew with every note. The notes: plan_id of mpe_melody, notes (beats, 0 = bar 1) or a track of the project. from_bar = the bar where the export begins. Reads files only. |
| `sound_check_entries` |  |  | Do the entries of a voice cut in or grow in? On the exported audio of ONE track: by how many dB every entry rises within 0.1 s and when it is heard. With other_audio_path (the voice it alternates with) also the hole where the voices change. Entries: plan_id of melody_dialogue with voice, or starts in beats (0 = bar 1). from_bar = the bar where the export begins; constant tempo. Reads files only. |
| `sound_check_phrase_ends` |  |  | Are the ends of phrases torn off? On the exported audio of ONE track: by how many dB the sound falls within 0.35 s after every last note before a rest. The notes: notes (beats, 0 = bar 1), midi_path (a MIDI export of Cubase, track = its name there) or a track of the project. rest = shortest rest in beats that counts; from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes. Reads files only. |
| `sound_check_resonance` |  |  | Does an instrument ring on a fixed frequency whatever note it plays? Compares the partials of many notes on the exported audio of ONE track, leaving out those that other sounding notes share. Finds filter resonance, comb filters and humps beside an EQ cut. The notes as in sound_check_attacks; at least four of .75 s and more, on different pitches. Reads files only. |

## automation

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `automation_bind` |  | reads | Bind a planned lane (e.g. filter_cutoff) to a parameter that the plug-in in Cubase really has. cubase_track and slot: where the plug-in is. |
| `automation_create` | ✔ |  | Create an automation lane in the IR (volume, pan, plugin param) with musical curve shapes (linear, s-curve, exponential, LFO, tempo-synced, slow evolution). |
| `automation_generate_evolution` |  |  | Slow evolving modulation across a block for a track (macro/filter/width). |
| `automation_generate_transition` |  |  | Transition automation between two blocks (filter/reverb/volume). |
| `automation_steps` |  |  | The planned automation of a track as a table to draw in Cubase: lane, bar, beat, value in percent, shape of the curve. Nocturne does not write automation into Cubase. |

## bassline

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `bassline_generate` | ✔ |  | Bass part from chords (pedal, root, root_fifth, ostinato, arpeggiated, berlin_sequence, synthwave, modal_walk, drone). |

## composition

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `composition_analyze` |  |  | Analyse material (notes or current block): modes with confidence, phrases, motifs, contour. |
| `composition_choose` |  |  | Make a draft of composition_explore the current project. |
| `composition_create_block` |  |  | Create a CompositionBlock (section/phrase/motif) with tonal centre, mode, function and intensity. |
| `composition_develop_block` | ✔ |  | Regenerate the generated (unlocked) parts of a block with a new seed / intensity / mode; user parts are kept. |
| `composition_explore` | ✔ |  | Several drafts that are unlike each other and unlike older pieces: many are composed, those farthest apart in harmony, form, melody and scoring are kept. boldness 0..1 = how far from the usual form of the style. Each comes with form, scales, chords and a MIDI file to listen to; nothing becomes a project until composition_choose. Leave out root, mode, tempo, roles and sections where the user has no wish: they are varied then, away from the keys of the latest pieces. |
| `composition_generate` | ✔ |  | Compose a complete multi-section piece (harmony, melody, counterpoint, bass, rhythm, transitions, modulations, automation) into the IR. Without seed every call gives another piece; the seed used is returned. boldness 0..1 = how far form, lengths, entries, centres, harmonic rhythm, bass and drone leave the usual form of the style (0 = always that form). avoid_old_harmony: chord turns of older pieces are avoided, and the answer names what still repeats. Without root or mode they are thrown too, away from the keys of the latest pieces. For a choice of several use composition_explore. |
| `composition_generate_variants` |  |  | Generate and store alternative versions (harmony / melody) of a block as A/B variants in project memory. |
| `composition_import_melody` | ✔ |  | Import a melody (notes or a .mid file) into a block; analyses modes with confidence when none is given. |
| `composition_rate` |  |  | Keep what the user thinks of a piece or draft: rating 1..5 and why, in his words. The current project, or variant_id of a draft. composition_explore then stays away from what is like the disliked ones; it does not copy the liked ones. Only after the user has listened and said it. |
| `composition_switch_variant` |  |  | Activate a stored variant (harmony/melody) in the IR; the original is preserved. |
| `composition_taste` |  |  | What the user liked and disliked so far: judged pieces with his reasons, and what the liked and the disliked have in common. A few judgements are no taste: the count is given. |
| `composition_validate` |  |  | Validate musical quality: ranges, counterpoint metrics, voice-leading, dissonance per block. |

## counterpoint

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `counterpoint_check` |  |  | Check two lines: motion types, parallels, crossings, strong-beat dissonance, rhythmic independence. |
| `counterpoint_generate` | ✔ |  | Generate counterpoint variants (roles: atmospheric_slow, active, ostinato, pedal, imitation, canon, rhythmic_independent). |
| `counterpoint_generate_timbre_aware` | ✔ |  | Timbre-aware counterpoint: uses stored TimbreProfiles of the melody and counter instruments (attack, release, spectral overlap). |

## cubase

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `cubase_archive_compare` |  |  | Compare two track archives, track by track: notes and automation points. Proves that an imported copy arrived (before = the written file, after = a new export from Cubase), or shows what changed between two versions of a project. tracks = {name before: name after} for renamed ones. Reads files only. |
| `cubase_archive_read` |  |  | Read a track archive that Cubase wrote (File > Export > Selected Tracks, .xml): tracks, plug-ins, notes of MIDI parts and patterns, every automation curve with its points (also written as CSV). Shows leftover points, places where a curve jumps, and curves that the bridge cannot see. track = details of one track. Reads files only. |
| `cubase_archive_write` |  |  | Write curves, patterns or notes into a COPY of a track archive that Cubase wrote; importing it saves drawing automation and patterns by mouse. curves = [{track, lane: volume | pan | send 1, or tag and device from cubase_archive_read, points: [{bar, db | value}], whole (default true; false keeps points outside the given bars)}]; patterns = {track: plan_id of cubase_pattern_plan}; notes = {track: MIDI file}. The changed tracks get new names (suffix). The copy is read back and compared; every other track stays as it was. Cubase is not touched: PLAN_ONLY. |
| `cubase_capture_mixer` |  | reads | Note down instruments, inserts and faders of the open Cubase project in the project memory; cubase_export_project puts them into its package. |
| `cubase_check_before_export` |  | reads | Before an export from Cubase: forgotten solo, mutes, armed tracks, cycle, running transport, names that occur twice (stems would get mixed up). mixer=true also looks at every track: empty instrument slot, fader above 0 dB or closed. Reads only. |
| `cubase_check_dependencies` |  |  | Run the Import Assistant checks (integrity, plugins, libraries) on an export folder. |
| `cubase_check_sounding` |  | changes | Which tracks really sound? Plays a passage of the open project and watches the meters of all tracks: silent ones that are not muted are named. With project_path (the .cpr that is open) Cubase also writes its MIDI file, and a track that is silent although it has notes here is told apart from one without a part. Finds a wrong MIDI channel, a missing sample library, a closed filter. Takes as long as the passage, once per 32 tracks; at most 64 bars. |
| `cubase_compare_projects` |  |  | Compare a MIDI file exported back from Cubase with the Nocturne project (note-exact per track name). |
| `cubase_export_arrangement` |  |  | Export arrangement maps (sections, markers, transitions, track structure). |
| `cubase_export_articulations` |  |  | Export articulation tables for Expression Maps. |
| `cubase_export_automation` |  |  | Export automation (JSON/CSV, CC only for confirmed mappings). |
| `cubase_export_changes` | ✔ |  | Hand the refined project back to Cubase: a MIDI file with only the changed and new tracks (named 'Lead (Nocturne 1)', no tempo or markers), to be imported into the open project next to the originals, plus step-by-step instructions. Nothing in Cubase is overwritten. |
| `cubase_export_harmony` |  |  | Export harmony (guide MIDI, chord/scale/modulation maps, Scaler blocks). |
| `cubase_export_incremental` |  |  | INCREMENTAL export against a previous manifest: only changed objects, new versions, diff report; never overwrites Cubase edits. |
| `cubase_export_midi` |  |  | Export only MIDI (COMPOSITION_ONLY). |
| `cubase_export_presets` |  |  | Export plugin descriptors/presets and timbre profiles (SOUND_DESIGN). |
| `cubase_export_project` | ✔ |  | Export the project as a package for a new Cubase 16 Pro project (default EDITABLE_PRODUCTION) and verify the package (EXPORT_VERIFIED). |
| `cubase_export_selected_regions` |  |  | SELECTED_REGIONS export (blocks by name). |
| `cubase_export_selected_tracks` |  |  | SELECTED_TRACKS export. |
| `cubase_export_stems` |  |  | Put audio exported from Cubase into a package (MIXING_STEMS): folder = one export with 'Multiple'. Files are matched to project tracks by name. |
| `cubase_export_tempo_map` |  |  | Tempo map as SMF conductor + JSON (ramps approximated with measured error). |
| `cubase_find_commands` |  | reads | Search the key commands of Cubase that the bridge can send: words out of category and name (English, as in Edit > Key Commands). allowed=false: Nocturne does not send it. |
| `cubase_generate_import_report` |  |  | Regenerate the human-readable import report for an export folder. |
| `cubase_list_changes` |  |  | What differs from the last file received from Cubase: changed and new tracks with bar numbers. |
| `cubase_live_apply` | ✔ |  | Write the changed tracks into the project OPEN in Cubase. Without confirm=true only the plan: tracks, bars, seconds. Show it to the user and get a yes first. Cubase records the new bars in real time (hands off meanwhile), the previous part stays as a track version, every note is read back and compared, a mismatch is undone. New tracks must be added in Cubase by the user first (same name). The .cpr is not saved. |
| `cubase_live_open` | ✔ |  | Work on the project that is OPEN in Cubase, no manual export: reads its notes, controllers, tempo and markers. project_path is the .cpr file (tells the folder; the file itself is not touched). The first call makes a Nocturne project, later calls take over what was edited in Cubase. Then edit with midi_read_track / midi_write_track or generators and write back with cubase_live_apply. Muted tracks are not readable. |
| `cubase_live_status` |  |  | Is Cubase reachable, and what is in the project open right now: tracks with mute/solo/record state, tempo, position. Reads only. |
| `cubase_open_project` | ✔ |  | Open a Cubase project for refinement: reads a MIDI file or DAWproject exported from Cubase (.cpr cannot be read), makes a Nocturne project of it (tracks, tempo, sections from markers, detected scales and chords) and remembers the original. Sections can be given: [{name, bar, bars}]. Then edit with midi_read_track / midi_write_track or any generator, and return the result with cubase_export_changes. |
| `cubase_pattern_bass` |  |  | Compose a bass under voices that are already there, and plan it as patterns for the Melodic Pattern Sequencer. Per chord one low tone that makes no second, seventh or tritone with drone, melody, counterpoints and sequence and no muddy third with other low notes. grooves = {part or bars: hold | half | pulse | drive}: a part by letter or name, bars as '13-16' (they win); what is left out stays silent. export_id = an earlier export of Scaler; under = plan_ids of other patterns (e.g. the sequence) to respect. 4/4, 4-bar thinking. PLAN_ONLY. |
| `cubase_pattern_check` |  |  | Prove that the patterns of a plan are placed in the project OPEN in Cubase: Cubase writes its own MIDI file, every pattern is compared note by note (pitch, start, length, velocity). Tells apart a missing pattern, a transposition by the root note and notes moved by a wrong scale. Reads only; the track must not be muted. project_path = the .cpr file. |
| `cubase_pattern_enter` |  |  | Play the notes of one planned pattern into the Pattern Editor that is OPEN in Cubase, step by step over MIDI. Before it by hand: the empty pattern with the planned number of steps, resolution, root and scale is on screen, Step Input and 'Record Note On Velocity' are on, the cursor is on the first step to fill. Without confirm only what would be sent. The bridge cannot see the editor: look at it, then place the pattern and prove it with cubase_pattern_check. |
| `cubase_pattern_plan` |  |  | Plan a one-voice part (sequence, bass, arpeggio) as pattern events for Cubase's Melodic Pattern Sequencer: one pattern per chord, cut at the Arranger parts, with steps, resolution, velocities, gates, ties, and root and scale from the Chord Track. Notes: given (beats, 0 = bar 1) or a MIDI file. Chords, parts and scales: from an earlier export of Scaler (export_id), or chords = [{bar, bars, chord}], parts = [{name, from_bar, to_bar}], scales = [{from_bar, to_bar, root, scale}]. octave moves the whole part. Cubase is not touched: PLAN_ONLY. |
| `cubase_pattern_sound` |  |  | Measure what the instrument makes of a planned part, on the exported audio of this ONE track (Cubase: Export Audio Mixdown, Multiple): in which octave it really sounds compared with the written notes, how much energy lies below 60 Hz and above 250 Hz (boomy or clear), how far long notes fade. Notes and meters show none of this. from_bar = the bar where the export begins; constant tempo. Reads files only. |
| `cubase_plan_export` |  |  | Plan an export (what goes into the package for a mode). |
| `cubase_play` |  | changes | Play in the open Cubase project, so that the user can listen: from from_bar, or a section of the Nocturne project by name. With loop=true the range up to to_bar repeats (the locators are set). Not while Cubase records. |
| `cubase_prepare_import` |  |  | Prepare import (= dependency check + checklist). |
| `cubase_restore_project` |  |  | Restore in Cubase: returns the ordered checklist; fully automatic restoration is not available (no verified Cubase API path). |
| `cubase_revert_track` |  |  | Put a track back to the version last received from Cubase. |
| `cubase_scan_capabilities` | ✔ |  | What Nocturne can and cannot do with Cubase 16 (each with its proof). |
| `cubase_send_command` |  | changes | Send one key command to the open Cubase project, by exact category and name from cubase_find_commands, for example Edit / Undo or File / Save New Version. It acts on what is selected in Cubase and may open a window. Commands that delete, close, record, import or render are refused. Without confirm only the plan. Cubase does not say what a command did: look, or read the project again. |
| `cubase_stop` |  | changes | Stop playback in the open Cubase project. A recording is not touched. |
| `cubase_tempo_track` |  |  | Make a tempo that speeds up or slows down: a file for Cubase's File > Import > Tempo Track (.smt, one step per beat) and the time of every bar. points = [{bar, bpm, jump}], straight between them, jump = true: at once (tempo_in_steps plans a stair). 4/4. Pass the same points as tempo to the mixing checks, or they cut the audio at wrong places. Cubase is not touched: PLAN_ONLY. |
| `cubase_update_project` | ✔ |  | Take over edits made in Cubase: reads a new export (.mid or .dawproject) of the current project and merges it track by track. A track changed on both sides is a conflict: on_conflict=report keeps Nocturne's version and lists it, cubase takes Cubase's, nocturne keeps Nocturne's. |
| `cubase_verify_export` |  |  | Re-verify an export package (checksums, MIDI round-trip, tempo/meter/markers, DAWproject XSD, stems). |
| `mpe_check` |  |  | Prove that an MPE part of mpe_melody is in the project OPEN in Cubase: Cubase writes its own MIDI file, held notes and the sounding pitch (note plus bend) of every written note are compared. Reads only; the track must not be muted. project_path = the .cpr file. |
| `mpe_melody` |  |  | Write a melody for an MPE instrument (Falcon, Pigments, Equator...) as a MIDI file with bend, pressure and CC 74 per note. style=legato (default): one held note per phrase, the pitch glides from note to note, so only the start of a phrase is struck; separate: every note on its own. notes = [{pitch, start, duration, peak?, brightness?, vibrato? (cents), voice?, phrase?}] in beats, 0 = bar 1; one line per `voice`. phrase=true marks the first note of a phrase; without marks phrases end at rests and after longest_phrase beats. Constant tempo (default: the project). Cubase is not touched: PLAN_ONLY. |
| `tempo_in_steps` |  |  | Plan a tempo that rises in STEPS that follow the arrangement: faster, about hold_s seconds on that tempo, faster again. bars = [bar] where sections, phrases or instruments begin and the tempo may change, the last one = the bar behind the end; the first rise is reached at the first of them. Takes those bars whose distance fits hold_s best, equal ratios between the steps; every rise happens in the ramp_bars before its bar (0 = at once). after_bpm = tempo behind the end. Returns stages with seconds and the points for cubase_tempo_track. PLAN_ONLY. |

## drums

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `ezdrummer_midi` | ✔ |  | Make an editable MIDI file: a test of single hits (kind=test, for ezdrummer_probe) or a groove. The default notes are General MIDI guesses. bpm = tempo of the Cubase project. Nothing changes in Cubase. |
| `ezdrummer_probe` | ✔ |  | Measure the exported audio of an ezdrummer_midi test and bind the kit to the role rhythm of the current project. Needs the confirmed kit name and the source of the note names. notes = corrected names after listening (the same keys as in the test). |
| `ezdrummer_scan` | ✔ | reads | Is EZdrummer installed in Cubase? Searches its plug-in list. Never loads or assumes a kit. |

## guitar

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `gie_analyze_wav` |  |  | Peak, level, clipping and first onset of a PCM WAV in workspace/gie. |
| `gie_capabilities` | ✔ |  | Guitar engine (GIE): genres, tunings, known instruments, what it needs. It writes playable riffs, counterpoint, tapping solos and drums as MIDI. |
| `gie_generate` | ✔ |  | Generate a guitar package: MIDI per track, with key switches and as clean MIDI for a Cubase Expression Map, tables of the articulations. Paths under workspace/gie. Preview unless confirmed. bpm in the config = tempo of the Cubase project. Next: gie_to_project. |
| `gie_measure_articulations` |  |  | Measure the exported audio of gie_test_articulations: does each articulation sound, on which pitch, how long and how bright, and does it differ from 'picked'? A switch that changes nothing is reported. A difference proves the switch does something, not that the name is right: listen. |
| `gie_studio_maps` | ✔ |  | Key switch maps of Hydra and Odin II as observed in their windows. They count as unproved until gie_measure_articulations was run on the exported audio. |
| `gie_test_articulations` |  |  | Make a MIDI test that plays every articulation of a guitar library on a few notes (instrument = hydra | odin2 | odin2_keys, or your own map {articulation: rule}). The user puts it on the track and exports the audio, gie_measure_articulations then shows which switches really do something. bpm = tempo of the Cubase project. |
| `gie_to_project` | ✔ |  | Put the tracks of a guitar package into the current project from at_bar on. route=keyswitches: MIDI with key switches and controllers; route=expression_map: clean MIDI, the articulations are set in the Key Editor from the tables (never both on one track, or switches come twice). tracks = {package track: project track} (default: guitars and drums, same names). Existing notes there stop it unless replace=true. Then cubase_live_apply writes them into the project open in Cubase and compares every note. |
| `gie_verify_package` | ✔ |  | Check the files of a guitar package against their hashes. Says nothing about playback. |
| `guitar_process_audio` |  |  | Send a dry guitar recording (DI, exported from Cubase) through amp, cabinet, EQ and chorus into a new WAV. tone = clean | crunch | high_gain, changes = single values, stages = part of [amp, cab, eq, chorus]. The source file stays. |
| `guitar_render` |  |  | Render a guitar part to audio without a plug-in, as a sketch: plucked strings, then amp, cabinet, EQ and chorus. Source: a track of the current project, or package_dir (all guitar tracks of a package, with palm mutes and harmonics). tone = clean | crunch | high_gain, changes = single values. Writes dry and processed WAV files from bar 1 for an audio track in Cubase. |
| `guitar_tone_plan` |  |  | How to build the guitar sound with inserts in Cubase: amp, cabinet, EQ, chorus, room with starting values. search=true also lists matching plug-ins installed in Cubase, third party first. Load and set them with plugin_load and plugin_set_parameters. |

## harmony

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `harmony_analyze` |  |  | Identify chords in polyphonic notes (per onset window) with roman numerals and functions. |
| `harmony_analyze_voice_leading` |  |  | Voice-leading analysis of voicings (parallels, crossings, leaps, motion, common tones). |
| `harmony_check_repetition` | ✔ |  | Does this harmony repeat an older piece? Per section the longest chain of chords that an older piece has too, in whatever key, with its title. chords = symbols in order; default: the current project. |
| `harmony_detect_scale` | ✔ |  | Detect scale/mode candidates with confidence (metric accents, durations, phrase endings). |
| `harmony_generate_modulation` | ✔ |  | Plan a modulation (pivot, common-tone pedal, modal degree substitution, chromatic voice-leading, mediant). |
| `harmony_generate_progression` | ✔ |  | Generate chord progressions (several variants) for a mode/style/length. Without seed every call gives others; surprise 0..1 leads away from the usual path; turns of older pieces are avoided. |
| `harmony_harmonize_melody` | ✔ |  | Harmonise a melody: ranked distinct variants with voicings, roman numerals, borrowed chords and melody-fit scores. |
| `harmony_history` |  |  | Older pieces that new harmony is compared with. ignore = titles that shall not count (sketches, versions of the song at work), use_again = titles that count again. |
| `harmony_learn` |  |  | Take the harmony of older pieces into the memory that new compositions stay away from: MIDI and DAWproject files, folders with them, or the memory.sqlite of another Nocturne or of its predecessor. Own Nocturne projects are known anyway. Files are only read. Needs whole songs or their chord tracks: a single voice has no chords and is listed as skipped. A .cpr cannot be read. |
| `harmony_register_mode` |  |  | Register a user-defined mode (any number of steps). |
| `harmony_suggest` |  |  | Suggest next chords after a progression in a mode/style. |

## mastering

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `mastering_analyze` | ✔ |  | Master analysis: loudness, LRA, true peak, tonal balance, stereo, clipping. |
| `mastering_check_platform` |  |  | What a streaming platform will do with this master: by how many dB it is turned, whether the true peak leaves room for lossy coding, what to change. platform = spotify, apple_music, tidal, amazon_music, deezer, soundcloud or all. Every figure says whether it comes from the platform or was only observed. Loudness is a playback level, not a goal: quiet, dynamic music may stay quiet. |

## melody

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `melody_develop_motif` | ✔ |  | Develop a motif: inversion, retrograde, augmentation, diminution, sequence, interval expand/contract, rhythmic transforms, extension, truncation, question-answer. |
| `melody_dialogue` |  |  | Split a melody of one voice between two instruments that talk to each other (question and answer), with legato inside a turn and crossfades at the joints. Notes (beats, 0 = bar 1) or a track of the project. turns = [{start (beat of its first note), voice: question | answer}]; without them a turn ends at a rest or after longest_turn beats, and the voices alternate: show the turns, the meaning is for the user. crossfade = beats that the entering voice starts earlier while the other one still fades; soften = which voices do so. against = tracks of the project to look for semitone rubs. Writes a MIDI file; Cubase is not touched: PLAN_ONLY. |
| `melody_generate` | ✔ |  | Generate a phrase-planned motivic melody (seeded, register/chord/timbre aware). |
| `melody_generate_variation` |  |  | Variations of a melody: alternative endings + a set of developments for comparison. |

## memory

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `memory_context` |  |  | Full musical context of the current project for a newly connected client. |
| `memory_recall` | ✔ |  | Recall project memory (by kind/key); include_history shows superseded decisions. |
| `memory_remember` |  |  | Store a project fact/decision (concept, motif, decision with reason, rejected option…). Secrets are refused. |

## midi

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `midi_analyze` |  |  | Analyse MIDI (notes or .mid file): modes, phrases, motifs, chords. |
| `midi_edit` |  |  | Edit notes: transpose, diatonic shift, velocity scale/offset, length scale, legato. |
| `midi_export` |  |  | Export the current project (or selected tracks) as SMF type 1. |
| `midi_map_to_mode` |  |  | Map notes into a mode (white-keys mapping / scale lock) offline, after recording. |
| `midi_quantize` | ✔ |  | Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize). With track instead of notes: the notes of a project track; write=true puts the result back there (a backup is kept). |
| `midi_read_track` | ✔ |  | Read the notes of a project track (times in project beats, 0 = bar 1), for a section or a beat range. |
| `midi_write_track` | ✔ |  | Write notes into a project track. mode=replace swaps the notes that start in the range (section, or start/end beats, or the whole track), merge adds to them; controllers stay. relative=true: note times count from the start of the range (output of the generators). create=true makes a new track with the given role. A backup of the project is written first. |

## mixing

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `cubase_set_switches` |  | changes | Mute, solo and record state of tracks in the open Cubase project: changes = [{track, mute?, solo?, rec?}], read back. Without confirm only the plan. |
| `mixing_analyze` | ✔ |  | Analyse rendered stems: loudness per role, spectrum, stereo, pairwise masking. |
| `mixing_apply` |  | changes | Move faders in the open Cubase project and read them back: moves = [{track, db}] (level) or [{track, by_db}] (change). Not while it plays. Without confirm only the plan. A fader with volume automation is moved back by Cubase on playback. |
| `mixing_check_drive` |  |  | Does the effect chain of a group (an Instrument Stack, a bus) distort? Compares its exported output with the exported tracks that feed it and measures per band the part that no level and no EQ explains: saturation and overload, also when no meter is near 0 dB. Finds the section where rising automation drives a saturator while the output does not get louder. group and inputs = track names of one export with 'Multiple'; sections as in mixing_check_stems; before = an earlier export (before_tempo when its tempo was another one): cleaner or dirtier. Reads files only. |
| `mixing_check_levels` |  |  | Level of the tracks bar by bar in one export: jumps from bar to bar, and with expect = fade_out or rise every bar that goes the other way and the tracks behind it. Finds points of automation that were left behind when a section was prolonged. from_bar..to_bar = what to look at; export_from_bar = the bar where the export begins; tempo = [{bar, bpm}] when it changes; phrase = bars taken together, 4 or 8 for a rise over many bars. Reads files only. |
| `mixing_check_movement` |  |  | Does a pad or drone really move while a chord is held? Measures on the exported audio of ONE track how far its spectrum travels inside each span (0 = stands still). spans = [{from_bar, to_bar}] of held chords; default: the chords of the current project. |
| `mixing_check_overload` | ✔ |  | Look for overload in an export of all tracks: peaks, flat tops, and per track how much noise lies between the partials (distortion inside a synthesizer shows there although every level is fine). before = an earlier export of the same bars: tells per track cleaner, dirtier or same. Drums, choirs and grains are noisy by nature: compare, or export the layers of the instrument one by one. Reads files only. |
| `mixing_check_stems` | ✔ |  | Check an export of all tracks from Cubase: tracks that cancel each other in the lows (30-130 Hz), stereo per band, silent tracks, loudness and dynamics of the main output per section (squashed or alive), silences and clicks. folder = one export with 'Multiple' (WAV); from_bar = the bar where it begins; sections = [{name, from_bar, to_bar}], default: those of the current project; tempo = [{bar, bpm}] when it changes. Reads files only. |
| `mixing_compare` |  |  | Compare two mix renders (before/after). |
| `mixing_compare_exports` | ✔ |  | What did a change of the mix do? Two exports of all tracks, before and after, section by section: level, peak, crest, bands, and each track against the mix. Finds what an average hides: a compressor that lifts the quiet bars more than the loud ones (intro rises and fades get flat), a voice that sinks behind a heavier pad, flat tops. folder = new export, before = old one; from_bar, before_from_bar = the bars where they begin; sections as in mixing_check_stems; tempo = [{bar, bpm}] when it changes; before_tempo = that of the old export when it was another one. Reads files only. |
| `mixing_create_plan` |  |  | Mix plan: gain staging by role, EQ cuts where masking is measured, phase checks (style-aware, no generic presets). |

## palette

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `palette_status` | ✔ |  | Are the measured sounds of all roles still valid, and which of them fill the same range? Overlap is a hint to listen, not a verdict. check_cubase=true also compares the plug-in settings in Cubase with those at the measurement. |

## plugin

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `plugin_get_parameters` |  | reads | Real parameters of a loaded plug-in in Cubase: index, name, normalized value, what is displayed. slot 0 = instrument, 1.. = inserts; text filters names. Some plug-ins (Acustica Audio) show them only after their window was opened once. |
| `plugin_list_presets` |  |  | List .vstpreset files on disk for a plug-in, ranked by the words of a timbre kind when one is given. Loading one is a click in the header of the plug-in window. |
| `plugin_load` |  | changes | Load a plug-in into a slot of a track in the open Cubase project, by its exact name from plugin_scan. An occupied slot is left alone unless replace=true (its settings are lost then). Without confirm only what would be done. The project is not saved. |
| `plugin_restore_state` |  | changes | Put back parameter values saved by plugin_save_state or by plugin_set_parameters (undo_label), read back afterwards. Only values that differ are set. Without confirm only the list. |
| `plugin_save_state` |  | reads | Save the parameter values of a plug-in in Cubase under a label. This is a list of parameters, not a VST3 preset: samples and internal settings are not in it. |
| `plugin_scan` | ✔ | reads | Plug-ins installed in Cubase, from its own list: name, vendor, category, uid. query searches name, vendor and category (acustica also finds the vendor name Acqua); kind = instrument | effect. track: any track with such a slot (default: the selected one). Reads only. |
| `plugin_scan_capabilities` | ✔ | reads | Capability profile from a real scan in Cubase: which parameters look like cutoff, attack, release, macro..., .vstpreset files on disk, known limits of the plug-in. |
| `plugin_set_parameters` |  | changes | Set parameters of a plug-in in Cubase and read them back. values = [{index, normalized 0..1}] or [{index, display: '250 Hz'}]; index from plugin_get_parameters. plugin = its expected name, a guard against the wrong slot. The values before are saved under undo_label (plugin_restore_state). Without confirm only the plan. |
| `plugin_slots` | ✔ | reads | Instrument, inserts, fader, pan and mute of tracks in the open Cubase project. Slot 0 = instrument, 1.. = inserts. Selects the tracks one after another, changes nothing. |

## preset

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `preset_backup` |  |  | Back up the preset catalogue (sounds, ratings, measurements, use in projects) into one file that is read back and compared. Preset files and Cubase projects are not in it. A second copy goes to the backup folder named in the config. |
| `preset_backup_list` |  |  | Backups of the preset catalogue, newest first, each one checked, with what is in it. |
| `preset_index` |  |  | Take every .vstpreset file on disk into the preset catalogue, which all projects share: name, plug-in, bank, tags of the file. Looks in the VST3 preset folders (OneDrive too), in the preset folders of the config and in folders. Files are only read; ratings and measurements stay when it runs again. Factory sounds inside the browser of a plug-in or in .vstsound are not visible. |
| `preset_rate` |  |  | Keep the judgement of the user on a sound in the catalogue: rating 1..5, avoid, a note, own tags (they replace the former own tags), used_in = name of a project it sounds in (preset_use also keeps track and role). The sound: its id, or plugin and preset by name; a new name is taken in, so only names that the user gave or that were read in the plug-in. |
| `preset_release` |  |  | A preset no longer sounds in a project: close its record (it stays in the history), by track and slot, by role, or by id for all its places. mistake=true deletes a record that was wrong from the beginning. |
| `preset_restore` |  |  | Bring the preset catalogue back from a backup: file = a name from preset_backup_list, or a path. It replaces the present catalogue; projects and preset files are not touched. Without confirm only what would be lost and what comes back. The present state is backed up first. |
| `preset_search` | ✔ |  | Find sounds for a task in the preset catalogue. kind = a timbre kind of sound_design_create_plan; targets = own ranges of measured values, e.g. {"attack_s": [2, 10], "spectral_centroid_hz": [80, 700], "pitched": true}; text = words that all have to appear in name, plug-in, bank, tags or note; note_range = [lowest, highest] MIDI note of the part; not_used_in = projects whose sounds shall not come back. 'measured' is ranked by exported audio, 'by_name_only' is a guess from words: measure before praising. Sounds marked avoid are left out. |
| `preset_usage` |  |  | Which presets sound in which project. With project (or the current one): every track with its preset, what was there before, and sounds shared with other projects. all_projects=true: the projects, the most used presets, and those used in several projects. The id of a preset: every place of one preset. check_cubase=true compares with the open Cubase project: tracks without a record, another plug-in, changed settings. |
| `preset_use` |  |  | Record that a preset now sounds in a project: on a track (slot 0 = instrument, 1.. = inserts), or in a role if there is no track yet. The preset that was there before goes into the history. project: default the current one. The sound: its id, or plugin and preset by name. check_cubase=true also keeps the plug-in settings of the track in the open Cubase project, so that preset_usage can notice changes. Call it whenever the user has loaded or changed a sound; Nocturne cannot see the name of a preset in Cubase. |

## project

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `nocturne_version` | ✔ |  | Read running Nocturne code and installed distribution versions without contacting Cubase. |
| `project_analyze` | ✔ |  | Analyse the current project: form/dramaturgy, harmony, counterpoint quality, repetition. |
| `project_create` | ✔ |  | Create a new Nocturne project (notes, form, memory). Cubase is not touched. |
| `project_get_capabilities` | ✔ |  | What this installation can really do right now (verified vs. not). check_cubase=true also asks the open Cubase. |
| `project_get_state` | ✔ |  | Current project state: summary of the Nocturne project and, on request, what is open in Cubase right now. |
| `project_list` |  |  | List stored Nocturne projects. |
| `project_load` | ✔ |  | Load a stored project by id or title and make it current (memory context included). |
| `project_restore` |  |  | Restore the Nocturne project from a stored snapshot id. The present state is kept as a snapshot first. |
| `project_save` |  |  | Store the Nocturne project and its memory. The .cpr is saved by the user in Cubase (Ctrl+S). |
| `project_snapshot` |  |  | Snapshot of the Nocturne project (not of the .cpr); restore it with project_restore. |

## reference

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `reference_analyze` | ✔ |  | Analyse a reference: tempo, key/mode hypotheses, sections, dynamics, spectrum, space, tension (all with confidence). |
| `reference_analyze_structure` |  |  | Structure only: section boundaries and form labels with confidence. |
| `reference_compare_project` |  |  | Compare a project render with a reference (loudness, spectrum, stereo, dynamics). |
| `reference_extract_style_profile` | ✔ |  | Build a ReferenceStyleProfile from one or more references (principles only, never notes). |
| `reference_generate_composition_plan` |  |  | Turn a ReferenceStyleProfile into a composition plan (style blend, tempo, modes, section plan). |
| `reference_import` |  |  | Import a local reference file (audio/MIDI) into the workspace (links/streams: only with permitted local copies). |
| `sound_profile_add_piece` |  |  | Measure a finished piece and keep it in a sound profile. mix_path = the final WAV; stems_folder + roles = {role: [track names]} (pad, drone, bass, sequence, lead, drums, choir, brass...) add what every role does, its level against all roles together: so name every track that is heard, a group or its inner tracks but not both. facts = {tempo: number or [numbers], keys: [..], form, style_blend: {style: weight}, notes}. The same title again needs replace=true. Stores numbers only, no audio. 1-2 minutes with stems. |
| `sound_profile_compare` | ✔ |  | Does a mix sound like the album? Compares a WAV with a sound profile: loudness, dynamics, tone in seven regions, width; what lies outside the range of the finished pieces and the smallest step back. stems_folder + roles as in sound_profile_add_piece also compare the level of the roles. Nothing is stored. |
| `sound_profile_get` | ✔ |  | START A NEW PIECE OR ALBUM IN A KNOWN SOUND. What the finished pieces of a sound profile have in common: loudness, dynamics, tone, width, course, level and colour of every role, tempo, keys used so far, style blend for the composing operations, and the rules of the user (wanted, avoid, harmony, form, instruments, mix). Without subprofile over all albums of the profile. full=true adds every single piece. |
| `sound_profile_guide` |  |  | Write down the rules of a sound profile in the words of the user: guide = {wanted | avoid | harmony | form | instruments | mix: [sentences]}, about = one line. Adds to what is there; replace=true exchanges the named lists. |
| `sound_profile_list` |  |  | The stored sound profiles: profile (artist, series), sub-profiles (albums), the pieces in each. A profile keeps how the finished pieces of the user sound, for the next ones. |

## rhythm

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `rhythm_create_variation` |  |  | Variation of a drum part: density change, accent shift, ghost notes, humanize. |
| `rhythm_generate` | ✔ |  | Rhythm part (ritual, four_floor, halftime, cinematic, march, sequencer, polyrhythm, euclidean, sparse) with swing, humanize, ghost notes, fills. |
| `rhythm_generate_fill` |  |  | Fill-in for transitions. |
| `rhythm_generate_timbre_aware` |  |  | Rhythm using the stored drum TimbreProfile and the discovered drum map of the loaded kit (never assumes GM). |

## scaler (off by default)

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `scaler_analyze` |  |  | Analyse harmony and voices: tonal centres along the piece, chords with functions, tension, voice leading, independence. source = 'scaler' (read now) or a plan_id. |
| `scaler_apply_arrangement` |  |  | Write a plan into Scaler: harmony to the Main Track, each voice to its own User Track, then read back and compare every note. Without confirm it only shows what would happen. |
| `scaler_apply_modulation` |  |  | Write the chosen modulation into Scaler. Appended to the current harmony when it was planned with continue_from_scaler; replaces nothing without replace_existing. |
| `scaler_capabilities` |  |  | Scaler Capability Matrix: what was really proved, reading and writing apart, for the connected host. |
| `scaler_check_balance` |  |  | Listen: exports the audio of Scaler track by track and measures whether the melody and every other voice are heard, whether a sound only strikes or throbs, and whether the mix may clip. Suggests sounds or faders for scaler_set_sounds. Uses Solo and Mute for a moment and puts them back; about 13 seconds per track, Scaler's window stays in front. tracks = only these against the rest. Runs by itself after a verified write or change of sounds (check_sound=false skips it). |
| `scaler_check_in_cubase` |  |  | Prove that an export of scaler_export_to_cubase is in the project OPEN in Cubase: Cubase writes its own MIDI file, every voice is compared with its track note by note. Reads only. project_path = the .cpr file. Muted tracks and muted events are not readable. Chord Track and Arranger Track cannot be read by any interface of Cubase: look at them. |
| `scaler_clear_sketch` |  |  | Empty the Sketch lanes that SIE wrote and nobody changed since; every other lane stays. Lanes are not part of a version, so scaler_rollback leaves them alone. |
| `scaler_compose` | ✔ |  | Compose from a Russian or English prompt, or from a structured task: tonal map, harmony in 3 variants, modulations, independent voices, quality scores. Returns a plan; with confirm=true it is also written into the connected Scaler and verified by readback. timbre_profiles = measured TimbreProfiles by role; those of the open Nocturne project are used by themselves. |
| `scaler_connect` |  |  | Connect to an ALREADY OPEN Scaler 3 (plug-in window in Cubase 16, or standalone). Reads only. SCALER_FIRST works inside Scaler, SCALER_ASSISTED prepares and checks while the user acts, NOCTURNE_FIRST only plans. Cubase stays open. |
| `scaler_create_sketch` |  |  | Put alternatives into separate EMPTY Sketch lanes (8 chords each); Main Track and filled lanes are never touched. |
| `scaler_create_track` |  |  | Create one new User Track with exact notes (given, or one role of a plan). |
| `scaler_disconnect` |  |  | End the Scaler session. Scaler and Cubase stay open; versions, backups and plans are kept in the workspace. |
| `scaler_doctor` |  |  | Check everything the Scaler engine needs: Scaler, windows, MIDI port, UI Automation, interface scale, workspace. Changes nothing. |
| `scaler_edit_track` |  |  | Change a range of bars of a voice in Scaler and prove that all other bars stayed the same. operation: replace (with notes), transpose (semitones), delete, or rework (new independent, more expressive line). The new version becomes a new track; the old one is removed only if SIE made it or replace_original=true. |
| `scaler_export_midi` |  |  | Export MIDI: from Scaler itself, or of a plan (EXPORTED_MIDI_ONLY: that is not a change in Scaler). |
| `scaler_export_to_cubase` |  |  | Hand the piece over to Cubase as files: every voice as exact MIDI cut at the parts, the Main Track's repeated chords tied to held ones, a chord guide for the Chord Track, scales, and the parts for the Arranger Track. parts = [{name, from_bar, to_bar}] covering every bar; left out, they are suggested from the entries of the voices. track_names = {Scaler track: Cubase track} is needed for scaler_check_in_cubase. Cubase itself is not touched: EXPORTED_MIDI_ONLY. |
| `scaler_generate_bass` |  |  | Bass or drone under existing harmony. |
| `scaler_generate_counterpoint` |  |  | Independent counterpoint to a voice of the current material: free, imitation, canon, inversion, augmentation, diminution, or strict species 1-4. count=2 writes two complementary lines. |
| `scaler_generate_harmony` |  |  | Harmony only, in at least three variants (atmospheric smooth, dark expressive, experimental). |
| `scaler_generate_melody` |  |  | Main melody over existing harmony, developed from one motif. |
| `scaler_generate_motion` |  |  | Moving texture from the chords: moving choir or pad voices, arpeggio, ostinato. These are exact notes, not Scaler Motions. |
| `scaler_generate_sequence` |  |  | Berlin School sequence over existing harmony; second=true writes the complementary one in the gaps of the first. |
| `scaler_generate_variations` |  |  | Alternatives to existing harmony of the same length and scale: atmospheric, dark, experimental. |
| `scaler_get_state` |  |  | Read Scaler now: chords of the Main Track and the notes of every track, through Scaler's own MIDI export. Stored as a version. |
| `scaler_harmonize_melody` |  |  | Harmonise a melody (notes, or a voice read from Scaler) in several variants; the mode is found from the melody unless given. |
| `scaler_import_harmony` |  |  | Prepare harmony for Scaler: per-section chord MIDI (and melody) exported as plain MIDI blocks. |
| `scaler_midi_channels` |  |  | MIDI output channels of Scaler's tracks: each Cubase instrument track listens to one. Without arguments only reads them. channels = {track: 1..16}; without confirm only the plan. Every channel is set through the menu of exactly that track and read again. The Main Track can feed an instrument directly, then every later change of its chords is heard at once. |
| `scaler_plan_modulation` |  |  | Plan a modulation in three readings: seamless, dark_cinematic, abyssal. Gives common and changed degrees, distance, motion of every voice, tension, strength of the new centre. |
| `scaler_preview_modulation` |  |  | One variant of a planned modulation in full: chords, voicings, MIDI file. Nothing is written to Scaler. |
| `scaler_readback` |  |  | Read Scaler again and compare with a version or a plan. |
| `scaler_reharmonize` |  |  | New harmony for a range of bars (or all); the other bars stay exactly as they are and the voices connect smoothly. |
| `scaler_rollback` |  |  | Go back to an earlier version of Scaler's content and prove it by a new export. The current content is kept as a version too. session = an earlier session folder, after a restart of Nocturne. |
| `scaler_route_midi` |  |  | MIDI ports for writing exact voices into Scaler and what has to be set in Cubase or in the standalone. Changes nothing. |
| `scaler_set_sounds` |  |  | Sounds, volume and stereo position of Scaler's tracks. Without arguments: what is set now and which internal sounds exist. sounds = {track: internal sound}, volumes_db = {track: -96..12}, pans = {track: -100..100}. Without confirm only the plan. Notes are not touched; sounds are not part of a version, so 'before' in the answer is the way back. |
| `scaler_status` |  |  | Connection, open Scaler instances, known versions and plans. |
| `scaler_suggest_chords` |  |  | Suggest what may follow the given chords (or the current Main Track), with reasons. |
| `scaler_verify` |  |  | Read Scaler and check it against a plan note by note; also quality scores of what is really there. |
| `scaler_voice_leading` |  |  | Re-voice existing chords for 2-8 singing voices (classical, minimal_movement, dark_choir, open_cinematic, medieval, dungeon_synth, berlin_school, ambient_drone, gothic, extreme_metal_orchestration). compare_with_scaler=true also runs Scaler's own Auto Voice Leading on a verified backup, reads it and restores the original (in a DAW only when the chords can be written back exactly). |

## sequencer

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `arpeggio_generate` |  |  | Arpeggiator over chords (up/down/updown/random/order, octaves, gate, ratchets, accents). |
| `finale_accelerate` |  |  | Write a finale in the manner of the Berlin school that gets faster, denser and more threatening: a sequence of nine densities with short minor-second neighbours, a driving bass, drums from single low toms to a roll, and the tempo. chords = [{bar, bars, chord}] of the finale, whole bars of 4/4, minor ones for dread. calm = [{bar, bars}]: a false calm with heartbeat and thin sequence; breath = [bar]: one hit, then nothing, before an attack. root and scale keep the neighbours in the scale. hold_s = 30: the tempo rises in steps at the stages and stays about 30 s on each; without it, it rises all the time. The part ends with one hit on the bar behind the last chord. PLAN_ONLY. |
| `rhythm_euclidean` |  |  | Euclidean rhythm pattern (pulses over steps with rotation). |
| `sequence_fade_out` |  |  | Write an ending in which a sequence gets faster and quieter at constant tempo: steps from 1/4 over triplets to 1/32, falling velocities, the last bar with its lower tones only, and the points of the volume curve. chords = [{bar, bars, chord}] of the ending, whole bars of 4/4; slowest and fastest = steps per bar (4, 6, 8, 12, 16, 24, 32). The answer holds the notes and, as pattern_chords, the chords cut where the speed changes: pass both to cubase_pattern_plan. PLAN_ONLY. |
| `sequence_generate` | ✔ |  | Step sequencer (probability, ratchets, octave jumps, accents, direction, gradual mutation). |
| `sequence_polymetric` |  |  | Polymetric sequence layers (different step counts phasing). |

## sound_design

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `sound_design_create_plan` | ✔ |  | Create a timbre plan (spec with measurable targets) for a role and timbre type. |
| `sound_design_evaluate` |  |  | Compare measured sounds with the wanted kind of timbre and rank them. results = names returned by sound_test_measure or ezdrummer_probe (default: the chosen sound of the role). With track and slot of the plug-in in Cubase also the next small parameter changes for plugin_set_parameters; after them export and measure again and keep them only if the score rises. |
| `sound_test_measure` | ✔ |  | Measure the exported audio of a sound_test_midi test: attack, release, brightness, register, response to velocity, rules for composing. choose=true makes it the sound of the role in the current project (palette); choose=false keeps it as a candidate for sound_design_evaluate. cubase_track (and slot): also remember the plug-in settings, so that palette_status can notice changes. plugin and preset (their exact names), or the id from preset_search: keep the measurement in the preset catalogue for all projects. |
| `sound_test_midi` | ✔ |  | Make a MIDI test for an instrument in Cubase (single notes in three registers and three strengths, short and repeated notes, chord, phrase). The user puts it on the track and exports the audio; sound_test_measure then measures it. bpm = tempo of the open Cubase project (default: current project). For drums: ezdrummer_midi. |

## transition

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `transition_analyze` |  |  | Analyse two adjacent sections (keys, common tones, density, entering/leaving instruments). |
| `transition_generate` | ✔ |  | Realise a transition option in the IR (clips/automation). Bring it into Cubase with cubase_live_apply or cubase_export_changes to hear it. |
| `transition_generate_automation` |  |  | Transition automation only (filter sweep / reverb tail / volume cross-fade). |
| `transition_generate_modulation` |  |  | Transition by modulation between the sections' scales (pivot / common tone / modal / chromatic / mediant). |
| `transition_suggest` | ✔ |  | Several transition options with logic, duration, contrast, harmony changes, parts, automation and emotional effect. |

## verification

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `verify_audio` |  |  | Verify an audio file: exists, readable, not silent, duration, peak/true peak, clipping. |
| `verify_export` |  |  | Verify an export folder (alias of cubase_verify_export). |
| `verify_midi` | ✔ | reads | Compare all notes of the current project with the project OPEN in Cubase (Cubase writes its own MIDI file, nothing is changed). Muted tracks are not readable. |
| `verify_tracks_audible` | ✔ |  | Which tracks are silent in an export from Cubase, and which tracks of the project are missing in it. folder = one export with 'Multiple'. |

## workflow

| Operation | Direct | Open Cubase | Summary |
|---|---|---|---|
| `workflow_compose_from_harmony` | ✔ |  | Chord progression -> melody -> counterpoint -> arrangement. |
| `workflow_compose_from_melody` | ✔ |  | Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement. |
| `workflow_compose_from_reference` | ✔ |  | Reference (local file) -> style profile -> composition plan -> composition. |
| `workflow_create_complete_composition` | ✔ |  | Composition written for measured sounds: refuses until every role of the style has one (sound_test_*, ezdrummer_*) and pairs that fill the same range were listened to (reviewed_pairs). For a sketch without measurements use composition_generate. |
| `workflow_create_full_arrangement` | ✔ |  | Full arrangement from a style and a section plan, then its analysis. |
| `workflow_create_transition` | ✔ |  | Create a transition between two blocks: analyse -> options -> realise chosen option. |
| `workflow_export_to_cubase` | ✔ |  | Package for a new Cubase project: export, verification, import assistant. |
| `workflow_generate_timbre_aware_counterpoint` | ✔ |  | Timbre-aware counterpoint for a block using measured profiles. |
| `workflow_mix_project` | ✔ |  | MIX THE PIECE. Call it when the user says «микшируем», «сводим», «сведи», «сведение», 'mix it' or 'mixdown'. The whole pass on an export of all tracks from Cubase, in five steps: phase conflicts, frequency conflicts, resonances, analogue saturation, dynamics. Returns the findings, a treatment for every track in the order of its chain, and `process`: the steps to follow in Cubase. Without folder only the process. before = the export from before the treatment: proves what changed and warns of lost level, flattened peaks, new clipping. inside = tracks that already sound inside an exported group. roles = {track: lead | counter | pad | drone | bass | rhythm...} gives fader moves too. sound_profile = 'profile/sub-profile' also compares the mix with the finished pieces of an album. Reads files only, 1-3 minutes per export of a long song. |
| `workflow_record_and_harmonize` | ✔ |  | Quantize a melody, map it to a mode if wanted, analyse and harmonise it. track = a track of the current project, for example one the user played into Cubase and cubase_live_open read; or notes. |
| `workflow_refine_composition` | ✔ |  | Refinement pass: validate, suggest improvements, regenerate weakest block with a new seed (user parts kept). |
