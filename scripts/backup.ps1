# Zips RMIM config + workspace (projects, memory, presets, logs; renders optional) into workspace\backups.
param([switch]$IncludeRenders)
. (Join-Path $PSScriptRoot '_common.ps1')
$ws = Join-Path $RMIM_ROOT 'workspace'; $dst = Join-Path $ws ("backups\rmim_backup_{0}.zip" -f (Get-Date -Format yyyyMMdd-HHmmss))
$items = @((Join-Path $RMIM_ROOT 'config'), (Join-Path $ws 'projects'), (Join-Path $ws 'memory.sqlite'), (Join-Path $ws 'presets'), (Join-Path $ws 'logs'))
if ($IncludeRenders) { $items += (Join-Path $ws 'renders') }
Compress-Archive -Path ($items | Where-Object { Test-Path $_ }) -DestinationPath $dst -Force
Write-Ok "backup -> $dst"
