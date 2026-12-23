# MCP_TOOLS — RMIM operations

Total operations: **156**, direct tools: **53 + 3 discovery tools**.


## arrangement

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `arrangement_analyze` |  |  | Dramaturgy analysis: intensity curve, entries/exits, climax position, contrast, verbatim repetition. |
| `arrangement_compare_variants` |  |  | Compare stored arrangement/harmony variants of the project. |
| `arrangement_create` | ✔ |  | Create a full arrangement (form A/B/C/D…, intensity curve, instrument entries/exits, transitions) — alias of composition_generate with an explicit section plan. |
| `arrangement_develop_section` |  |  | Develop one section (new seed / intensity / mode), keeping user-edited parts. |
| `arrangement_orchestrate` |  |  | Show orchestration per section (which roles play, registers, densities) and role thresholds. |
| `arrangement_suggest_improvements` |  |  | Concrete improvement suggestions for the arrangement. |

## audio

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `audio_analyze` | ✔ |  | Full measurement of an audio file (loudness, true peak, dynamics, spectrum, MFCC, chroma, HPSS, onsets, stereo, clipping, DC). |
| `audio_analyze_dynamics` |  |  | Dynamics: LUFS-I/short-term/momentary, LRA, RMS, peak, true peak, crest, dynamic range. |
| `audio_analyze_spectrum` |  |  | Spectral analysis only (centroid, roll-off, flatness, flux, bands, MFCC, chroma). |
| `audio_analyze_stereo` |  |  | Stereo: correlation, balance, side/mid, mono compatibility. |
| `audio_compare` |  |  | Compare two renders (before/after or A/B): loudness, peak, spectrum bands, MFCC timbre distance, correlation. |
| `audio_detect_masking` |  |  | Spectral masking between two renders (per band overlap and dominance). |
| `audio_render` | ✔ | mutates | Render tracks (stems of selected tracks, or master) to WAV 32-bit float; render settings and selection are restored. |

## automation

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `automation_analyze` |  | reads | Read real envelopes of a REAPER track. |
| `automation_apply` |  | mutates | Write a lane to REAPER (volume/pan/bound plugin param) and verify the real envelope points. |
| `automation_bind` |  | reads | Bind a semantic lane (e.g. filter_cutoff) to a real plugin parameter found by scan (never invented). |
| `automation_create` | ✔ |  | Create an automation lane in the IR (volume, pan, plugin param) with musical curve shapes (linear, s-curve, exponential, LFO, tempo-synced, slow evolution). |
| `automation_generate_evolution` |  |  | Slow evolving modulation across a block for a track (macro/filter/width). |
| `automation_generate_transition` |  |  | Transition automation between two blocks (filter/reverb/volume). |
| `automation_verify` |  | reads | Verify IR lanes against REAPER envelopes for a track. |

## bassline

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `bassline_generate` | ✔ |  | Bass part from chords (pedal, root, root_fifth, ostinato, arpeggiated, berlin_sequence, synthwave, modal_walk, drone). |

## composition

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `composition_analyze` |  |  | Analyse material (notes or current block): modes with confidence, phrases, motifs, contour. |
| `composition_create_block` |  |  | Create a CompositionBlock (section/phrase/motif) with tonal centre, mode, function and intensity. |
| `composition_develop_block` | ✔ |  | Regenerate the generated (unlocked) parts of a block with a new seed / intensity / mode; user parts are kept. |
| `composition_generate` | ✔ |  | Compose a complete multi-section piece (harmony, melody, counterpoint, bass, rhythm, transitions, modulations, automation) into the IR. |
| `composition_generate_variants` |  |  | Generate and store alternative versions (harmony / melody) of a block as A/B variants in project memory. |
| `composition_import_melody` | ✔ |  | Import a melody (notes or a .mid file) into a block; analyses modes with confidence when none is given. |
| `composition_switch_variant` |  |  | Activate a stored variant (harmony/melody) in the IR; the original is preserved. |
| `composition_validate` |  |  | Validate musical quality: ranges, counterpoint metrics, voice-leading, dissonance per block. |

## counterpoint

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `counterpoint_check` |  |  | Check two lines: motion types, parallels, crossings, strong-beat dissonance, rhythmic independence. |
| `counterpoint_generate` | ✔ |  | Generate counterpoint variants (roles: atmospheric_slow, active, ostinato, pedal, imitation, canon, rhythmic_independent). |
| `counterpoint_generate_timbre_aware` | ✔ |  | Timbre-aware counterpoint: uses stored TimbreProfiles of the melody and counter instruments (attack, release, spectral overlap). |

## cubase

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `cubase_check_dependencies` |  |  | Run the Import Assistant checks (integrity, plugins, libraries) on an export folder. |
| `cubase_compare_projects` |  |  | Compare a MIDI file exported back from Cubase with the RMIM project (note-exact per track name). |
| `cubase_export_arrangement` |  |  | Export arrangement maps (sections, markers, transitions, track structure). |
| `cubase_export_articulations` |  |  | Export articulation tables for Expression Maps. |
| `cubase_export_automation` |  |  | Export automation (JSON/CSV, CC only for confirmed mappings). |
| `cubase_export_harmony` |  |  | Export harmony (guide MIDI, chord/scale/modulation maps, Scaler blocks). |
| `cubase_export_incremental` |  |  | INCREMENTAL export against a previous manifest: only changed objects, new versions, diff report; never overwrites Cubase edits. |
| `cubase_export_midi` |  |  | Export only MIDI (COMPOSITION_ONLY). |
| `cubase_export_presets` |  |  | Export plugin descriptors/presets and timbre profiles (SOUND_DESIGN). |
| `cubase_export_project` | ✔ |  | Export the project for Cubase 16 Pro (default FULL_HYBRID) and verify the package (EXPORT_VERIFIED). |
| `cubase_export_selected_regions` |  |  | SELECTED_REGIONS export (blocks by name). |
| `cubase_export_selected_tracks` |  |  | SELECTED_TRACKS export. |
| `cubase_export_stems` |  | mutates | Render and export stems (dry/wet/group/FX) — pass rendered files, or let RMIM render per track first. |
| `cubase_export_tempo_map` |  |  | Tempo map as SMF conductor + JSON (ramps approximated with measured error). |
| `cubase_generate_import_report` |  |  | Regenerate the human-readable import report for an export folder. |
| `cubase_plan_export` |  |  | Plan an export (what goes into the package for a mode). |
| `cubase_prepare_import` |  |  | Prepare import (= dependency check + checklist). |
| `cubase_restore_project` |  |  | Restore in Cubase: returns the ordered checklist; fully automatic restoration is not available (no verified Cubase API path). |
| `cubase_scan_capabilities` | ✔ |  | What the Cubase export can and cannot transfer (formats, verified status). |
| `cubase_verify_export` |  |  | Re-verify an export package (checksums, MIDI round-trip, tempo/meter/markers, DAWproject XSD, stems). |

## harmony

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `harmony_analyze` |  |  | Identify chords in polyphonic notes (per onset window) with roman numerals and functions. |
| `harmony_analyze_voice_leading` |  |  | Voice-leading analysis of voicings (parallels, crossings, leaps, motion, common tones). |
| `harmony_detect_scale` | ✔ |  | Detect scale/mode candidates with confidence (metric accents, durations, phrase endings). |
| `harmony_generate_modulation` | ✔ |  | Plan a modulation (pivot, common-tone pedal, modal degree substitution, chromatic voice-leading, mediant). |
| `harmony_generate_progression` | ✔ |  | Generate chord progressions (several variants) for a mode/style/length. |
| `harmony_harmonize_melody` | ✔ |  | Harmonise a melody: ranked distinct variants with voicings, roman numerals, borrowed chords and melody-fit scores. |
| `harmony_register_mode` |  |  | Register a user-defined mode (any number of steps). |
| `harmony_suggest` |  |  | Suggest next chords after a progression in a mode/style. |

## mastering

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `mastering_analyze` | ✔ |  | Master analysis: loudness, LRA, true peak, tonal balance, stereo, clipping. |
| `mastering_create_preview` |  |  | Offline pre-master preview: gain to a style-appropriate (or chosen) LUFS target with a true-peak limiter; reports before/after. |

## melody

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `melody_develop_motif` | ✔ |  | Develop a motif: inversion, retrograde, augmentation, diminution, sequence, interval expand/contract, rhythmic transforms, extension, truncation, question-answer. |
| `melody_generate` | ✔ |  | Generate a phrase-planned motivic melody (seeded, register/chord/timbre aware). |
| `melody_generate_variation` |  |  | Variations of a melody: alternative endings + a set of developments for comparison. |

## memory

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `memory_context` |  |  | Full musical context of the current project for a newly connected client. |
| `memory_recall` | ✔ |  | Recall project memory (by kind/key); include_history shows superseded decisions. |
| `memory_remember` |  |  | Store a project fact/decision (concept, motif, decision with reason, rejected option…). Secrets are refused. |

## midi

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `midi_analyze` |  |  | Analyse MIDI (notes or .mid file): modes, phrases, motifs, chords. |
| `midi_edit` |  |  | Edit notes: transpose, diatonic shift, velocity scale/offset, length scale, legato. |
| `midi_enable_input_quantization` |  | mutates | Input quantization on the armed track (adds latency up to one grid step). |
| `midi_enable_scale_lock` |  | mutates | Set live scale lock on an armed track (JSFX input FX). |
| `midi_enable_white_keys_mode` |  | mutates | White Keys Mode: white keys play consecutive degrees of any mode (incl. non-7-note modes); C4 = tonal centre. |
| `midi_export` |  |  | Export the current project (or selected tracks) as SMF type 1. |
| `midi_list_devices` |  | reads | List MIDI input/output devices as REAPER sees them. |
| `midi_map_to_mode` |  |  | Map notes into a mode (white-keys mapping / scale lock) offline — same logic as the live JSFX. |
| `midi_prepare_input` |  | mutates | Prepare MIDI recording on a track: input device, arm, monitoring, optional live scale mapping (JSFX on input FX). |
| `midi_quantize` | ✔ |  | Quantize notes (grid incl. triplets/dotted, strength, swing, window, groove, duration quantize); on a REAPER track if track_guid is given. |
| `midi_record` |  | mutates | Start recording (transport record). Stop with midi_stop_recording. |
| `midi_stop_recording` |  | mutates | Stop recording and read back what was recorded on the track. |

## mixing

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `mixing_analyze` | ✔ |  | Analyse rendered stems: loudness per role, spectrum, stereo, pairwise masking. |
| `mixing_apply` |  | mutates | Apply gain moves of a mix plan to REAPER tracks (track volume) and verify by reading back. |
| `mixing_compare` |  |  | Compare two mix renders (before/after). |
| `mixing_create_plan` |  |  | Mix plan: gain staging by role, EQ cuts where masking is measured, phase checks (style-aware, no generic presets). |

## plugin

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `plugin_get_parameters` |  | reads | Real parameter scan (names, normalized + display values, steps/toggles, VST3 param idents) of a loaded plugin. |
| `plugin_list_presets` |  | reads | List presets: REAPER-enumerable programs and .vstpreset files found on disk. |
| `plugin_load` |  | mutates | Load a plugin on a track (by name as in REAPER's FX browser) and return its GUID. |
| `plugin_load_preset` |  | mutates | Load a preset by REAPER name/index or by .vstpreset file path; reads back the active preset name. |
| `plugin_restore_state` |  | mutates | Restore a saved parameter snapshot and verify every value. |
| `plugin_save_state` |  | reads | Save the plugin state (REAPER FX chunk, clearly labelled as NOT a VST3 preset) + parameter snapshot into project memory. |
| `plugin_scan` | ✔ | reads | Inventory of installed plugins as REAPER reports them (format, vendor, ident, adapter). |
| `plugin_scan_capabilities` | ✔ | reads | Capability profile from real scans: semantic parameter map, presets (REAPER programs + .vstpreset files), adapter limits. |
| `plugin_set_parameters` |  | mutates | Set parameters (normalized) and verify by reading them back (STATE_VERIFIED). |

## project

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `project_analyze` | ✔ |  | Analyse the current project: form/dramaturgy, harmony, counterpoint quality, repetition. |
| `project_create` | ✔ |  | Create a new RMIM project (IR + memory). Optionally opens a fresh REAPER tab and writes tempo/meter. |
| `project_get_capabilities` | ✔ |  | What this installation can really do right now (verified vs. not). |
| `project_get_state` | ✔ |  | Current project state: IR summary and (if connected) the REAPER project's real state. |
| `project_list` |  |  | List stored RMIM projects. |
| `project_load` | ✔ |  | Load a stored project by id or title and make it current (memory context included). |
| `project_push_to_reaper` | ✔ | mutates | Push the IR (tracks, clips, tempo, regions, volume automation) into REAPER and verify by reading notes back. |
| `project_restore` |  |  | Restore the IR from a stored snapshot/variant id (REAPER .rpp snapshots are restored by opening the backup file). |
| `project_save` |  |  | Persist the IR project + memory; optionally save the REAPER project (gated by reaper-daemon allow_project_save). |
| `project_snapshot` |  | reads | Snapshot: write a copy of the REAPER project (.rpp) + IR version into backups. |

## reference

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `reference_analyze` | ✔ |  | Analyse a reference: tempo, key/mode hypotheses, sections, dynamics, spectrum, space, tension (all with confidence). |
| `reference_analyze_structure` |  |  | Structure only: section boundaries and form labels with confidence. |
| `reference_compare_project` |  |  | Compare a project render with a reference (loudness, spectrum, stereo, dynamics). |
| `reference_extract_style_profile` | ✔ |  | Build a ReferenceStyleProfile from one or more references (principles only, never notes). |
| `reference_generate_composition_plan` |  |  | Turn a ReferenceStyleProfile into a composition plan (style blend, tempo, modes, section plan). |
| `reference_import` |  |  | Import a local reference file (audio/MIDI/RPP) into the workspace (links/streams: only with permitted local copies). |

## rhythm

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `rhythm_analyze_drum_mapping` |  | reads | Discover the real note map of a loaded drum instrument (reaper-daemon discover_drum_map) and store it. |
| `rhythm_create_variation` |  |  | Variation of a drum part: density change, accent shift, ghost notes, humanize. |
| `rhythm_generate` | ✔ |  | Rhythm part (ritual, four_floor, halftime, cinematic, march, sequencer, polyrhythm, euclidean, sparse) with swing, humanize, ghost notes, fills. |
| `rhythm_generate_fill` |  |  | Fill-in for transitions. |
| `rhythm_generate_timbre_aware` |  |  | Rhythm using the stored drum TimbreProfile and the discovered drum map of the loaded kit (never assumes GM). |

## scaler

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `scaler_capture_midi` |  | reads | Capture MIDI produced by Scaler: read the recorded/rendered MIDI on the target track and store it as an editable IR clip. |
| `scaler_configure_routing` |  | mutates | Create a Scaler track with MIDI routing: source track -> Scaler (MIDI send) and Scaler MIDI out -> target instrument track. |
| `scaler_import_harmony` |  |  | Prepare harmony for Scaler: per-section chord MIDI (and melody) exported as plain MIDI blocks. |
| `scaler_save_state` |  | reads | Save Scaler's state (REAPER FX chunk + params) to project memory. |
| `scaler_scan_capabilities` |  |  | What RMIM can verifiably do with Scaler on this machine. |

## sequencer

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `arpeggio_generate` |  |  | Arpeggiator over chords (up/down/updown/random/order, octaves, gate, ratchets, accents). |
| `rhythm_euclidean` |  |  | Euclidean rhythm pattern (pulses over steps with rotation). |
| `sequence_generate` | ✔ |  | Step sequencer (probability, ratchets, octave jumps, accents, direction, gradual mutation). |
| `sequence_polymetric` |  |  | Polymetric sequence layers (different step counts phasing). |

## sound_design

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `sound_design_analyze_timbre` | ✔ | mutates | Render a timbre test on a track (instrument already loaded) and build a TimbreProfile from the real audio. |
| `sound_design_audition_presets` | ✔ | mutates | PRESET_FIRST audition: load each candidate preset, render, profile, score against the spec, pick the best. |
| `sound_design_create_patch` |  | mutates | Create a patch (PRESET_FIRST or CUSTOM_SYNTHESIS) — dispatches to audition/refine. |
| `sound_design_create_plan` | ✔ |  | Create a timbre plan (spec with measurable targets) for a role and timbre type. |
| `sound_design_find_presets` |  |  | Find candidate presets by keywords from the timbre spec among .vstpreset files / REAPER programs. |
| `sound_design_refine_patch` | ✔ | mutates | CUSTOM_SYNTHESIS: iterative parameter refinement in small groups with render/analyze/keep-or-revert. |
| `sound_design_save_patch` |  | mutates | Save the current patch state (parameter snapshot + REAPER chunk) and verify that it reloads. |

## transaction

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `transaction_list` |  |  | List RMIM transactions. |
| `transaction_undo` |  | mutates | Undo the last committed RMIM transaction by compensating actions (reports anything irreversible). |

## transition

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `transition_analyze` |  |  | Analyse two adjacent sections (keys, common tones, density, entering/leaving instruments). |
| `transition_generate` | ✔ |  | Realise a transition option in the IR (clips/automation). Audition it in REAPER with project_push_to_reaper before keeping. |
| `transition_generate_automation` |  |  | Transition automation only (filter sweep / reverb tail / volume cross-fade). |
| `transition_generate_modulation` |  |  | Transition by modulation between the sections' scales (pivot / common tone / modal / chromatic / mediant). |
| `transition_suggest` | ✔ |  | Several transition options with logic, duration, contrast, harmony changes, parts, automation and emotional effect. |

## verification

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `verify_audio` |  |  | Verify an audio file: exists, readable, not silent, duration, peak/true peak, clipping. |
| `verify_automation` |  | reads | Verify automation lanes of a track against REAPER. |
| `verify_change` |  | mutates | Generic verify_change on a plugin parameter: read before -> set -> read after -> compare. |
| `verify_export` |  |  | Verify an export folder (alias of cubase_verify_export). |
| `verify_midi` | ✔ | reads | Verify every IR MIDI track against REAPER's real notes (MIDI_VERIFIED). |
| `verify_plugin_state` |  | reads | Verify a plugin's parameters against a saved snapshot. |
| `verify_project` |  | reads | Project-level verification: MIDI vs REAPER + musical validation. |

## workflow

| Operation | Direct | REAPER | Summary |
|---|---|---|---|
| `workflow_compose_from_harmony` | ✔ |  | Chord progression -> melody -> counterpoint -> arrangement. |
| `workflow_compose_from_melody` | ✔ |  | Melody -> modes -> harmonisations -> counterpoint -> bass -> arrangement -> (optional) REAPER push + verify. |
| `workflow_compose_from_reference` | ✔ |  | Reference (local file) -> style profile -> composition plan -> composition. |
| `workflow_create_complete_composition` | ✔ |  | End-to-end: compose -> validate -> push to REAPER -> verify MIDI -> export for Cubase. |
| `workflow_create_full_arrangement` | ✔ |  | Full arrangement from a style and a section plan, then validation and (optionally) REAPER push. |
| `workflow_create_transition` | ✔ |  | Create a transition between two blocks: analyse -> options -> realise chosen option. |
| `workflow_design_instrument` | ✔ | mutates | Design an instrument for a role: load plugin -> capability scan -> timbre test -> (preset audition | refinement) -> save -> profile. |
| `workflow_export_to_cubase` | ✔ |  | Export to Cubase (FULL_HYBRID): optional stem render, package, verification, import assistant. |
| `workflow_generate_timbre_aware_counterpoint` | ✔ |  | Timbre-aware counterpoint for a block using measured profiles. |
| `workflow_mix_project` | ✔ | mutates | Mix workflow: render stems -> analyse -> plan -> (optional) apply gains -> render again -> compare. |
| `workflow_record_and_harmonize` | ✔ |  | Record a melody (or pass a synthetic stream), quantize, map to mode, analyse and harmonise. |
| `workflow_refine_composition` | ✔ |  | Refinement pass: validate, suggest improvements, regenerate weakest block with a new seed (user parts kept). |
