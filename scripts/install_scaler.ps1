# Switches on the Scaler Intelligence Engine (SIE) in this RMIM folder: checks, backup, missing settings only, self-test, diagnosis.
# -DryRun shows every step and changes nothing. Never touched: Scaler, Cubase, REAPER, plug-ins, MCP client settings, existing values in config.
param([switch]$DryRun, [switch]$SkipTests, [string]$ConfigPath)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $ConfigPath) { $ConfigPath = Join-Path $RMIM_ROOT 'config\rmim.json' }
$code = @('src', 'scripts', 'setup', 'docs', 'tools', 'tests', 'pyproject.toml', 'requirements.txt') | ForEach-Object { Join-Path $RMIM_ROOT $_ } | Where-Object { Test-Path $_ }
function Step([string]$What, [scriptblock]$Do) { if ($DryRun) { Write-Host "  [dry-run] $What" -ForegroundColor DarkGray } else { Write-Step $What; & $Do } }

Write-Step 'Checks (read only)'
if (-not (Test-Path $RMIM_PY)) { throw "RMIM is not installed here ($RMIM_PY is missing); run scripts\install.ps1 first" }
foreach ($f in 'ops.py', 'adapter.py', 'session.py', 'uia_worker.ps1', 'midi_worker.py') {
  if (-not (Test-Path (Join-Path $RMIM_ROOT "src\rmim\scaler\$f"))) { throw "src\rmim\scaler\$f is missing: this is not a complete SIE version" }
}
$where = & $RMIM_PY -c "import rmim, pathlib; print(pathlib.Path(rmim.__file__).resolve().parents[2])"
Assert-ExitCode 'importing rmim'
if ($where -ne $RMIM_ROOT) { throw "Python of this folder loads RMIM from $where; nothing was changed" }
Write-Ok "RMIM is loaded from $RMIM_ROOT"
$before = $(if (Test-Path $ConfigPath) { [IO.File]::ReadAllText($ConfigPath) } else { $null })
if ($null -ne $before) { [void](Read-JsonFile $ConfigPath); Write-Ok "configuration is valid: $ConfigPath" }

$player = 'D:\MusicAI\servers\cubase\.venv\Scripts\python.exe'
$have = $(if ($null -ne $before) { (Read-JsonFile $ConfigPath).cubase_bridge_python } else { $null })
$archive = Join-Path $RMIM_ROOT ("workspace\backups\rmim_code_{0}.zip" -f (Get-Date -Format yyyyMMdd-HHmmss))
Step "Backup of settings and data (scripts\backup.ps1)" { & (Join-Path $PSScriptRoot 'backup.ps1') | Out-Null }
Step "Backup of the program: $archive" {
  & $RMIM_PY (Join-Path $PSScriptRoot 'code_archive.py') $archive
  Assert-ExitCode 'program backup'
}
if (-not $have -and (Test-Path $player)) {
  Step "Config: add the missing value cubase_bridge_python = $player (MIDI player)" { Merge-RmimConfig $ConfigPath @{ cubase_bridge_python = $player } @() }
} else { Write-Ok $(if ($have) { "MIDI player already set: $have" } else { 'no Python with python-rtmidi found: planning works, exact voices cannot be recorded' }) }
Step 'Folder workspace\scaler' { New-Item -ItemType Directory -Force (Join-Path $RMIM_ROOT 'workspace\scaler') | Out-Null }

try {
  Write-Step 'Operations'
  & $RMIM_PY -c "import tempfile; from rmim.config import Config; from rmim.gateway.server import build; from rmim import registry; build(Config(workspace=tempfile.mkdtemp())); n=[k for k in registry.REGISTRY if k.startswith('scaler_')]; assert 'scaler_compose' in n and len(n) >= 36, n; print('  %d operations of RMIM, %d of them scaler_*' % (len(registry.REGISTRY), len(n)))"
  Assert-ExitCode 'loading the server'
  if ($DryRun -or $SkipTests) { Write-Host '  tests: not run' -ForegroundColor DarkGray }
  else {
    Write-Step 'Self-test without Scaler (about 20 s)'
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('sie_' + [guid]::NewGuid().ToString('N'))
    & $RMIM_PY -m pytest (Join-Path $RMIM_ROOT 'tests\test_061_scaler_live.py') -q -p no:cacheprovider --basetemp $tmp
    Assert-ExitCode 'self-test'
  }
} catch {
  if (-not $DryRun -and $null -ne $before) { Write-Utf8NoBom $ConfigPath $before; Write-Warn2 'the configuration was put back as it was' }
  throw
}
Write-Step 'Diagnosis (read only)'
& $RMIM_PY -m rmim.scaler.doctor
if ($DryRun) { Write-Ok 'dry-run finished: nothing was changed' }
else { Write-Ok "ready. Restart the MCP client so that it loads the new operations. Way back: scripts\rollback_scaler.ps1 -Archive `"$archive`"" }
exit 0