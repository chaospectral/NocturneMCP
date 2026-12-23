# Removes the RMIM venv, JSFX and (optionally) Claude Desktop registration. Workspace (projects/memory) is kept unless -RemoveWorkspace.
param([switch]$RemoveWorkspace)
. (Join-Path $PSScriptRoot '_common.ps1')
& (Join-Path $PSScriptRoot 'backup.ps1')
if (Test-Path $RMIM_VENV) { Remove-Item -Recurse -Force $RMIM_VENV; Write-Ok 'venv removed' }
$res = Get-ReaperResourcePath; if ($res -and (Test-Path (Join-Path $res 'Effects\RMIM'))) { Remove-Item -Recurse -Force (Join-Path $res 'Effects\RMIM'); Write-Ok 'JSFX removed' }
$cd = Join-Path $env:APPDATA 'Claude\claude_desktop_config.json'
if (Test-Path $cd) { $j = (Get-Content $cd -Raw -Encoding UTF8).TrimStart([char]0xFEFF) | ConvertFrom-Json; if ($j.mcpServers.rmim) { Copy-Item $cd "$cd.bak-rmim-uninstall"; $j.mcpServers.PSObject.Properties.Remove('rmim'); Write-Utf8NoBom $cd ($j | ConvertTo-Json -Depth 8); Write-Ok 'Claude Desktop entry removed' } }
if ($RemoveWorkspace) { Remove-Item -Recurse -Force (Join-Path $RMIM_ROOT 'workspace'); Write-Ok 'workspace removed' }
Write-Ok 'reaper-daemon, REAPER settings, plugins and MusicAI were not touched.'
