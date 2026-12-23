---
name: rmim-composer
description: Use when the user mentions RMIM or REAPER, or asks to compose, harmonize, write counterpoint, arrange, design a timbre, analyze audio or a reference, record/quantize MIDI, mix, or export a REAPER project to Cubase (dark ambient, ritual ambient, dungeon synth, Berlin school, darkwave and related styles).
---

# Working with RMIM

RMIM is a local MCP server (tools named `rmim_*`, `composition_*`, `harmony_*`, `workflow_*` …) that computes music
locally and drives the running REAPER through the reaper-daemon bridge.

## Start of a session
1. Call `project_get_capabilities`. If `bridge.connected` is false, tell the user to start REAPER and the reaper-daemon
   bridge; composition, analysis and export still work without REAPER.
2. If the user names an existing piece, call `project_load` and read `memory_recall` before asking about the concept.

## How to work
- Plan before generating a whole piece: propose sections, intensity curve, modes and instrumentation; then call
  `composition_generate` or `workflow_create_complete_composition`.
- Keep ambiguity: when `harmony_detect_scale` returns several modes, show the top ones with confidence.
- Offer several variants (harmony, counterpoint, transitions) and explain each in musical terms.
- Timbre-aware writing needs measured profiles: run `sound_design_analyze_timbre` for the roles first; never invent a profile.
- Push to REAPER with `project_push_to_reaper` (new tab by default) and report the returned verification level.
  Never claim more than the level says (`MIDI_VERIFIED`, `AUDIO_VERIFIED`, `EXPORT_VERIFIED`, `PARTIALLY_VERIFIED`, `FAILED`).
- Never overwrite parts the user recorded or edited (locked clips); use `composition_develop_block` for regeneration.
- For anything not exposed directly: `rmim_search_capabilities` → `rmim_describe` → `rmim_call`.
- Undo the last RMIM change with `rmim_call("transaction_undo")`.

## Standing rules for every RMIM project (REAPER → Cubase)
Apply these to every project without being asked; RMIM 0.3.0+ applies 1, 3, 4 and 5 itself in `project_push_to_reaper` and
in the Cubase export, and writes the plan for 2.
1. **Muted chord track in REAPER.** Every REAPER project gets a muted MIDI track `CHORDS to Cubase (muted)`: block chords
   from the harmony, no instrument, one MIDI item per section named `<letter> <section> - <chords>`. When building a
   REAPER project by any other route (template, reaper-daemon scripts), create this track yourself and check the mute.
2. **Correct scales in the Cubase Chord Track.** After *Create Chord Events* (Include Bass Notes + Include Tensions) from
   that track, turn **Automatic Scales OFF** and set each scale event explicitly: the mode on the section's tonal
   centre that contains all chord tones (e.g. D minor: Ebmaj7 → D Phrygian, Asus2 → D Dorian). Source:
   `02_Harmony/Cubase_Chord_Track_Scales.json`. Cubase names: Major, Aeolian (nat. minor), Harmonic Minor,
   Melodic Minor, Dorian, Phrygian, Lydian, Mixolydian, Locrian.
3. **MIDI split by Arranger parts.** Arranger Track events = sections (Arranger Chain 1, in order); every MIDI event is
   cut at the part boundaries (`split_midi_at_bars` in `03_Arrangement/Sections.json`). Audio is not cut.
4. **Arranger analog in REAPER.** Every REAPER project gets coloured part regions named like the Cubase Arranger
   events ("A Intro", "B Build" …) and the SWS Region Playlist "Arranger Chain 1" as the play order
   (`arranger_setup_in_reaper`; automatic after `project_push_to_reaper`). Manage parts with `arranger_edit_reaper`
   (duplicate / move / delete / reorder with all content) and `arranger_set_chain_reaper` (repeats). The playlist is
   written only into a saved RMIM project and counts only when `verified` is true. Use `sws_info` for real SWS action
   names; never guess command IDs.
5. **Colours.** Tracks by role (mixer strips follow), MIDI items cut at part boundaries and shaded by part, regions by
   part (`reaper_colorize`). Do not
   change global REAPER preferences (mixer tint option) without asking.
Report the result of `cubase_rules` from the push, and give `13_Cubase_Import/Cubase_Steps.md` with every export.
Steps 2–3 inside Cubase stay manual unless done and verified on screen.

## Cubase
Use `workflow_export_to_cubase` (FULL_HYBRID). Report what transferred fully, partially, what needs manual steps, and
that the Cubase-side import is verified only after `cubase_compare_projects` on MIDI exported back from Cubase.

## Honesty limits
Audio key detection is a hint; plugin internals that are not published as parameters are unreachable; no .cpr is created.

## Inside Scaler 3 (mode /scaler)
Only when the user asks to work in Scaler itself. `scaler_compose` is direct, the other `scaler_*` operations go through `rmim_call`:
`scaler_connect` -> plan -> show three variants -> the user's yes -> the same operation with `confirm=true`. Report the returned status literally;
only `VERIFIED_IN_SCALER` means it is there. Undo: `scaler_rollback`. An open Cubase is allowed in this mode only.
