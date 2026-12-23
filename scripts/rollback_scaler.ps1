# Puts src\rmim back from an archive made by install_scaler.ps1 (or rmim_code_before_sie.zip). Settings and workspace are not touched.
# The replaced program is not deleted: it is moved to workspace\backups\replaced_<time>. -DryRun changes nothing.
param([string]$Archive, [switch]$DryRun, [string]$Root)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $Root) { $Root = $RMIM_ROOT }
$backups = Join-Path $RMIM_ROOT 'workspace\backups'
if (-not $Archive) {
  Write-Host 'Give -Archive. Available:'
  Get-ChildItem $backups -Filter 'rmim_code_*.zip' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | ForEach-Object { Write-Host "  $($_.FullName)" }
  exit 1
}
$Archive = (Resolve-Path $Archive).Path
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead($Archive)
try { $names = @($zip.Entries | ForEach-Object FullName | Where-Object { $_ -like 'src/rmim/*' }) } finally { $zip.Dispose() }
if ($names -notcontains 'src/rmim/__init__.py') { throw "$Archive holds no RMIM program; nothing was changed" }
$old = Join-Path $Root 'src\rmim'
$keep = Join-Path $backups ("replaced_{0}" -f (Get-Date -Format yyyyMMdd-HHmmssfff))
Write-Step "Program from $Archive ($($names.Count) files); the current one goes to $keep"
if ($DryRun) { Write-Ok 'dry-run: nothing was changed'; exit 0 }
$tmp = Join-Path $backups ('unpack_' + [guid]::NewGuid().ToString('N'))
[IO.Compression.ZipFile]::ExtractToDirectory($Archive, $tmp)
New-Item -ItemType Directory -Force $keep | Out-Null
Move-Item $old $keep
try { Move-Item (Join-Path $tmp 'src\rmim') $old }
catch { Move-Item (Join-Path $keep 'rmim') $old; throw "could not put the archive in place, the current program is back: $($_.Exception.Message)" }
finally { if (Test-Path $tmp) { Remove-Item -Recurse -Force $tmp } }
Write-Ok 'done. Restart the MCP client.'
exit 0