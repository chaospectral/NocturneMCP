# Zips Nocturne config + workspace data (projects, memory, presets, logs; audio optional). Returns the path of the archive.
# Not included: Cubase projects and exports. -IncludeAudio adds audio exported from Cubase that is kept in the workspace.
param([switch]$IncludeAudio, [string]$Destination, [string]$Python)
. (Join-Path $PSScriptRoot '_common.ps1')
if (-not $Python) { $Python = $NOCTURNE_PY }
$ws = Join-Path $NOCTURNE_ROOT 'workspace'
if (-not $Destination) { $Destination = Join-Path $ws 'backups' }
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$dst = Join-Path $Destination ("nocturne_backup_{0}.zip" -f (Get-Date -Format yyyyMMdd-HHmmss))
$tmp = Join-Path ([IO.Path]::GetTempPath()) ("nocturne_backup_" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
  $items = @((Join-Path $NOCTURNE_ROOT 'config'), (Join-Path $ws 'projects'), (Join-Path $ws 'presets'))
  $logs = Join-Path $ws 'logs'
  if (Test-Path $logs) {
    # running servers keep their log open for writing and Compress-Archive cannot read such files: archive a copy
    $logCopy = Join-Path $tmp 'logs'
    New-Item -ItemType Directory -Path $logCopy | Out-Null
    foreach ($f in Get-ChildItem $logs -File) {
      $in = [IO.File]::Open($f.FullName, 'Open', 'Read', 'ReadWrite, Delete')
      try { $out = [IO.File]::Create((Join-Path $logCopy $f.Name)); try { $in.CopyTo($out) } finally { $out.Dispose() } } finally { $in.Dispose() }
    }
    $items += $logCopy
  }
  $db = Join-Path $ws 'memory.sqlite'
  if (Test-Path $db) {
    # the server may be writing: copy through SQLite itself, a plain file copy can miss the latest data
    $py = Join-Path $tmp 'copy_db.py'
    Write-Utf8NoBom $py "import sqlite3, sys`na = sqlite3.connect(sys.argv[1]); b = sqlite3.connect(sys.argv[2])`na.backup(b)`nassert b.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'`nb.close(); a.close()`n"
    & $Python $py $db (Join-Path $tmp 'memory.sqlite')
    Assert-ExitCode 'database backup'
    $items += (Join-Path $tmp 'memory.sqlite')
  }
  if ($IncludeAudio) { $items += (Join-Path $ws 'audio') }
  Compress-Archive -Path @($items | Where-Object { Test-Path $_ }) -DestinationPath $dst
} finally { Remove-Item -Recurse -Force $tmp }
Write-Ok "backup -> $dst"
Write-Output $dst
