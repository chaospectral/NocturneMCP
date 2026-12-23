# RMIM plugin

Registers the locally installed RMIM MCP server (`{{RMIM_HOME}}`, installed by `scripts\install.ps1`) and a skill that
tells Claude how to work with it. Requirements: RMIM installed at `{{RMIM_HOME}}` with its `.venv`; REAPER with the
reaper-daemon bridge running for DAW operations. Configuration: `{{RMIM_HOME}}\config\rmim.json`.
