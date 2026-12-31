---
name: nocturne-composer
description: Use when the user mentions Nocturne or NocturneMCP, or asks to compose, harmonize, write counterpoint, arrange, write guitar riffs, make sequences or bass patterns, write an MPE or legato melody, split a melody between two instruments, write an ending that speeds up and fades or a finale that speeds up and grows, write automation curves through a track archive, compare two mixes, find overload, resonances or hard attacks, measure or choose a timbre, check, balance or mix a piece in Cubase 16 with Nocturne, or says «микшируем», «сводим», «сведи», 'mix it' (dark ambient, ritual ambient, dungeon synth, Berlin school, darkwave, dark synthwave, metal).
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
- A melody as question and answer: `melody_dialogue` -> show who sings which turn -> two mono legato instruments, slow attack on the answer,
  longer release on the question -> import or `cubase_live_apply` -> export -> `sound_check_entries`. Keep the old melody muted.
- An ending that speeds up and fades: `sequence_fade_out` -> `cubase_pattern_plan` with its `pattern_chords` -> volume points by hand ->
  export -> `mixing_check_levels(expect="fade_out")`.
- A finale that gets faster and more threatening: `finale_accelerate` -> show the stages -> `cubase_tempo_track` -> patterns -> export ->
  `mixing_check_levels(expect="rise", phrase=8, tempo=...)`. Fear comes from contrast (false calm, a bar of near silence), minor chords and short
  minor-second neighbours, not from more level.
- "Not steadily, in steps": `tempo_in_steps` with the bars where sections, phrases or instruments begin -> show stages and times ->
  `cubase_tempo_track`. Rises of about 10-12 % on a bar line; afterwards tell the user the new times of the places they know.
- Many automation points or many patterns: tracks exported as a track archive -> `cubase_archive_read` -> `cubase_archive_write` -> import by hand
  (project saved before, only the changed tracks) -> new export -> `cubase_archive_compare`.
- Traps seen in Cubase 16: *Split at Cursor* cuts the events of all tracks, whatever is selected; a MIDI export already contains Transpose of
  the MIDI Modifiers, an import gets it once more; a section made longer keeps old automation points at its former end; splitting a pattern event makes both halves begin at the start of the pattern; Transpose and Velocity in the MIDI
  Modifiers of a layer do not reach the notes of its Instrument Stack; pasting events also copies their automation; fields of the
  Inspector move when another track is selected: look before typing.
- Chord Track, Arranger Track and direct writing of automation have no interface: give the steps (`automation_steps`, `Cubase_Steps.md`), never claim them.

## Rules for every project
1. A muted MIDI track `CHORDS to Cubase (muted)` with block chords, one part per section.
2. Chord Track: *Create Chord Events* from that track (Include Bass Notes, Include Tensions), **Automatic Scales OFF**, every scale event
   set explicitly from `02_Harmony/Cubase_Chord_Track_Scales.json`.
3. Arranger events = sections, in Arranger Chain 1; MIDI parts are cut there, audio is not.
4. Tracks coloured by role.

## Composing
- Plan a whole piece first: sections, intensity, modes, instruments. Offer variants and explain them in musical terms.
- Nothing twice: `composition_explore` for a choice of unlike drafts, no `seed` unless a piece shall come back, other key, form and tempo than last time. `harmony_learn` once for old songs; `harmony_check_repetition` before
  chords of your own go into a project.
- `harmony_detect_scale` returns several modes: show the best with their confidence.
- No parallel dissonances between melody and counterpoint unless wanted: `counterpoint_check`.
- Locked clips are the user's own: use `composition_develop_block` for anything new.

## Mixing: «микшируем», «сводим», «сведи», 'mix it'
One word, the whole pass: `workflow_mix_project` and its `process`, in the order phase -> frequency conflicts -> resonances -> analogue saturation -> dynamics.
- Copy of the project, export of all channels, `workflow_mix_project(folder, inside=[layers inside a stack])`, treatment, export, `workflow_mix_project(new, before=old)`.
- The word is the yes for inserts, EQ and faders on the tracks. Ask first for notes, automation, main bus, plug-ins the user has set.
- Narrow cuts before the saturator, lost level back behind it. `perhaps_the_note` is no resonance. Two rounds at most.
- Bandwidth of Acustica EQs is given in octaves: a smaller number is narrower. Check it on a minute of audio, not on the knob.
- CC 7 written into a Kontakt part replaces the volume of the instrument (127 = 0 dB): compare the level, give it back with Pre Gain.
- No limiter, no brick: crest of the mix within 1 dB of before.

## Sounds and mix: only audio proves them
- `sound_test_midi` -> the user exports -> `sound_test_measure` -> `sound_design_evaluate`; drums with `ezdrummer_midi` and `ezdrummer_probe`.
- Choosing a sound: `preset_index` once, then `preset_search` (kind, ranges, register, projects to stay away from). `measured` before `by_name_only`; the user loads
  and hears it, `preset_rate` keeps the verdict. Give `plugin` and `preset` to `sound_test_measure`. Never invent a preset name.
- Whenever a sound was loaded or changed: `preset_use` with its track. `preset_usage` (check_cubase=true) shows gaps. `preset_backup` before big changes of the catalogue; `preset_restore` only after the user has seen the plan.
- In the open project: `cubase_check_sounding` after sounds were loaded, `cubase_check_before_export` before every export, `cubase_play` for listening together. A master for streaming: `mastering_check_platform`.
- After an export with *Multiple*: `mixing_check_stems` (lows that cancel, mono, squashed dynamics, clicks), `mixing_check_movement` for
  pads and drones, `verify_tracks_audible`. Keep the peaks of the mix alive; mastering only when asked.

- "It distorts" although no level is near 0 dB: `mixing_check_overload`. Look inside the noisiest sustained instruments (drive, saturation,
  multiband compressor, grain layers) and at the level into the first insert; export layers one by one; repair; prove with `before=`.
- "Attack too sharp", "more legato": `sound_check_attacks`. A dip before every note = the voice starts anew: hold the phrase
  (`mpe_melody`), a longer attack does not help. No dip but a fast rise: longer attack, higher sustain.
- "It rings", "piercing": `sound_check_resonance`; an EQ cut can leave a hump beside it. Check again after every repair.
- Clean layers, dirty group: `mixing_check_drive` (group and its inputs, by sections). Less level before the saturator, the same back behind it,
  then the same check with `before`.
- "A note breaks off": `sound_check_phrase_ends`. One place: look for `jumps` in `cubase_archive_read`. Many: longer release or a ducked echo.
- "Enters too sharply": `sound_check_entries`. Slower attack and an earlier start together; the attack alone leaves a hole at the joint.
- "Heavier, denser": saturation, low mids, gentle compression; then `mixing_compare_exports` against the version before, quiet sections
  too. A strong compressor lifts quiet bars and flattens the rises and fades that the user made. Match the level before judging.
- Change one thing, export the same bars, compare. Say what was measured and leave the verdict to the user's ears.

## Guitar
`gie_capabilities` -> prove the key switches (`gie_test_articulations`, export, `gie_measure_articulations`) -> `gie_generate` with the tempo of
the project -> `gie_to_project` (key switches **or** Expression Map) -> `cubase_live_apply`. Sound: `guitar_tone_plan` for inserts,
`guitar_process_audio` for a dry recording, `guitar_render` for a sketch without a library. Never replace the user's own takes.

## Inside Scaler 3 (mode /scaler)
Off by default since 1.10.0 (`scaler_enabled` in `config/nocturne.json`); harmony is written by Nocturne itself. Only when the user asks to work in Scaler itself. `scaler_compose` is direct, the other `scaler_*` operations go through `nocturne_call`:
`scaler_connect` -> plan -> show three variants -> the user's yes -> the same operation with `confirm=true`. Report the returned status
literally; only `VERIFIED_IN_SCALER` means it is there. Undo: `scaler_rollback`.

## Honesty
Never claim more than the returned level or status. Key detection from audio is a hint; plug-in internals without parameters are out of
reach; no `.cpr` is read or written.
