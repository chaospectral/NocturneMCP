# Installation

## From scratch on a new computer (one command)
Copy `RMIM_Setup.zip`, extract it anywhere and run `install.cmd` (double-click, or `install.cmd -InstallRoot D:\Tools -Yes`).
It installs what is missing — Python 3.12, Git, REAPER, SWS, reaper-daemon — then RMIM, MusicAI and the Claude plugins for
the chosen folder. `install.cmd -DryRun` only checks and prints the plan. Details: `README_RU.txt` in the archive,
script: `setup/bootstrap.ps1`. Rebuild the archive from an installed machine: `setup/package/make_setup.cmd`.


Prerequisites already present on `warpstorm`: REAPER 7.86 (`D:\Tools\REAPER`), SWS, reaper-daemon (`D:\Tools\reaper-daemon`,
bridge running, gates open), Python 3.12.

## 1. Install
```powershell
cd D:\Tools\RMIM
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 -RegisterClaudeDesktop
```
What it does (no admin rights): checks Windows/Python/Git/REAPER/Cubase/user folders/VST3 plugins/existing MCP servers;
creates `.venv`; installs dependencies; writes `config\rmim.json` (existing settings are kept, a backup is made);
writes client snippets to `config\clients\`; with `-RegisterClaudeDesktop` merges an `rmim` entry into
`%APPDATA%\Claude\claude_desktop_config.json` (backup kept); builds the gateway; runs the tests; writes
`workspace\logs\install_report.json`. Existing components (REAPER, reaper-daemon, MusicAI, plugins, licences) are not changed.

## 2. Connect clients
* **Claude Desktop**: `-RegisterClaudeDesktop` or copy `config\clients\claude_desktop.json`; restart Claude Desktop.
* **VS Code**: opening the RMIM folder is enough (`.vscode\mcp.json`). For all folders run `install.ps1 -RegisterVSCode -SkipTests`: it adds
  `rmim` to the user file `mcp.json` (backup kept, other servers untouched). Then *MCP: List Servers* › rmim › *Start*. If `mcp.json` has
  comments, it is left unchanged: copy the entry from `config\clients\vscode_mcp.json`.
* **Claude Code**: run the line in `config\clients\claude_code.txt`.
* **Codex**: append `config\clients\codex_config.toml` to `%USERPROFILE%\.codex\config.toml`.
* **ChatGPT**: needs a remote MCP endpoint over HTTPS; RMIM's HTTP mode binds to 127.0.0.1 only and is off by default.
  Exposing it publicly is a deliberate decision (tunnel + auth) not made by the installer.

## 3. Check
```powershell
.\scripts\health_check.ps1          # bridge + Lua ops + MIDI
.\scripts\doctor.ps1 -ReaperRoundTrip  # unit tests + real REAPER integration tests in a new project tab
```
reaper-daemon gates RMIM needs: `allow_script_execution` and `allow_audio_writes` (both already true here).

## 4. Update, backup, uninstall
```powershell
.\scripts\update.ps1                          # backup, git pull (only with a remote), dependencies, check
.\scripts\backup.ps1 -Destination E:\Backups   # config, projects, memory; REAPER projects and audio are not included
.\scripts\uninstall.ps1                       # venv and client entries; the workspace stays
```
Restart the MCP clients after an update: running servers keep the old code.
