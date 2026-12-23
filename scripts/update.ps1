# Updates dependencies (and code when RMIM is a git clone). Never touches REAPER settings, plugins or other MCP servers.
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'backup.ps1')
if (Test-Path (Join-Path $RMIM_ROOT '.git')) { Push-Location $RMIM_ROOT; git pull --ff-only; Pop-Location }
& $RMIM_PY -m pip install -q -r (Join-Path $RMIM_ROOT 'requirements.txt'); & $RMIM_PY -m pip install -q -e $RMIM_ROOT
$res = Get-ReaperResourcePath; if ($res) { Copy-Item (Join-Path $RMIM_ROOT 'jsfx\RMIM_ScaleMapper.jsfx') (Join-Path $res 'Effects\RMIM') -Force }
& (Join-Path $PSScriptRoot 'health_check.ps1')
