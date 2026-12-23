# MCP_COMPARISON — donor matrix

Legend: ✔ present and seen in code · ◐ partial · ✘ absent · ? not verifiable without running it

| Criterion | reaper-daemon | Reaper-MCP (xDarkzx) | TwelveTake | bonfire | Orpheus | reascript-mcp | dschuler36 |
|---|---|---|---|---|---|---|---|
| Licence usable | MIT ✔ | Apache-2.0 ✔ | MIT ✔ | MIT ✔ | MIT ✔ | none ✘ | MIT ✔ |
| Windows 11 | ✔ (running here) | ✔ | ✔ | ◐ (reapy setup) | ✔ | ✘ live bridge macOS | ✔ (read-only) |
| Bridge reliability | file queue, atomic publish, heartbeat, stale triage, undo blocks | file IPC | file IPC | socket via reapy | Lua bridge + heartbeat | macOS only | n/a |
| Stable IDs (GUID) | ✔ track + FX GUIDs | ◐ | ◐ | ✘ indices | ◐ | ✔ GUID policy | ✔ track number + GUID |
| MIDI write/read | ✔ insert events, read notes, (ppq,pitch) addressed edits w/ confirmation | ✔ | ✔ | ✔ | ✔ beats-based | ◐ | read only |
| VST params | ✔ scan, formatted values, idents | ✔ | ✔ | ✔ | ◐ | ◐ | read only |
| Automation | ✔ FX param envelopes + transaction | ✔ | ✔ | ◐ | ◐ | ✘ | ✘ |
| Audio analysis | ◐ (needs Post Mortem) + verify loop | ◐ QC | ✔ JSFX analyzer | ✔ | ✔ (ML) | ✔ pyloudnorm/librosa | ✔ |
| Undo | ✔ per command / batch | ◐ | ◐ | ✘ | ◐ | ? | n/a |
| Read-after-write | ✔ (e.g. velocity/position confirmations) | ◐ | ◐ | ✘ | ◐ | ✔ "dispatch is not proof" | n/a |
| Tests | 59 files, Lua + Python | 52 | 45 | 41 (fake) | 108 | 8 | 8 |
| Music theory depth | drums/guitar DSL | chord shorthand | patterns | ✘ | theory module | hum→MIDI | ✘ |
| Reuse decision | **Bridge (as-is, unmodified)** | ideas only | ideas only | — | ideas (beats-not-ticks) | none (licence) | — |

Why not the 200-tool servers: they optimise DAW control breadth; RMIM's centre is musical content, and a single
verified bridge beats several competing ones. Tool count is not a quality criterion (RMIM exposes 56 direct tools +
discovery for 156 operations).
