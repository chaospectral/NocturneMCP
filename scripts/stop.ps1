. (Join-Path $PSScriptRoot '_common.ps1')
$pidFile = Join-Path $NOCTURNE_LOG 'server.pid'
if (Test-Path $pidFile) {
  $id = [int](Get-Content $pidFile -TotalCount 1)
  # Windows reuses process ids: stop it only if it still is the gateway
  $p = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
  if ($p -and $p.CommandLine -like '*nocturne.gateway*') { Stop-Process -Id $id; Write-Ok "stopped $id" } else { Write-Ok "gateway $id is no longer running" }
  Remove-Item $pidFile
} else { Write-Ok 'no HTTP gateway started by start.ps1' }
