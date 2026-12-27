# TROUBLESHOOTING

| Message or symptom | Fix |
|---|---|
| `the bridge ... is not installed` | install MusicAI or set `cubase_bridge_python` (`INSTALLATION.md`, 3) |
| `timeout waiting for Cubase (hello)` | open a project; close dialogs in Cubase; loopMIDI running; *MIDI Remote Manager*: `NeoCP - Bridge` enabled, *Reload Scripts*; disconnect MusicAI |
| `was changed in Cubase since Nocturne read it` | `cubase_live_open` again |
| `the project is too short` | *Project > Project Setup > Duration* |
| `is muted` | unmute the track, repeat |
| plug-in shows no parameters | open its window once in Cubase |
| parameter `applied: false` | the plug-in ignores or rounds the value: look at `after` and `display` |
| `there is sound before the first note` | export from the bar where the test begins, with this track alone |
| `the notes drift` | the test was made for another tempo: make it again with the tempo of the project |
| `Silent instrument` | sound loaded, MIDI channel, mute, output |
| `the package was made for ... BPM` | set `bpm` in the guitar config to the tempo of the project, generate again |
| Cubase shows `Export Step 1 of 3` | the computer could not keep up in real time and starts again: stop other heavy programs, choose lighter plug-ins, or export fewer channels |
| imported notes sound an octave off | Transpose in the MIDI Modifiers of the track: an exported MIDI file has it already, an imported part gets it once more |
| level jumps inside a new ending | points of automation left at the old end: show all used automation, lanes inside Instrument Stacks too; `mixing_check_levels` names bar and track |
| a note breaks off in one place | two points of automation at the same bar: `cubase_archive_read` lists them as `jumps`; delete the leftover one |
| an echo for the ends of phrases is not heard | its ducker is held down by the reverb before it: higher threshold, less attenuation, more feedback; prove it with `sound_check_phrase_ends` |
| the pad or drone distorts although its layers are clean | automation drives the saturator on the group: `mixing_check_drive`, lower the level before it and give it back behind it |
| Cubase crashes while importing a track archive | an empty `<member>` or `<list>` closes itself in the file: write archives with `cubase_archive_write`, not by hand |
| curves of an imported track do nothing | switch Read (R) on for the track |
| the import added tracks named `Instrument Stack` | stray copies: delete them one by one, looking at the name each time |
| the tracks get louder but the mix does not | a compressor on Stereo Out takes the rise back: draw the rise on the fader of Stereo Out, which lies behind its inserts |
| an export begins wrong or keys land in the project | look that the dialog is really open before typing into it; Edit > History shows and takes back what happened |
| new operations are missing in Claude | restart the client: running servers keep the old code |
