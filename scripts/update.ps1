# Updates dependencies (and code when Nocturne is a git clone with a remote). Never touches Cubase, plug-ins or other MCP servers.
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'backup.ps1') | Out-Null
if (Test-Path (Join-Path $NOCTURNE_ROOT '.git')) {
  if (-not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Warn2 'git not found: code not updated, dependencies only' }
  else {
    Push-Location $NOCTURNE_ROOT
    try {
      $remote = & git remote
      Assert-ExitCode 'git remote'
      if ($remote) { & git pull --ff-only; Assert-ExitCode 'git pull' } else { Write-Ok 'local git history without a remote: nothing to pull' }
    } finally { Pop-Location }
  }
}
& $NOCTURNE_PY -m pip install -q -r (Join-Path $NOCTURNE_ROOT 'requirements.txt')
Assert-ExitCode 'installing requirements.txt'
& $NOCTURNE_PY -m pip install -q -e $NOCTURNE_ROOT
Assert-ExitCode 'installing nocturne'
& (Join-Path $PSScriptRoot 'health_check.ps1')
