# TESTING

```powershell
D:\Tools\NocturneMCP\.venv\Scripts\python.exe -m pytest -q
```
1.11.0 (2027-01-02, on Windows): 694 tests pass. No test needs Cubase, Scaler or a plug-in.

| Files | Topic |
|---|---|
| `test_core`, `test_system`, `test_040`–`test_048_*`, `gie/` | theory, composition, formats, guitar engine, installer scripts (run in Windows PowerShell on temporary folders) |
| `test_050`, `test_051`, `test_090` | refining Cubase projects, the open project, patterns |
| `test_060`–`test_063` | Scaler engine; `scaler_fake.py` is a model of Scaler 3.4.0 with its measured limits |
| `test_100_cubase_ops` | plug-ins, faders, automation table; `FakeStudio` is a model of the bridge |
| `test_100_sounds`, `test_100_guitar`, `test_100_mix` | measurements on synthetic audio with known faults |
| `test_110_mpe` | MPE melodies, legato, attacks, resonances, noise between partials, on synthetic audio with known faults |
| `test_120_dialogue` | dialogue, ending, triplet patterns, entries, two exports, levels per bar, round tops, on synthetic audio with known faults |
| `test_130_finale` | track archives (a small one in the shape Cubase writes), tempo track, checks under a rising tempo, finale |
| `test_150_presets` | preset catalogue: reading files, new scans, moved and missing files, search, ratings; the files are written by the test |
| `test_160_preset_use` | presets in projects, backup, damaged files, broken-off restore |
| `test_170_variety` | forms, harmony against older pieces, drafts, every style at several boldnesses |
| `test_180_desk` | playing, silent tracks, switches, commands, check before an export on a model of Cubase; platforms; taste |
| `test_190_mixdown` | the whole mixing pass and its proof on synthetic audio with known faults |
| `test_200_sound_profile` | sound profiles: measured pieces, target, comparison with known changes, roles, files |
| `test_140_steps` | tempo in steps, distortion added by a group, ends of phrases, two exports with different tempi, jumps of curves, on synthetic audio with known faults |

A model proves the logic of Nocturne, not Cubase. What was done in the real programs: `CAPABILITY_MATRIX.md`. When parts run in parallel, give each its own `--basetemp`.
