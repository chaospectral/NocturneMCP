<#
.SYNOPSIS  RMIM installer (idempotent, no admin rights). Run from PowerShell:  .\scripts\install.ps1
.PARAMETER RegisterClaudeDesktop  Merge an "rmim" entry into Claude Desktop's config (a backup is written first).
.PARAMETER RegisterVSCode  Merge an "rmim" entry into the VS Code user file mcp.json (a backup is written first).
.PARAMETER SkipTests  Skip the diagnostic test run.
#>
param([switch]$RegisterClaudeDesktop, [switch]$RegisterVSCode, [switch]$SkipTests, [switch]$Reinstall)
. (Join-Path $PSScriptRoot '_common.ps1')
$report = [ordered]@{ started = (Get-Date).ToString('s'); root = $RMIM_ROOT }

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

Write-Step '5. REAPER'
$reaper = Find-Reaper
if ($reaper) { $report.reaper = @{ exe = $reaper; version = (Get-Item $reaper).VersionInfo.ProductVersion }; Write-Ok "$reaper $($report.reaper.version)" } else { Write-Warn2 'REAPER not found' }

Write-Step '6. Cubase'
$cub = @(Find-Cubase); $report.cubase = $cub
if ($cub.Count) { $cub | ForEach-Object { Write-Ok "$($_.Name) $($_.Version)" } } else { Write-Warn2 'Cubase not found in Program Files\Steinberg (export still works)' }

Write-Step '7. User folders'
$res = Get-ReaperResourcePath; $report.reaper_resource = $res
$report.library_roots = @('D:\','Z:\') | Where-Object { Test-Path $_ }
Write-Ok "REAPER resource: $res; library roots: $($report.library_roots -join ', ')"

Write-Step '8. Key plugins (VST3)'
$vst3 = "$env:CommonProgramFiles\VST3"
$want = 'HALion 7','Padshop','Falcon','Pigments','Omnisphere','Scaler 3','Groove Agent','EZdrummer'
$found = @{}
foreach ($w in $want) { $hit = Get-ChildItem $vst3 -Recurse -Filter "$w*.vst3" -ErrorAction SilentlyContinue | Select-Object -First 1; $found[$w] = $(if ($hit) { $hit.FullName } else { $null }) }
$report.plugins = $found
$found.GetEnumerator() | ForEach-Object { if ($_.Value) { Write-Ok "$($_.Key)" } else { Write-Warn2 "$($_.Key) not found" } }

Write-Step '9. Existing MCP servers'
$daemon = Find-Daemon; $report.reaper_daemon = $daemon
if ($daemon) {
  $cfg = Get-Content (Join-Path $daemon 'bridge\bridge_config.json') -Raw | ConvertFrom-Json
  $hb = Join-Path $daemon 'bridge\heartbeat.json'
  $alive = $(if (Test-Path $hb) { (Get-Content $hb -Raw | ConvertFrom-Json).alive_at } else { $null })
  $report.reaper_daemon_gates = $cfg
  Write-Ok "reaper-daemon at $daemon (heartbeat $alive); gates: audio_writes=$($cfg.allow_audio_writes) script=$($cfg.allow_script_execution)"
  if (-not $cfg.allow_script_execution) { Write-Warn2 'RMIM needs reaper-daemon allow_script_execution=true (python setup\install.py --allow-script-execution), then reload_bridge' }
  if (-not $cfg.allow_audio_writes) { Write-Warn2 'rendering/analysis needs allow_audio_writes=true' }
} else { Write-Bad 'reaper-daemon not found: RMIM uses it as its single REAPER bridge (https://github.com/wretcher207/reaper-daemon)' }
if (Test-Path 'D:\MusicAI\servers\musicai') { Write-Ok 'MusicAI MCP present (left untouched; independent server)' }

Write-Step '10-11. Python environment + dependencies'
if ($Reinstall -and (Test-Path $RMIM_VENV)) { Remove-Item -Recurse -Force $RMIM_VENV }
if (-not (Test-Path $RMIM_PY)) { & $py.Path -m venv $RMIM_VENV; Write-Ok 'venv created' } else { Write-Ok 'venv exists' }
& $RMIM_PY -m pip install --upgrade pip -q
Assert-ExitCode 'pip upgrade'
& $RMIM_PY -m pip install -q -r (Join-Path $RMIM_ROOT 'requirements.txt')
Assert-ExitCode 'installing requirements.txt'
& $RMIM_PY -m pip install -q -e $RMIM_ROOT
Assert-ExitCode 'installing rmim'
Write-Ok (& $RMIM_PY -c "import rmim, mcp, numpy, scipy, mido, soundfile; print('imports ok; mcp', __import__('importlib.metadata').metadata.version('mcp'))")

Write-Step '12. REAPER extensions'
if ($res) {
  $sws = Get-ChildItem (Join-Path $res 'UserPlugins') -Filter 'reaper_sws*.dll' -ErrorAction SilentlyContinue
  if ($sws) { Write-Ok 'SWS present' } else { Write-Warn2 'SWS missing (Region Playlist and render auto-close safety use it)' }
}

Write-Step '13-14. Bridge + gateway configuration'
$cfgPath = Join-Path $RMIM_ROOT 'config\rmim.json'
New-Item -ItemType Directory -Force -Path (Split-Path $cfgPath) | Out-Null
$conf = [ordered]@{ home = $RMIM_ROOT; reaper_daemon_root = $daemon; lua_ops_path = (Join-Path $RMIM_ROOT 'lua\rmim_ops.lua');
  workspace = (Join-Path $RMIM_ROOT 'workspace'); allowed_dirs = @((Join-Path $RMIM_ROOT 'workspace'), "$HOME\Music", "$HOME\Documents");
  library_roots = $report.library_roots; http_enabled = $false; http_host = '127.0.0.1'; http_port = 8765; bridge_timeout_s = 60; render_sample_rate = 48000 }
# Settings the user already has are kept; only this installation's own paths are renewed, and only when they no longer exist.
$refresh = @('home')
if (Test-Path $cfgPath) {
  $old = Read-JsonFile $cfgPath
  foreach ($k in 'lua_ops_path', 'reaper_daemon_root') { if (-not $old.$k -or -not (Test-Path $old.$k)) { $refresh += $k } }
}
Merge-RmimConfig $cfgPath $conf $refresh
Write-Ok "config -> $cfgPath (existing settings kept)"

Write-Step '15-16. MCP client configuration'
$clientDir = Join-Path $RMIM_ROOT 'config\clients'; New-Item -ItemType Directory -Force -Path $clientDir | Out-Null
$entry = @{ command = $RMIM_PY; args = @('-m','rmim.gateway.server'); env = @{ RMIM_CONFIG = $cfgPath } }
Write-Utf8NoBom (Join-Path $clientDir 'claude_desktop.json') (@{ mcpServers = @{ rmim = $entry } } | ConvertTo-Json -Depth 6)
Write-Utf8NoBom (Join-Path $clientDir 'claude_code.txt') "claude mcp add rmim --env RMIM_CONFIG=`"$cfgPath`" -- `"$RMIM_PY`" -m rmim.gateway.server"
Write-Utf8NoBom (Join-Path $clientDir 'codex_config.toml') @"
[mcp_servers.rmim]
command = '$RMIM_PY'
args = ['-m', 'rmim.gateway.server']
env = { RMIM_CONFIG = '$cfgPath' }
"@
$vsEntry = [ordered]@{ type = 'stdio'; command = $RMIM_PY; args = @('-m','rmim.gateway.server'); env = @{ RMIM_CONFIG = $cfgPath } }
Write-Utf8NoBom (Join-Path $clientDir 'vscode_mcp.json') (@{ servers = @{ rmim = $vsEntry } } | ConvertTo-Json -Depth 6)
Write-Ok "client snippets -> $clientDir"
if ($RegisterVSCode) {
  $vs = @(Get-VSCodeMcpPaths)
  if (-not $vs.Count) { Write-Warn2 'VS Code user folder not found; use config\clients\vscode_mcp.json'; $report.vscode = 'not found' }
  foreach ($f in $vs) {
    try { Set-McpEntry $f 'servers' $vsEntry; Write-Ok "registered in $f. In VS Code: MCP: List Servers > rmim > Start."; $report.vscode = $f }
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

Write-Step '17. Diagnostics'
$env:RMIM_CONFIG = $cfgPath
Write-Utf8NoBom (Join-Path $RMIM_LOG 'tools.json') ((& $RMIM_PY -m rmim.gateway.server --list-tools) -join "`n")
Write-Ok "gateway builds: $((Get-Content (Join-Path $RMIM_LOG 'tools.json') -Raw | ConvertFrom-Json).total_operations) operations"
if (-not $SkipTests) {
  Push-Location $RMIM_ROOT
  $out = & $RMIM_PY -m pytest -q -p no:cacheprovider
  $report.tests_ok = ($LASTEXITCODE -eq 0)
  Pop-Location
  Write-Utf8NoBom (Join-Path $RMIM_LOG 'pytest_install.txt') ($out -join "`n")
  $out | Select-Object -Last 3
  if ($report.tests_ok) { Write-Ok 'tests passed' } else { Write-Bad 'tests FAILED: see workspace\logs\pytest_install.txt' }
}
& (Join-Path $PSScriptRoot 'health_check.ps1') -Quiet
$report.finished = (Get-Date).ToString('s')
Write-Utf8NoBom (Join-Path $RMIM_LOG 'install_report.json') ($report | ConvertTo-Json -Depth 6)
Write-Step "Done. Report: $(Join-Path $RMIM_LOG 'install_report.json')"
