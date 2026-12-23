# Removes the RMIM venv, its scale mapper file and its entries in MCP clients. The workspace (projects, memory, REAPER projects) stays;
# with -RemoveWorkspace it is moved out of the RMIM folder next to the backup, never deleted.
param([switch]$RemoveWorkspace, [string]$BackupTo, [string]$Python)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $BackupTo) { $BackupTo = Join-Path (Split-Path $RMIM_ROOT) 'RMIM_backups' }
$zip = & (Join-Path $PSScriptRoot 'backup.ps1') -Destination $BackupTo -Python $Python
if (-not $zip -or -not (Test-Path $zip)) { throw 'backup failed: nothing was removed' }
foreach ($f in Get-ClaudeConfigPaths) { try { if (Remove-McpEntry $f 'mcpServers') { Write-Ok "Claude Desktop entry removed: $f" } } catch { Write-Warn2 "$_" } }
foreach ($f in Get-VSCodeMcpPaths) { try { if (Remove-McpEntry $f 'servers') { Write-Ok "VS Code entry removed: $f" } } catch { Write-Warn2 "$_" } }
$res = Get-ReaperResourcePath
if ($res) {
  # other effects in this folder are not RMIM's own
  $fx = Join-Path $res 'Effects\RMIM\RMIM_ScaleMapper.jsfx'
  if (Test-Path $fx) { Remove-Item $fx -Force; Write-Ok 'RMIM_ScaleMapper.jsfx removed (other files in Effects\RMIM kept)' }
}
if (Test-Path $RMIM_VENV) { Remove-Item -Recurse -Force $RMIM_VENV; Write-Ok 'venv removed' }
if ($RemoveWorkspace) {
  $to = Join-Path $BackupTo ("workspace_{0}" -f (Get-Date -Format yyyyMMdd-HHmmss))
  Move-Item (Join-Path $RMIM_ROOT 'workspace') $to
  Write-Ok "workspace moved to $to (delete it yourself when you no longer need it)"
}
Write-Ok 'reaper-daemon, REAPER settings, plugins and MusicAI were not touched.'
