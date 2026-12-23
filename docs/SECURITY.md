# SECURITY

* Local by default: stdio transport; HTTP only when `http_enabled=true` and bound to loopback (refuses other hosts).
* No shell execution through musical tools. REAPER-side code is the reviewed `lua/rmim_ops.lua`; a few fixed Lua
  snippets (device list, routing, JSFX install) are embedded in the server, none built from user text.
* File operations are restricted to `allowed_dirs` (+ read-only library roots D:\ and Z:\); `Config.check_path`.
* Inputs are schema-validated (pydantic) before execution; tool errors return structured codes, never stack traces.
* Project memory refuses values that look like secrets (tokens, keys, licence serials). Logs never contain tokens.
* Third-party README/metadata/preset names are treated as data. RMIM does not run scripts from other repositories.
* reaper-daemon's `auth_token` is honoured automatically if you enable it in `bridge_config.json`.
* Installer: no admin rights, no changes to iLok/licences/plugins/REAPER prefs; Claude Desktop config is backed up first.
