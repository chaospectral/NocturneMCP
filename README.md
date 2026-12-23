# RMIM — REAPER Music Intelligence MCP

A composition-first MCP server for REAPER on Windows 11, with editable export to Cubase 16 Pro.
The MCP client (Claude, Codex, …) plans; RMIM computes music locally (harmony, melody, counterpoint, arrangement,
timbre-aware writing, audio analysis) and drives REAPER through one verified bridge (reaper-daemon).

```
MCP client ──stdio──► RMIM Gateway (56 tools + rmim_call → 156 ops)
                          │  Composition / Harmony / Melody / Counterpoint / Bass / Rhythm / Sequencer
                          │  Arrangement / Transitions / Modulation / Styles (14)
                          │  Sound Design + TimbreProfiles  ◄── Audio Intelligence (BS.1770, spectra, ADSR, masking)
                          │  Verification · Transactions · Project Memory (SQLite) · Cubase Export (+DAWproject)
                          ▼
             reaper-daemon file bridge ──► REAPER (Lua, main thread, undo blocks)  + lua/rmim_ops.lua
```

## Quick start (Windows)

```powershell
cd D:\Tools\RMIM
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -RegisterClaudeDesktop
```
Restart Claude Desktop, then ask, for example: *"Сочини Dark Ambient на 64 такта в D фригийском, 60 BPM, с дроном, хором и
ритуальной перкуссией; перенеси в REAPER и экспортируй для Cubase."*

Docs: `docs/INSTALLATION.md`, `docs/USER_GUIDE_RU.md` (руководство и библиотека промптов), `docs/MCP_TOOLS.md`,
`docs/CAPABILITY_MATRIX.md` (what is verified), `docs/LIMITATIONS.md`, `docs/CUBASE_EXPORT.md`, `docs/FINAL_REPORT_RU.md`.

## Layout
`src/rmim/` package · `lua/rmim_ops.lua` REAPER-side ops · `jsfx/RMIM_ScaleMapper.jsfx` live scale lock / white keys ·
`scripts/*.ps1` install & maintenance · `tests/` (unit + REAPER integration) · `workspace/` projects, memory, renders, exports.

Licence: MIT (see docs/THIRD_PARTY_LICENSES.md for dependencies).
