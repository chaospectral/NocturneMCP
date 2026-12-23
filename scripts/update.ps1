# Updates dependencies (and code when RMIM is a git clone with a remote). Never touches REAPER settings, plugins or other MCP servers.
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'backup.ps1') | Out-Null
if (Test-Path (Join-Path $RMIM_ROOT '.git')) {
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Warn2 'git not found: code not updated, dependencies only' }
  else {
    Push-Location $RMIM_ROOT
    try {
      $remote = & git remote
      Assert-ExitCode 'git remote'
      if ($remote) { & git pull --ff-only; Assert-ExitCode 'git pull' } else { Write-Ok 'local git history without a remote: nothing to pull' }
    } finally { Pop-Location }
  }
}
& $RMIM_PY -m pip install -q -r (Join-Path $RMIM_ROOT 'requirements.txt')
Assert-ExitCode 'installing requirements.txt'
& $RMIM_PY -m pip install -q -e $RMIM_ROOT
Assert-ExitCode 'installing rmim'
& (Join-Path $PSScriptRoot 'health_check.ps1')
