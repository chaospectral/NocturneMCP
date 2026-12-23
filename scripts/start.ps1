# Starts the gateway. stdio is normally launched by the MCP client itself; this is for manual checks / HTTP mode.
param([ValidateSet('stdio','http')]$Transport = 'stdio')
. (Join-Path $PSScriptRoot '_common.ps1')
$env:RMIM_CONFIG = Join-Path $RMIM_ROOT 'config\rmim.json'
if ($Transport -eq 'http') {
  $p = Start-Process -FilePath $RMIM_PY -ArgumentList '-m','rmim.gateway.server','--transport','http' -PassThru -WindowStyle Hidden
  $p.Id | Set-Content (Join-Path $RMIM_LOG 'server.pid'); Write-Ok "HTTP gateway pid $($p.Id) (127.0.0.1 only; requires http_enabled=true)"
} else { & $RMIM_PY -m rmim.gateway.server }
