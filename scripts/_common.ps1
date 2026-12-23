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
