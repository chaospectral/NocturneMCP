# ARCHITECTURE

| Subsystem | Module |
|---|---|
| Gateway, registry | `gateway/server.py`, `registry.py` (schemas from signatures, search, `nocturne_call`) |
| Service | `service.py`, `service_ext.py`; parts: `cubase_ops.py`, `mix_ops.py`, `mpe_ops.py`, `dialogue_ops.py`, `archive_ops.py`, `guitar_ops.py`, `production.py`, `ezdrummer.py`, `cubase_pattern_ops.py`, `scaler/ops.py` |
| Musical project (IR) | `ir/model.py`: beats, tempo map, tracks, clips, blocks, chords, automation lanes |
| Composition | `compose/*`, `theory/*` |
| Guitar | `gie/*` (engine, instruments, export), `gie/sound.py` (string, amp, cabinet) |
| Open Cubase project | `cubase_live.py` (what to replace) and `cubase_live_worker.py` (how; runs in the Python of the NeoCP bridge and imports nothing of Nocturne) |
| Patterns, MPE melodies | `cubase_patterns.py`, `midi/mpe.py` |
| Files for Cubase | `export/*`, `cubase_refine.py` |
| Audio | `audio/analysis.py`, `timbre.py`, `stems.py`, `faults.py`, `compare.py`, `part_sound.py`, `mixing.py`, `reference.py` |
| Scaler 3 | `scaler/*` (window through UI Automation, exact voices through MIDI, readback by Scaler's own export); off unless `scaler_enabled`. `scaler/midi_io.py` is also used by patterns, archives, dialogue and the mix |
| Verification, memory | `verify/engine.py`, `memory/store.py` |

## Three ways to Cubase
1. **Open project**: job as JSON to the worker, the worker talks to Cubase through MIDI Remote, reads back, answers as JSON. One worker process per call, nothing stays connected.
2. **Files**: MIDI, DAWproject, track archives (`export/track_archive.py`), tempo tracks (`export/tempo_track.py`), packages with a manifest and check sums.
3. **Audio exported by the user**: the only proof of sound. Tests are planned in seconds and beats, so that every measured number belongs to a known note; `production.alignment` refuses an export that begins elsewhere or runs at another tempo.
