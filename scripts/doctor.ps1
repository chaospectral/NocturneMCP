# Diagnostics: environment, bridge to Cubase (reads only, Cubase may be open or closed), all tests.
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'health_check.ps1')
$env:NOCTURNE_CONFIG = Join-Path $NOCTURNE_ROOT 'config\nocturne.json'
Push-Location $NOCTURNE_ROOT
try { & $NOCTURNE_PY -m pytest -q -p no:cacheprovider } finally { Pop-Location }
