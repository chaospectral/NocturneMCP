# Nocturne MCP

A composition-first MCP server for **Cubase 16 Pro** on Windows 11: harmony, melody, counterpoint, arrangement, guitar parts, sequences and basses as patterns, work inside Scaler 3, measured sounds, mix checks.
The MCP client (Claude, Codex, ...) plans; Nocturne computes music locally and proves every change it makes in the open project.

```
MCP client --stdio--> Nocturne gateway (direct tools + nocturne_call for everything else)
                        |  composition, harmony, counterpoint, bass, rhythm, sequences, transitions, 14 styles
                        |  guitar engine (riffs, solos, key switches, Expression Map tables), guitar sound as audio
                        |  measured timbres, mix checks on exported stems, project memory (SQLite)
                        |--> NeoCP bridge (MIDI Remote + loopMIDI) --> the project open in Cubase: notes, patterns, plug-ins, faders
                        |--> window of Scaler 3
                        `--> files: MIDI, DAWproject, packages
```

## Quick start
```powershell
powershell -ExecutionPolicy Bypass -File D:\Tools\NocturneMCP\scripts\install.ps1 -DryRun
```
Shows what would be done. Without `-DryRun` it installs; `-RegisterClaudeDesktop` or `-RegisterVSCode` add the server to the client. Then for example:
*"Доработай открытый проект D:\...\Song.cpr: добавь контрапункт к мелодии в тактах 9–24."*

Docs: [руководство](docs/USER_GUIDE_RU.md) · [Scaler](docs/SCALER_GUIDE_RU.md) · [installation](docs/INSTALLATION.md) · [operations](docs/MCP_TOOLS.md) · [what is verified](docs/CAPABILITY_MATRIX.md) · [limits](docs/LIMITATIONS.md) · [Cubase formats](docs/CUBASE_EXPORT.md)

`src/nocturne/` package · `scripts/` install and maintenance · `setup/` installer for a new computer, Claude plug-in · `tests/` · `workspace/` projects, memory, exports (not versioned)

Fork of RMIM 0.9.0 without REAPER; see [CHANGELOG](docs/CHANGELOG.md). Licence: MIT ([dependencies](docs/THIRD_PARTY_LICENSES.md)).
