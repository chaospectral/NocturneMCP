<#
.SYNOPSIS  Nocturne installer (idempotent, no admin rights). Run from PowerShell:  .\scripts\install.ps1
.PARAMETER RegisterClaudeDesktop  Merge an "nocturne" entry into Claude Desktop's config (a backup is written first).
.PARAMETER RegisterVSCode  Merge an "nocturne" entry into the VS Code user file mcp.json (a backup is written first).
.PARAMETER SkipTests  Skip the diagnostic test run.
.PARAMETER DryRun  Only look and say what would be done. An RMIM installation next to it is never touched: other folder, other server name, other settings.
#>
param([switch]$RegisterClaudeDesktop, [switch]$RegisterVSCode, [switch]$SkipTests, [switch]$Reinstall, [switch]$DryRun)
. (Join-Path $PSScriptRoot '_common.ps1')
$report = [ordered]@{ started = (Get-Date).ToString('s'); root = $NOCTURNE_ROOT }

Write-Step '1. Windows'
$os = Get-CimInstance Win32_OperatingSystem
$report.windows = "$($os.Caption) $($os.Version)"; Write-Ok $report.windows

Write-Step '2-3. Python'
$py = Find-Python
if (-not $py) { Write-Bad 'Python 3.10-3.14 not found. Install from python.org (no admin needed: "Install for me only").'; exit 1 }
$report.python = $py; Write-Ok "$($py.Path) ($($py.Version))"

Write-Step '4. Git (optional)'
$git = Get-Command git -ErrorAction SilentlyContinue
$report.git = $(if ($git) { (& git --version) } else { 'not found (only needed for update.ps1 from a git clone)' }); Write-Ok $report.git

Write-Step '5. Cubase'
$cub = @(Find-Cubase); $report.cubase = $cub
if ($cub.Count) { $cub | ForEach-Object { Write-Ok "$($_.Name) $($_.Version)" } } else { Write-Warn2 'Cubase not found in Program Files\Steinberg (export still works)' }

Write-Step '6. Libraries'
$report.library_roots = @(@('D:\','Z:\') | Where-Object { Test-Path $_ })
Write-Ok "library roots: $($report.library_roots -join ', ')"

Write-Step '7. Key plugins (VST3)'
$vst3 = "$env:CommonProgramFiles\VST3"
$want = 'HALion 7','Padshop','Falcon','Pigments','Omnisphere','Scaler 3','Groove Agent','EZdrummer'
$found = @{}
foreach ($w in $want) { $hit = Get-ChildItem $vst3 -Recurse -Filter "$w*.vst3" -ErrorAction SilentlyContinue | Select-Object -First 1; $found[$w] = $(if ($hit) { $hit.FullName } else { $null }) }
$report.plugins = $found
$found.GetEnumerator() | ForEach-Object { if ($_.Value) { Write-Ok "$($_.Key)" } else { Write-Warn2 "$($_.Key) not found" } }

Write-Step '8. Bridge to Cubase'
$bridge = Find-CubaseBridge; $report.cubase_bridge = $bridge
if ($bridge) { Write-Ok "NeoCP bridge: $bridge" } else { Write-Warn2 'no bridge (it comes with MusicAI): composing, guitar, audio checks and MIDI/DAWproject files work; the open Cubase project cannot be read or changed' }

$cfgPath = Join-Path $NOCTURNE_ROOT 'config\nocturne.json'
if ($DryRun) {
  Write-Step 'Dry run: nothing is installed or written'
  Write-Host "  [dry-run] Python environment: $(if (Test-Path $NOCTURNE_PY) { 'exists, packages would be brought up to date' } else { "would be made in $NOCTURNE_VENV" })"
  Write-Host "  [dry-run] $cfgPath $(if (Test-Path $cfgPath) { 'exists: values are kept, only missing ones added' } else { 'would be written' })"
  if ($RegisterClaudeDesktop) { Get-ClaudeConfigPaths | Where-Object { Test-Path $_ } | ForEach-Object { Write-Host "  [dry-run] entry 'nocturne' in $_ (with a copy of the file before)" } }
  if ($RegisterVSCode) { Get-VSCodeMcpPaths | ForEach-Object { Write-Host "  [dry-run] entry 'nocturne' in $_ (with a copy of the file before)" } }
  exit 0
}

Write-Step '9-10. Python environment + dependencies'
if ($Reinstall -and (Test-Path $NOCTURNE_VENV)) { Remove-Item -Recurse -Force $NOCTURNE_VENV }
if (-not (Test-Path $NOCTURNE_PY)) { & $py.Path -m venv $NOCTURNE_VENV; Write-Ok 'venv created' } else { Write-Ok 'venv exists' }
& $NOCTURNE_PY -m pip install --upgrade pip -q
Assert-ExitCode 'pip upgrade'
& $NOCTURNE_PY -m pip install -q -r (Join-Path $NOCTURNE_ROOT 'requirements.txt')
Assert-ExitCode 'installing requirements.txt'
& $NOCTURNE_PY -m pip install -q -e $NOCTURNE_ROOT
Assert-ExitCode 'installing nocturne'
Write-Ok (& $NOCTURNE_PY -c "import nocturne, mcp, numpy, scipy, mido, soundfile; print('imports ok; mcp', __import__('importlib.metadata').metadata.version('mcp'))")

Write-Step '11. Configuration'
New-Item -ItemType Directory -Force -Path (Split-Path $cfgPath) | Out-Null
$conf = [ordered]@{ home = $NOCTURNE_ROOT; workspace = (Join-Path $NOCTURNE_ROOT 'workspace'); allowed_dirs = @((Join-Path $NOCTURNE_ROOT 'workspace'), "$HOME\Music", "$HOME\Documents");
  library_roots = $report.library_roots; http_enabled = $false; http_host = '127.0.0.1'; http_port = 8765; cubase_bridge_python = $bridge }
# Settings the user already has are kept; only the path of this installation is renewed, and a bridge that is gone.
$refresh = @('home')
if (Test-Path $cfgPath) { $old = (Read-JsonFile $cfgPath).cubase_bridge_python; if ($bridge -and (-not $old -or -not (Test-Path $old))) { $refresh += 'cubase_bridge_python' } }
Merge-NocturneConfig $cfgPath $conf $refresh
Write-Ok "config -> $cfgPath (existing settings kept)"

Write-Step '12. MCP client configuration'
$clientDir = Join-Path $NOCTURNE_ROOT 'config\clients'; New-Item -ItemType Directory -Force -Path $clientDir | Out-Null
$entry = @{ command = $NOCTURNE_PY; args = @('-m','nocturne.gateway.server'); env = @{ NOCTURNE_CONFIG = $cfgPath } }
Write-Utf8NoBom (Join-Path $clientDir 'claude_desktop.json') (@{ mcpServers = @{ nocturne = $entry } } | ConvertTo-Json -Depth 6)
Write-Utf8NoBom (Join-Path $clientDir 'claude_code.txt') "claude mcp add nocturne --env NOCTURNE_CONFIG=`"$cfgPath`" -- `"$NOCTURNE_PY`" -m nocturne.gateway.server"
Write-Utf8NoBom (Join-Path $clientDir 'codex_config.toml') @"
[mcp_servers.nocturne]
command = '$NOCTURNE_PY'
args = ['-m', 'nocturne.gateway.server']
env = { NOCTURNE_CONFIG = '$cfgPath' }
"@
$vsEntry = [ordered]@{ type = 'stdio'; command = $NOCTURNE_PY; args = @('-m','nocturne.gateway.server'); env = @{ NOCTURNE_CONFIG = $cfgPath } }
Write-Utf8NoBom (Join-Path $clientDir 'vscode_mcp.json') (@{ servers = @{ nocturne = $vsEntry } } | ConvertTo-Json -Depth 6)
Write-Ok "client snippets -> $clientDir"
if ($RegisterVSCode) {
  $vs = @(Get-VSCodeMcpPaths)
  if (-not $vs.Count) { Write-Warn2 'VS Code user folder not found; use config\clients\vscode_mcp.json'; $report.vscode = 'not found' }
  foreach ($f in $vs) {
    try { Set-McpEntry $f 'servers' $vsEntry; Write-Ok "registered in $f. In VS Code: MCP: List Servers > nocturne > Start."; $report.vscode = $f }
    catch { Write-Warn2 "$_"; $report.vscode = "failed: $_" }
  }
}
if ($RegisterClaudeDesktop) {
  $cands = @(Get-ClaudeConfigPaths)
  $existing = @($cands | Where-Object { Test-Path $_ })
  if ($existing.Count -eq 0) {
    $dirs = @($cands | Where-Object { Test-Path (Split-Path $_) })
    $existing = $dirs
  }
  if ($existing.Count -eq 0) {
    Write-Warn2 "Claude Desktop config folder not found (looked in: $($cands -join '; ')). Add the entry from config\clients\claude_desktop.json via Claude Desktop > Settings > Developer > Edit Config."
    $report.claude_desktop = 'not found'
  } else {
    foreach ($cd in $existing) {
      try {
        Set-McpEntry $cd 'mcpServers' $entry
        Write-Ok "registered in $cd (backup kept). Restart Claude Desktop."
        $report.claude_desktop = $cd
      } catch { Write-Warn2 "could not register in ${cd}: $_" }
    }
  }
}

Write-Step '13. Diagnostics'
$env:NOCTURNE_CONFIG = $cfgPath
Write-Utf8NoBom (Join-Path $NOCTURNE_LOG 'tools.json') ((& $NOCTURNE_PY -m nocturne.gateway.server --list-tools) -join "`n")
Write-Ok "gateway builds: $((Get-Content (Join-Path $NOCTURNE_LOG 'tools.json') -Raw | ConvertFrom-Json).total_operations) operations"
if (-not $SkipTests) {
  Push-Location $NOCTURNE_ROOT
  $out = & $NOCTURNE_PY -m pytest -q -p no:cacheprovider
  $report.tests_ok = ($LASTEXITCODE -eq 0)
  Pop-Location
  Write-Utf8NoBom (Join-Path $NOCTURNE_LOG 'pytest_install.txt') ($out -join "`n")
  $out | Select-Object -Last 3
  if ($report.tests_ok) { Write-Ok 'tests passed' } else { Write-Bad 'tests FAILED: see workspace\logs\pytest_install.txt' }
}
& (Join-Path $PSScriptRoot 'health_check.ps1') -Quiet
$report.finished = (Get-Date).ToString('s')
Write-Utf8NoBom (Join-Path $NOCTURNE_LOG 'install_report.json') ($report | ConvertTo-Json -Depth 6)
Write-Step "Done. Report: $(Join-Path $NOCTURNE_LOG 'install_report.json')"
