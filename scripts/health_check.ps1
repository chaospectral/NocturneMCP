param([switch]$Quiet)
. (Join-Path $PSScriptRoot '_common.ps1')
$env:NOCTURNE_CONFIG = Join-Path $NOCTURNE_ROOT 'config\nocturne.json'
if (-not (Test-Path $NOCTURNE_PY)) { Write-Bad 'venv missing: run install.ps1'; exit 1 }
$code = @'
import json, sys
from nocturne.config import Config
from nocturne.service_ext import NocturneServiceExt
c = Config.load()
s = NocturneServiceExt(c)
out = {"python": sys.version.split()[0], "workspace": str(c.ws), "cubase_bridge": s.project_get_capabilities(check_cubase=True)["cubase_bridge"]}
print(json.dumps(out, indent=1, default=str))
'@
$tmp = Join-Path $NOCTURNE_LOG 'health_check.py'
Write-Utf8NoBom $tmp $code
$res = & $NOCTURNE_PY $tmp
Write-Utf8NoBom (Join-Path $NOCTURNE_LOG 'health.json') ($res -join "`n")
if (-not $Quiet) { $res } else { Write-Ok "health -> $(Join-Path $NOCTURNE_LOG 'health.json')" }
