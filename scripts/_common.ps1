# Shared helpers for RMIM PowerShell scripts (no admin rights required).
$ErrorActionPreference = 'Stop'
$Global:RMIM_ROOT = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Global:RMIM_VENV = Join-Path $RMIM_ROOT '.venv'
$Global:RMIM_PY = Join-Path $RMIM_VENV 'Scripts\python.exe'
$Global:RMIM_LOG = Join-Path $RMIM_ROOT 'workspace\logs'
New-Item -ItemType Directory -Force -Path $RMIM_LOG | Out-Null

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg) { Write-Host "  [OK] $msg" -ForegroundColor Green }
function Write-Warn2($msg) { Write-Host "  [!!] $msg" -ForegroundColor Yellow }
function Write-Bad($msg) { Write-Host "  [XX] $msg" -ForegroundColor Red }

function Find-Python {
  $cands = @()
  try { $cands += (& py -0p 2>$null | ForEach-Object { ($_ -split '\s+')[-1] } | Where-Object { $_ -like '*python.exe' }) } catch {}
  foreach ($n in @('python.exe','python3.exe')) { $c = Get-Command $n -ErrorAction SilentlyContinue; if ($c) { $cands += $c.Source } }
  $cands += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName
  foreach ($p in ($cands | Select-Object -Unique)) {
    if ($p -like '*WindowsApps*') { continue }
    try {
      $v = & $p -c "import sys;print('%d.%d'%sys.version_info[:2])" 2>$null
      if ($v -and [version]$v -ge [version]'3.10' -and [version]$v -lt [version]'3.15') { return @{ Path = $p; Version = $v } }
    } catch {}
  }
  return $null
}

function Find-Reaper {
  $c = @('D:\Tools\REAPER\reaper.exe', "$env:ProgramFiles\REAPER (x64)\reaper.exe", "$env:ProgramFiles\REAPER\reaper.exe")
  try { $reg = (Get-ItemProperty 'HKCU:\Software\REAPER' -ErrorAction SilentlyContinue).'(default)'; if ($reg) { $c = @("$reg\reaper.exe") + $c } } catch {}
  foreach ($p in $c) { if (Test-Path $p) { return $p } }
  return $null
}

function Find-Cubase {
  $base = "$env:ProgramFiles\Steinberg"
  if (-not (Test-Path $base)) { return @() }
  return Get-ChildItem $base -Directory -Filter 'Cubase*' | ForEach-Object {
    $exe = Get-ChildItem $_.FullName -Filter 'Cubase*.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
    [pscustomobject]@{ Name = $_.Name; Path = $_.FullName; Exe = $(if ($exe) { $exe.FullName } else { $null }); Version = $(if ($exe) { $exe.VersionInfo.ProductVersion } else { $null }) }
  }
}

function Find-Daemon {
  foreach ($p in @($env:RMIM_REAPER_DAEMON, 'D:\Tools\reaper-daemon', (Join-Path $HOME 'reaper-daemon'))) {
    if ($p -and (Test-Path (Join-Path $p 'bridge\bridge_config.json'))) { return $p }
  }
  return $null
}

function Get-ReaperResourcePath { $p = Join-Path $env:APPDATA 'REAPER'; if (Test-Path $p) { return $p } else { return $null } }

function Write-Utf8NoBom([string]$Path, [string]$Text) {
  [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding $false))
}

function Assert-ExitCode([string]$What) { if ($LASTEXITCODE -ne 0) { throw "$What failed (exit code $LASTEXITCODE)" } }

# ---- JSON settings of RMIM and of MCP clients: always read, back up, change only our own part
function Read-JsonFile([string]$Path) {
  $t = [System.IO.File]::ReadAllText($Path).TrimStart([char]0xFEFF)
  if (-not $t.Trim()) { return [pscustomobject]@{} }
  try { return ($t | ConvertFrom-Json) } catch { throw "$Path is not plain JSON (comments?), left unchanged: $($_.Exception.Message)" }
}

function Save-JsonFile([string]$Path, $Object) {
  if (Test-Path $Path) { Copy-Item $Path "$Path.bak-rmim-$(Get-Date -Format yyyyMMddHHmmssfff)" }
  New-Item -ItemType Directory -Force -Path (Split-Path $Path) | Out-Null
  Write-Utf8NoBom $Path ($Object | ConvertTo-Json -Depth 100)
}

# Keeps every existing value; adds missing keys; replaces only the keys named in $Refresh.
function Merge-RmimConfig([string]$Path, $Defaults, [string[]]$Refresh) {
  $j = $(if (Test-Path $Path) { Read-JsonFile $Path } else { [pscustomobject]@{} })
  foreach ($k in @($Defaults.Keys)) {
    if (-not $j.PSObject.Properties[$k] -or $Refresh -contains $k) { $j | Add-Member -NotePropertyName $k -NotePropertyValue $Defaults[$k] -Force }
  }
  Save-JsonFile $Path $j
}

# $Section: 'mcpServers' (Claude Desktop) or 'servers' (VS Code mcp.json)
function Set-McpEntry([string]$Path, [string]$Section, $Entry) {
  $j = $(if (Test-Path $Path) { Read-JsonFile $Path } else { [pscustomobject]@{} })
  if (-not $j.PSObject.Properties[$Section] -or -not $j.$Section) { $j | Add-Member -NotePropertyName $Section -NotePropertyValue ([pscustomobject]@{}) -Force }
  $j.$Section | Add-Member -NotePropertyName rmim -NotePropertyValue $Entry -Force
  Save-JsonFile $Path $j
}

function Remove-McpEntry([string]$Path, [string]$Section) {
  if (-not (Test-Path $Path)) { return $false }
  $j = Read-JsonFile $Path
  if (-not $j.PSObject.Properties[$Section] -or -not $j.$Section -or -not $j.$Section.PSObject.Properties['rmim']) { return $false }
  $j.$Section.PSObject.Properties.Remove('rmim')
  Save-JsonFile $Path $j
  return $true
}

function Get-ClaudeConfigPaths {
  $c = @((Join-Path $env:APPDATA 'Claude\claude_desktop_config.json'))
  $c += Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Packages') -Directory -Filter '*Claude*' -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName 'LocalCache\Roaming\Claude\claude_desktop_config.json' }
  return $c
}

function Get-VSCodeMcpPaths {
  return @('Code', 'Code - Insiders') | ForEach-Object { Join-Path $env:APPDATA "$_\User" } | Where-Object { Test-Path $_ } | ForEach-Object { Join-Path $_ 'mcp.json' }
}
