# TROUBLESHOOTING

| Symptom | Cause | Fix |
|---|---|---|
| `BRIDGE_DISCONNECTED` | reaper-daemon Lua not running / REAPER closed / heartbeat stale | start REAPER; run the bridge action from reaper-daemon; `health_check.ps1` |
| `SCRIPT_BLOCKED` | daemon gate `allow_script_execution` false | `python D:\Tools\reaper-daemon\setup\install.py --allow-script-execution`, then `reload_bridge` |
| renders blocked | `allow_audio_writes` false | `... install.py --allow-audio-writes` |
| render produced no file | output path or render prefs | check `workspace\renders`; SWS installed (auto-close safety) |
| A modal dialog appeared in REAPER and RMIM times out | MIDI import dialog / plugin UI / save prompt | close it; set REAPER "Import MIDI as in-project" once |
| `TIMEOUT` with `may_have_executed: true` | slow plugin load/render | do **not** blindly retry; `project_get_state` first |
| Padshop/Arturia presets list is empty | REAPER exposes no programs for them | save/export `.vstpreset` files; RMIM searches `Documents\VST3 Presets` |
| Notes differ after push | overlapping same-pitch notes trimmed by REAPER | expected (RMIM models it); if other differences: `verify_midi` details |
| Timbre profile `silent: true` | instrument offline, library missing, routing | load the plugin UI once (licence/library), re-run |
| Claude does not show RMIM | config not registered | `install.ps1 -RegisterClaudeDesktop`, restart Claude Desktop |
| Cubase DAWproject import empty MIDI tracks | Cubase limitation with plain MIDI tracks | use the MIDI file path; RMIM already writes instrument tracks |
