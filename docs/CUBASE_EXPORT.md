# CUBASE_EXPORT

## Formats researched
| Format | Cubase 16 support | RMIM use | Status |
|---|---|---|---|
| Standard MIDI File | import/export (all versions) | primary carrier of notes, CC, PB, AT, PC, tempo, meter, markers (type 1, PPQ 960) | round-trip verified in RMIM |
| WAV / BWF | native | stems 48 kHz 32-bit float, common start at bar 1, tails, no normalisation | REAPER render verified |
| DAWproject 1.0 | import/export since Cubase 14.0.20 | instrument tracks + notes + colours + volume/pan + markers + tempo | XSD-valid; **Cubase import not yet verified** |
| AAF/OMF | Cubase Pro | not used (audio-only interchange, adds nothing over stems) | — |
| Track Archive XML | legacy | not used | — |
| VST3 preset (.vstpreset) | native | copied when the plugin state was saved as one | depends on plugin |
| Expression Maps | native XML | table + build instructions (no verified writer) | manual |
| Chord Track / Arranger Track | native | Harmony_Guide.mid → "Create Chord Symbols"; Sections.json/Markers.csv | manual |
| .cpr | — | never generated | — |

## Modes
COMPOSITION_ONLY · SOUND_DESIGN · MIXING_STEMS · FULL_HYBRID (default) · SELECTED_TRACKS · SELECTED_REGIONS ·
INCREMENTAL_EXPORT (diff vs. previous manifest, new versions only) · NATIVE_INTERCHANGE (DAWproject).

## Package
See the tree in the task specification; every file is listed in `project_manifest.json` with SHA-256, kind and metadata.
`14_Reports/Verification.html` shows each check; `Import_Report.md` classifies items into: transferred fully /
partially / restored automatically / manual / unsupported / not verified.

## Standing rules for every project (since 0.2.0)
Applied automatically by `project_push_to_reaper` and by every Cubase export (`compose/cubase_rules.py`):

1. **Muted chords track in REAPER.** The `harmony_guide` track becomes `CHORDS to Cubase (muted)`: muted, no
   instrument, block chords, one MIDI item per section named `<letter> <section> - <chords>`. It travels with
   `01_MIDI/Full_Project.mid`, and alone as `02_Harmony/Chords_to_Cubase.mid`.
2. **Correct scales in the Cubase Chord Track.** `02_Harmony/Cubase_Chord_Track_Scales.json` lists explicit scale
   events: per chord, the mode on the section's tonal centre that contains every chord tone (the section mode first,
   otherwise the closest of Aeolian/Dorian/Phrygian/Harmonic/Melodic minor/Major/Mixolydian/Lydian/Locrian), merged
   into spans, with Cubase names. Example in D minor: Ebmaj7 -> D Phrygian, Asus2 -> D Dorian. In Cubase: Automatic
   Scales OFF, then set root and scale in the Info line.
3. **MIDI split at Arranger parts.** Every MIDI clip is cut at section boundaries before push/export;
   `03_Arrangement/Sections.json` gives `arranger_event_name` and `split_midi_at_bars`. Arranger events go into
   Arranger Chain 1.

Step-by-step for Cubase: `13_Cubase_Import/Cubase_Steps.md`. Chord Track and Arranger events still need manual
creation in Cubase (no verified automatic path); RMIM reports them as manual steps.

## Refining an existing Cubase project (since 0.5.0)
`cubase_open_project` (.mid / .dawproject from Cubase) -> edit -> `cubase_export_changes` -> import into the open project;
`cubase_update_project` for later Cubase edits. Code: `src/rmim/cubase_refine.py`. Steps for the user: `USER_GUIDE_RU.md`, section 14.
* The baseline (last known Cubase state) is a JSON file, the project database is unchanged. A project composed in RMIM has no baseline
  file until its first `cubase_update_project`; then the baseline is the state RMIM exports.
* Tracks are matched by name (then order). Of `Bass` and `Bass (RMIM 1)` the highest revision is current. Tolerance: 4/960 of a quarter.
* `RMIM_Changes.mid` has no tempo, meter or markers. Tempo changes made in RMIM are listed in the steps instead.

## The project open in Cubase (since 0.6.0)
`cubase_live_open` -> edit -> `cubase_live_apply`. Code: `src/rmim/cubase_live.py` (what to replace), `src/rmim/cubase_live_worker.py` (how; runs
with the Python of the NeoCP bridge). Baseline and merge are those of `cubase_refine.py`. Reading: *Write MIDI File to Project Folder*; a file of
that name that was there before is kept. Writing one track: Duplicate Version -> the part is moved to the empty space behind the project -> per range:
delete the bars, record the new ones further behind, cut the take at the exact tick, paste -> move the part back -> read and compare everything.
The API has no command that inserts notes, and every split command cuts the held notes of all tracks; hence this way.
Measured facts are listed at the top of the worker. Ranges are whole bars, widened until no note crosses their edges.

## Verification performed by RMIM
checksums · MIDI note-exact round trip per track (pitch, start, length, velocity, channel) · tempo · meter · markers ·
no hanging notes · DAWproject XSD · stem readability. `CUBASE_IMPORT_VERIFIED` is only reported by
`cubase_compare_projects` after you export MIDI back from Cubase and it matches.
