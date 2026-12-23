# Deep diagnostics: environment, bridge gates, REAPER round trip (MIDI write/read in a scratch tab), render+analysis, export.
param([switch]$ReaperRoundTrip)
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'health_check.ps1')
$env:RMIM_CONFIG = Join-Path $RMIM_ROOT 'config\rmim.json'
Push-Location $RMIM_ROOT
& $RMIM_PY -m pytest -q -p no:cacheprovider
if ($ReaperRoundTrip) { & $RMIM_PY -m pytest -q -p no:cacheprovider -m reaper tests/test_reaper_integration.py }
Pop-Location
