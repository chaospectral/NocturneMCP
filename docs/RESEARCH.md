# RESEARCH — environment audit and donor projects (2026-12-15)

## 1. Environment audit (machine `warpstorm`, Windows, live data)

Read through the REAPER bridge and the folder listings:

| Item | Finding | Source |
|---|---|---|
| REAPER | 7.86/x64, portable install at `D:\Tools\REAPER`, resource folder `D:\Users\amoon\AppData\Roaming\REAPER` | `GetAppVersion()`, `GetResourcePath()` |
| SWS | 2.14.0.7 | `CF_GetSWSVersion()` |
| js_ReaScriptAPI / ReaPack | not installed | API probe |
| Audio device | ASIO Fireface USB, 44.1 kHz, 128 samples | `GetAudioDeviceInfo` |
| MIDI inputs | Loupedeck Live, UCX MIDI 1/2, loopMIDI ports (NeoCP ×3, MusicAI Keys), Virtual MIDI Keyboard | `GetMIDIInputName` |
| reaper-daemon | `D:\Tools\reaper-daemon`, bridge running (heartbeat live), all gates open (audio writes, project save, scripts, prefs) | `bridge_config.json`, `heartbeat.json` |
| MusicAI MCP 1.1.0 | `D:\MusicAI` (Cubase/Scaler-focused, MIDI-file exchange, NeoCP adapter, 87 Cubase tools) | `capabilities` |
| Python on Windows | 3.12 (MusicAI lock file), MCP SDK 1.30 used there | `requirements.win.lock.txt` |
| Installed instruments (61) | HALion 7, HALion Sonic, Padshop, Retrologue, Groove Agent (+SE), Falcon (VST3 + VST2), Pigments, Omnisphere, Scaler 3, Arturia V Collection, ReaSynth/ReaSamplOmatic | `EnumInstalledFX` |
| Not installed | **EZdrummer 3** | `EnumInstalledFX` |
| Cubase 16 | not verifiable from here (no access to `C:\Program Files`); installer checks it | — |

## 2. Donor repositories (cloned and read, not judged by README)

| Repo | Exists | Licence | Lang | Transport to REAPER | Tools | Tests | Last commit |
|---|---|---|---|---|---|---|---|
| wretcher207/reaper-daemon | yes | MIT | Python + Lua | file queue (inbox/outbox), Lua in REAPER main thread, undo blocks, gates | ~60 commands + MCP | 59 test files (py + Lua) | 2026-12-15 |
| xDarkzx/Reaper-MCP | yes | Apache-2.0 | Python + Lua | file-based Lua IPC | 181–185 | 52 | 2026-12-12 |
| TwelveTake-Studios/reaper-mcp | yes | MIT | Python + Lua + JSFX analyzer | file-based bridge | 202–204 | 45 | 2026-12-14 |
| bonfire-systems/reaper-mcp | yes | MIT | Python | python-reapy (distant API, socket) | 61 | 41 (fake REAPER) | 2026-10-25 |
| mal0ware/Orpheus | yes | MIT | Python + Lua (+ML models) | Lua bridge + heartbeat; sheet sync | 94 | 108 | 2026-11-26 |
| cclawton/reascript-mcp | yes | **no licence file** (all rights reserved) | Python + Lua | live bridge macOS-only | 6 | 8 | 2026-12-15 |
| dschuler36/reaper-mcp-server | yes | MIT | Python | none (reads saved .RPP, read-only) | 4 | 8 | 2026-10-31 |
| bitwig/dawproject | yes | MIT | XSD/Java | — (exchange format) | — | 3 | 2025-07 |
| SatyrDiamond/DawVert | yes | **GPL-3.0** | Python | — (converter) | — | 1 | 2026-09 |

Further facts verified on the web: Cubase imports/exports DAWproject since 14.0.20 (Sound On Sound); Cubase 15/16 forum
reports show remaining gaps (CC64 lost on export, plain MIDI tracks not imported, automation partly). Cubase 16 was
released 2026-11-04/05 (Instrument Stacks, MIDI 2.0, stem separation).

## 3. Conclusions

* **One bridge:** reaper-daemon is installed, running, MIT, file-based (no ports), main-thread safe, wraps every change in
  an undo block, exposes real track/FX GUIDs, verifies note writes and has explicit risk gates. RMIM uses it as its single
  REAPER Bridge instead of running a second Lua bridge. RMIM adds its own REAPER-side op library (`lua/rmim_ops.lua`,
  executed through the daemon's `run_script`) for things the daemon has no verb for.
* Other servers are **not** run in parallel. Their code is not copied (Apache/MIT ideas only; nothing taken from the
  unlicensed or GPL projects). DawVert (GPL-3) may be used only as an external tool, never linked.
* MusicAI remains an independent server for Cubase; RMIM re-implements its theory in a typed, richer engine rather than
  importing it, so both can evolve separately.
* DAWproject is the only documented native interchange into Cubase: RMIM writes XSD-valid DAWproject files but reports the
  Cubase import as **not verified** until a real import test passes.
