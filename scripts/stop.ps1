. (Join-Path $PSScriptRoot '_common.ps1')
$pidFile = Join-Path $RMIM_LOG 'server.pid'
if (Test-Path $pidFile) { $id = Get-Content $pidFile; Stop-Process -Id $id -ErrorAction SilentlyContinue; Remove-Item $pidFile; Write-Ok "stopped $id" } else { Write-Ok 'no HTTP gateway started by start.ps1' }
