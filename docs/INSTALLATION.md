# Installation

Needs Windows 10/11 and Python 3.10–3.14 (no administrator rights). For work in the open project also Cubase 16 Pro and the bridge (below).

## 1. Install
```powershell
powershell -ExecutionPolicy Bypass -File D:\Tools\NocturneMCP\scripts\install.ps1 -DryRun
```
```powershell
powershell -ExecutionPolicy Bypass -File D:\Tools\NocturneMCP\scripts\install.ps1
```
Makes `.venv`, writes `config\nocturne.json` (existing values stay, a copy is kept), client snippets in `config\clients`, runs the tests. RMIM, Cubase, plug-ins, licences and MusicAI are not touched: Nocturne has its own folder, server name and settings.

## 2. Connect a client
* **Claude Desktop**: `-RegisterClaudeDesktop`, or the plug-in `nocturne.plugin`; restart the app.
* **VS Code**: opening the folder is enough (`.vscode\mcp.json`); for all folders `-RegisterVSCode`.
* **Claude Code**: the line in `config\clients\claude_code.txt`. **Codex**: `config\clients\codex_config.toml`.

RMIM and Nocturne can both be registered. They offer tools with the same names, so switch one of them off in a chat to save context and avoid mix-ups.

## 3. The bridge («Мост»)
The open project is reached through NeoCP, which MusicAI installs: loopMIDI with the ports `NeoCP to Cubase`, `NeoCP from Cubase`, `NeoCP Notes`, and in Cubase *Studio > MIDI Remote Manager* the controller `NeoCP - Bridge`, enabled. Nocturne looks for its Python in
`D:\MusicAI\servers\cubase\.venv` or takes `cubase_bridge_python` from the configuration. MusicAI must not be connected to Cubase at the same moment. Without the bridge everything except the open project works.

## 4. Check, update, remove
```powershell
D:\Tools\NocturneMCP\scripts\health_check.ps1
```
`doctor.ps1` also runs all tests, `update.ps1` updates after a backup, `backup.ps1 -Destination ...` saves configuration, projects and memory, `uninstall.ps1` removes the environment and the client entries; the workspace stays. Restart the clients after an update.

## A new computer
`setup\package\make_setup.cmd` builds `Nocturne_Setup.zip` (Nocturne and MusicAI, without personal data). There: `install.cmd -DryRun`, then `install.cmd`.
