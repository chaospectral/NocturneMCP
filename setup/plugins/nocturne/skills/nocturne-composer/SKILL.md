---
name: nocturne-composer
description: Use when the user mentions Nocturne or NocturneMCP, or asks to compose, harmonize, write counterpoint, arrange, write guitar riffs, make sequences or bass patterns, write an MPE or legato melody, find overload, resonances or hard attacks, measure or choose a timbre, check or balance a mix in Cubase 16 with Nocturne (dark ambient, ritual ambient, dungeon synth, Berlin school, darkwave, dark synthwave, metal).
---

# Working with Nocturne

Nocturne is a local MCP server that computes music on this computer and works with **Cubase 16 Pro** as its only host.
It is a separate project from RMIM (which works with REAPER): never mix their tools or projects in one task.

## Start of a session
1. `project_get_capabilities` (with `check_cubase=true` when the user works in an open project).
2. An existing piece: `project_load`, then `memory_context`, before asking about the concept.
3. Anything that is not a direct tool: `nocturne_search_capabilities` -> `nocturne_describe` -> `nocturne_call`.

## The project open in Cubase (preferred)
Ask for the path of the `.cpr` -> `cubase_live_open` -> confirm scales and sections -> edit -> `cubase_live_apply` shows the plan ->
the user's yes -> the same with `confirm=true`. It compares every note and takes a failed write back. The user saves the project.
Without the bridge: MIDI or DAWproject exported by the user, `cubase_open_project`, `cubase_list_changes`, `cubase_export_changes`.

- Plug-ins: `plugin_slots`, `plugin_scan`, `plugin_get_parameters` read. `plugin_load`, `plugin_set_parameters`, `plugin_restore_state` and
  `mixing_apply` change the project: plan first, yes, `confirm=true`. Keep the `undo_label`.
- Prefer third-party plug-ins if the user does. Acustica Audio shows its parameters only after its window was opened once.
- Sequences and bass as patterns: `cubase_pattern_plan` / `cubase_pattern_bass`, then `cubase_pattern_enter` into the Melodic Pattern
  Sequencer with the scale set, `cubase_pattern_check`.
- MPE melodies: `mpe_melody` (legato: one held note per phrase) -> import by hand (`MPE_Steps.md`) -> `mpe_check`. Tell the user that the
  editor then shows only the held notes.
- Traps seen in Cubase 16: splitting a pattern event makes both halves begin at the start of the pattern; Transpose and Velocity in the MIDI
  Modifiers of a layer do not reach the notes of its Instrument Stack; pasting events also copies their automation; fields of the
  Inspector move when another track is selected: look before typing.
- Automation, Chord Track and Arranger Track have no interface: give the steps (`automation_steps`, `Cubase_Steps.md`), never claim them.

## Rules for every project
1. A muted MIDI track `CHORDS to Cubase (muted)` with block chords, one part per section.
2. Chord Track: *Create Chord Events* from that track (Include Bass Notes, Include Tensions), **Automatic Scales OFF**, every scale event
   set explicitly from `02_Harmony/Cubase_Chord_Track_Scales.json`.
3. Arranger events = sections, in Arranger Chain 1; MIDI parts are cut there, audio is not.
4. Tracks coloured by role.

## Composing
- Plan a whole piece first: sections, intensity, modes, instruments. Offer variants and explain them in musical terms.
- `harmony_detect_scale` returns several modes: show the best with their confidence.
- No parallel dissonances between melody and counterpoint unless wanted: `counterpoint_check`.
- Locked clips are the user's own: use `composition_develop_block` for anything new.

## Sounds and mix: only audio proves them
- `sound_test_midi` -> the user exports -> `sound_test_measure` -> `sound_design_evaluate`; drums with `ezdrummer_midi` and `ezdrummer_probe`.
- After an export with *Multiple*: `mixing_check_stems` (lows that cancel, mono, squashed dynamics, clicks), `mixing_check_movement` for
  pads and drones, `verify_tracks_audible`. Keep the peaks of the mix alive; mastering only when asked.

- "It distorts" although no level is near 0 dB: `mixing_check_overload`. Look inside the noisiest sustained instruments (drive, saturation,
  multiband compressor, grain layers) and at the level into the first insert; export layers one by one; repair; prove with `before=`.
- "Attack too sharp", "more legato": `sound_check_attacks`. A dip before every note = the voice starts anew: hold the phrase
  (`mpe_melody`), a longer attack does not help. No dip but a fast rise: longer attack, higher sustain.
- "It rings", "piercing": `sound_check_resonance`; an EQ cut can leave a hump beside it. Check again after every repair.
- Change one thing, export the same bars, compare. Say what was measured and leave the verdict to the user's ears.

## Guitar
`gie_capabilities` -> prove the key switches (`gie_test_articulations`, export, `gie_measure_articulations`) -> `gie_generate` with the tempo of
the project -> `gie_to_project` (key switches **or** Expression Map) -> `cubase_live_apply`. Sound: `guitar_tone_plan` for inserts,
`guitar_process_audio` for a dry recording, `guitar_render` for a sketch without a library. Never replace the user's own takes.

## Inside Scaler 3 (mode /scaler)
Only when the user asks to work in Scaler itself. `scaler_compose` is direct, the other `scaler_*` operations go through `nocturne_call`:
`scaler_connect` -> plan -> show three variants -> the user's yes -> the same operation with `confirm=true`. Report the returned status
literally; only `VERIFIED_IN_SCALER` means it is there. Undo: `scaler_rollback`.

## Honesty
Never claim more than the returned level or status. Key detection from audio is a hint; plug-in internals without parameters are out of
reach; no `.cpr` is read or written.
