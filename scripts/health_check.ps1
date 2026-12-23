param([switch]$Quiet)
. (Join-Path $PSScriptRoot '_common.ps1')
$env:RMIM_CONFIG = Join-Path $RMIM_ROOT 'config\rmim.json'
if (-not (Test-Path $RMIM_PY)) { Write-Bad 'venv missing: run install.ps1'; exit 1 }
$code = @'
import json, sys
from rmim.config import Config
from rmim.service_ext import RMIMServiceExt
c = Config.load()
s = RMIMServiceExt(c)
out = {"python": sys.version.split()[0], "workspace": str(c.ws), "daemon": c.reaper_daemon_root}
out["bridge"] = s.bridge.health() if s.bridge else {"connected": False}
if out["bridge"].get("connected"):
    try:
        info = s.bridge.lua("project_info")
        out["reaper_project_tracks"] = len(info.get("tracks", []))
        out["lua_ops"] = "ok"
    except Exception as e:
        out["lua_ops"] = f"FAILED: {e}"
try:
    import mido; out["midi_inputs_python"] = mido.get_input_names()
except Exception as e:
    out["midi_inputs_python"] = f"unavailable ({type(e).__name__}); REAPER-side device listing is used instead"
print(json.dumps(out, indent=1, default=str))
'@
$tmp = Join-Path $RMIM_LOG 'health_check.py'
Write-Utf8NoBom $tmp $code
$res = & $RMIM_PY $tmp
Write-Utf8NoBom (Join-Path $RMIM_LOG 'health.json') ($res -join "`n")
if (-not $Quiet) { $res } else { Write-Ok "health -> $(Join-Path $RMIM_LOG 'health.json')" }
