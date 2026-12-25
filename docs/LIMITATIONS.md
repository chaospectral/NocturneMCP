# LIMITATIONS

1. **Files**: no `.cpr` is read or written. The import of our DAWproject into Cubase is not proved here; MIDI is the reference way. MIDI files cannot store mute: mute the chords track by hand.
2. **By hand in Cubase**: Chord Track, Arranger Track, Expression Maps, automation, sends and groups, audio export, creating tracks and patterns, saving. Nocturne gives the steps and never reports them as done.
3. **Plug-ins**: only parameters that a plug-in publishes. Acustica Audio publishes them after its window was opened once, and titles can be shifted by one: trust the read-back. Presets cannot be loaded. A saved state is a list of parameters, not a preset.
4. **Changing plug-ins and faders** was tested against a model of Cubase, not yet in a real project (reading was). Begin with a copy. For some instruments Cubase gives the name of the track instead of the plug-in.
5. **Sound**: only exported audio is judged. Numbers say how a sound fits a target, not whether it is beautiful. Instruments with random modulation differ from export to export.
6. **Stem checks** use working thresholds (30–130 Hz, 12 dB, correlation -0.2, peak to loudness 8 dB). A click candidate can be a drum hit.
   `mixing_check_overload` measures noise between partials: drums, choirs, breath and grains have it by nature, so it ranks and compares, it does not judge. Clean numbers do not prove a clean sound. `sound_check_resonance` needs several long notes of different pitch.
7. **Guitar engine**: 4/4, constant tempo 45–240 BPM. Key switch maps count as unproved until they were measured. A measured difference proves that a switch does something, not that its name is right. The synthetic guitar is a sketch.
8. **Audio key and tempo recognition** is a hint; ambient material has half/double ambiguity.
9. **Open project**: writing takes real time, about 80 s per range plus its length. Muted tracks cannot be read or written. Notes may start up to 2 ticks (of 480) late; recorded controllers are smoothed. Tempo changes are not written. The project duration must leave room for about twice the music.
   Not tested: audio tracks, automation that follows events, meter changes, folders, more than 11 tracks. After an undone write an unused track version can remain. MusicAI must not be connected at the same time.
10. **Refining through files**: only notes, controllers, pitch bend, programs and aftertouch travel (from DAWproject: notes and controllers). A renamed track counts as new.
11. **Patterns**: tracks, new patterns, root, scale, gate, names and placing are mouse work and cannot be read. One voice (Mono), straight resolutions 1/2 to 1/32 and triplets 1/4T to 1/16T, one resolution per pattern, at most 128 steps. The bass is made for 4/4. `cubase_pattern_sound` needs a constant tempo and stretches of one pitch of at least .3 s.
12. **MPE**: `mpe_melody` works with a constant tempo and at most 15 notes at once. In legato the editor of Cubase shows only the held notes, the melody lies in the bends; a later transposition moves all of a phrase. The bend range in the instrument has to match (48 semitones by default). Not every sound answers to pressure or CC 74: measure.
13. **Dialogue and ending**: `melody_dialogue` takes one voice and cuts at rests or at the turns given; which turn asks and which answers is a musical decision for the user. `sequence_fade_out` works in whole bars of 4/4. Attack, release, legato and the volume curve are set by hand in Cubase.
14. **Entries, versions, levels**: constant tempo. `mixing_compare_exports` needs the same track names in both exports. Rises, jumps and quiet bars can be wanted: the numbers show where to listen.
15. **Cubase scales**: Cubase does not document the notes of Pentatonic, Hungarian, Oriental, Arabian and similar scales. Nocturne names the nearest known scale and lists the notes to check.
16. **Scaler**: see `SCALER_REPORT_RU.md`.
