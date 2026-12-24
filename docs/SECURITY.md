# SECURITY

* Local by default: stdio; HTTP only with `http_enabled=true` and bound to this computer.
* No shell through musical tools. The bridge worker is a fixed script that gets its job as JSON.
* Writing is restricted to `allowed_dirs`, reading also to the library roots (`Config.check_path`).
* Inputs are checked against their schema. Project memory refuses values that look like secrets.
* Changes in the open Cubase project need `confirm=true`; they are read back.
* The installer needs no administrator rights and changes no licences, plug-ins or Cubase settings; client files are copied before they are changed.
