# Removes the Nocturne venv and its entries in MCP clients. The workspace (projects, memory, exports) stays;
# with -RemoveWorkspace it is moved out of the Nocturne folder next to the backup, never deleted.
param([switch]$RemoveWorkspace, [string]$BackupTo, [string]$Python)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $BackupTo) { $BackupTo = Join-Path (Split-Path $NOCTURNE_ROOT) 'Nocturne_backups' }
$zip = & (Join-Path $PSScriptRoot 'backup.ps1') -Destination $BackupTo -Python $Python
if (-not $zip -or -not (Test-Path $zip)) { throw 'backup failed: nothing was removed' }
foreach ($f in Get-ClaudeConfigPaths) { try { if (Remove-McpEntry $f 'mcpServers') { Write-Ok "Claude Desktop entry removed: $f" } } catch { Write-Warn2 "$_" } }
foreach ($f in Get-VSCodeMcpPaths) { try { if (Remove-McpEntry $f 'servers') { Write-Ok "VS Code entry removed: $f" } } catch { Write-Warn2 "$_" } }
if (Test-Path $NOCTURNE_VENV) { Remove-Item -Recurse -Force $NOCTURNE_VENV; Write-Ok 'venv removed' }
if ($RemoveWorkspace) {
  $to = Join-Path $BackupTo ("workspace_{0}" -f (Get-Date -Format yyyyMMdd-HHmmss))
  Move-Item (Join-Path $NOCTURNE_ROOT 'workspace') $to
  Write-Ok "workspace moved to $to (delete it yourself when you no longer need it)"
}
Write-Ok 'Cubase, its projects, plug-ins, MusicAI and RMIM were not touched.'
