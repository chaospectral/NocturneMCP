# Starts the gateway. stdio is normally launched by the MCP client itself; this is for manual checks / HTTP mode.
param([ValidateSet('stdio','http')]$Transport = 'stdio')
. (Join-Path $PSScriptRoot '_common.ps1')
$env:NOCTURNE_CONFIG = Join-Path $NOCTURNE_ROOT 'config\nocturne.json'
if ($Transport -eq 'http') {
  $p = Start-Process -FilePath $NOCTURNE_PY -ArgumentList '-m','nocturne.gateway.server','--transport','http' -PassThru -WindowStyle Hidden
  $p.Id | Set-Content (Join-Path $NOCTURNE_LOG 'server.pid'); Write-Ok "HTTP gateway pid $($p.Id) (127.0.0.1 only; requires http_enabled=true)"
} else { & $NOCTURNE_PY -m nocturne.gateway.server }
