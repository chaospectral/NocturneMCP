# Switches on the Scaler Intelligence Engine (SIE) in this Nocturne folder: checks, backup, missing settings only, self-test, diagnosis.
# Since 1.10.0 the operations are off by default; this script sets scaler_enabled = true in config\nocturne.json. Off again: set it to false there.
# -DryRun shows every step and changes nothing. Never touched: Scaler, Cubase, plug-ins, MCP client settings, other existing values in config.
param([switch]$DryRun, [switch]$SkipTests, [string]$ConfigPath)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $ConfigPath) { $ConfigPath = Join-Path $NOCTURNE_ROOT 'config\nocturne.json' }
$code = @('src', 'scripts', 'setup', 'docs', 'tools', 'tests', 'pyproject.toml', 'requirements.txt') | ForEach-Object { Join-Path $NOCTURNE_ROOT $_ } | Where-Object { Test-Path $_ }
function Step([string]$What, [scriptblock]$Do) { if ($DryRun) { Write-Host "  [dry-run] $What" -ForegroundColor DarkGray } else { Write-Step $What; & $Do } }

Write-Step 'Checks (read only)'
if (-not (Test-Path $NOCTURNE_PY)) { throw "Nocturne is not installed here ($NOCTURNE_PY is missing); run scripts\install.ps1 first" }
foreach ($f in 'ops.py', 'adapter.py', 'session.py', 'uia_worker.ps1', 'midi_worker.py') {
  if (-not (Test-Path (Join-Path $NOCTURNE_ROOT "src\nocturne\scaler\$f"))) { throw "src\nocturne\scaler\$f is missing: this is not a complete SIE version" }
}
$where = & $NOCTURNE_PY -c "import nocturne, pathlib; print(pathlib.Path(nocturne.__file__).resolve().parents[2])"
Assert-ExitCode 'importing nocturne'
if ($where -ne $NOCTURNE_ROOT) { throw "Python of this folder loads Nocturne from $where; nothing was changed" }
Write-Ok "Nocturne is loaded from $NOCTURNE_ROOT"
$before = $(if (Test-Path $ConfigPath) { [IO.File]::ReadAllText($ConfigPath) } else { $null })
if ($null -ne $before) { [void](Read-JsonFile $ConfigPath); Write-Ok "configuration is valid: $ConfigPath" }

$player = 'D:\MusicAI\servers\cubase\.venv\Scripts\python.exe'
$have = $(if ($null -ne $before) { (Read-JsonFile $ConfigPath).cubase_bridge_python } else { $null })
$archive = Join-Path $NOCTURNE_ROOT ("workspace\backups\nocturne_code_{0}.zip" -f (Get-Date -Format yyyyMMdd-HHmmss))
Step "Backup of settings and data (scripts\backup.ps1)" { & (Join-Path $PSScriptRoot 'backup.ps1') | Out-Null }
Step "Backup of the program: $archive" {
  & $NOCTURNE_PY (Join-Path $PSScriptRoot 'code_archive.py') $archive
  Assert-ExitCode 'program backup'
}
if (-not $have -and (Test-Path $player)) {
  Step "Config: add the missing value cubase_bridge_python = $player (MIDI player)" { Merge-NocturneConfig $ConfigPath @{ cubase_bridge_python = $player } @() }
} else { Write-Ok $(if ($have) { "MIDI player already set: $have" } else { 'no Python with python-rtmidi found: planning works, exact voices cannot be recorded' }) }
Step 'Config: scaler_enabled = true' { Merge-NocturneConfig $ConfigPath @{ scaler_enabled = $true } @('scaler_enabled') }
Step 'Folder workspace\scaler' { New-Item -ItemType Directory -Force (Join-Path $NOCTURNE_ROOT 'workspace\scaler') | Out-Null }

try {
  Write-Step 'Operations'
  & $NOCTURNE_PY -c "import tempfile; from nocturne.config import Config; from nocturne.gateway.server import build; from nocturne import registry; build(Config(workspace=tempfile.mkdtemp(), scaler_enabled=True)); n=[k for k in registry.REGISTRY if k.startswith('scaler_')]; assert 'scaler_compose' in n and len(n) >= 36, n; print('  %d operations of Nocturne, %d of them scaler_*' % (len(registry.REGISTRY), len(n)))"
  Assert-ExitCode 'loading the server'
  if ($DryRun -or $SkipTests) { Write-Host '  tests: not run' -ForegroundColor DarkGray }
  else {
    Write-Step 'Self-test without Scaler (about 20 s)'
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('sie_' + [guid]::NewGuid().ToString('N'))
    & $NOCTURNE_PY -m pytest (Join-Path $NOCTURNE_ROOT 'tests\test_061_scaler_live.py') -q -p no:cacheprovider --basetemp $tmp
    Assert-ExitCode 'self-test'
  }
} catch {
  if (-not $DryRun -and $null -ne $before) { Write-Utf8NoBom $ConfigPath $before; Write-Warn2 'the configuration was put back as it was' }
  throw
}
Write-Step 'Diagnosis (read only)'
& $NOCTURNE_PY -m nocturne.scaler.doctor
if ($DryRun) { Write-Ok 'dry-run finished: nothing was changed' }
else { Write-Ok "ready. Restart the MCP client so that it loads the new operations. Way back: scripts\rollback_scaler.ps1 -Archive `"$archive`"" }
exit 0