<#
.SYNOPSIS  Пересобирает Nocturne_Setup.zip из установленных Nocturne и MusicAI (код без окружений, журналов и личных данных).
.PARAMETER Root  Корень установки (по умолчанию — папка над Nocturne).
.PARAMETER Out   Куда положить архив (по умолчанию — Рабочий стол\Nocturne_Setup.zip).
#>
param([string]$Root, [string]$Out)
$ErrorActionPreference = 'Stop'
$NocturneHome = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if (-not $Root) { $Root = Split-Path $NocturneHome }
if (-not $Out) { $Out = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Nocturne_Setup.zip' }
$MusicAIHome = Join-Path $Root 'MusicAI'
$stage = Join-Path $env:TEMP ("Nocturne_Setup_build_" + (Get-Date -Format 'yyyyMMddHHmmss'))
$pkg = Join-Path $stage 'Nocturne_Setup'
New-Item -ItemType Directory -Force -Path $pkg | Out-Null

function Copy-Clean([string]$From, [string]$To, [string[]]$XDirs, [string[]]$XFiles) {
    & robocopy $From $To /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP /XD @XDirs /XF @XFiles | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy $From -> $To failed ($LASTEXITCODE)" }
}

# Nocturne: без окружения, рабочих данных, конфигурации этого ПК и студийных файлов
Copy-Clean $NocturneHome (Join-Path $pkg 'NocturneMCP') `
    @((Join-Path $NocturneHome '.venv'), (Join-Path $NocturneHome 'workspace'), (Join-Path $NocturneHome 'config'), (Join-Path $NocturneHome 'studio'),
      (Join-Path $NocturneHome 'renders'), '.git', 'backup_before_*', '__pycache__', '.pytest_cache', 'nocturne.egg-info') `
    @('*.log', '*.zip', '*.pyc')

# MusicAI: без окружений, журналов, бэкапов, проектов, аудио/MIDI, конфигурации и каталога этого ПК
if (Test-Path $MusicAIHome) {
    Copy-Clean $MusicAIHome (Join-Path $pkg 'MusicAI') `
        @((Join-Path $MusicAIHome 'servers\musicai\.venv'), (Join-Path $MusicAIHome 'servers\cubase\.venv'), (Join-Path $MusicAIHome 'logs'),
          (Join-Path $MusicAIHome 'backups'), (Join-Path $MusicAIHome 'projects'), (Join-Path $MusicAIHome 'audio'), (Join-Path $MusicAIHome 'midi'),
          (Join-Path $MusicAIHome 'tests\scratch'), (Join-Path $MusicAIHome 'config'), '__pycache__', '.pytest_cache') `
        @('*.zip', '*.mcpb', '*.plugin', '*.pyc', 'bridges.json', 'instruments.json', '1 - *.cmd', '2 - *.cmd', '3 - *.cmd', '4 - *.cmd', '5 - *.cmd')
} else { Write-Host "MusicAI не найден в $MusicAIHome — архив будет без него" -ForegroundColor Yellow }

Copy-Item (Join-Path $PSScriptRoot 'install.cmd') $pkg
Copy-Item (Join-Path $PSScriptRoot 'README_RU.txt') $pkg

if (Test-Path $Out) { Remove-Item $Out -Force }
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$z = [IO.Compression.ZipFile]::Open($Out, 'Create')
try {
    Get-ChildItem $pkg -Recurse -File -Force | ForEach-Object {
        $rel = 'Nocturne_Setup/' + $_.FullName.Substring($pkg.Length + 1).Replace('\', '/')
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $_.FullName, $rel)
    }
} finally { $z.Dispose() }
Remove-Item $stage -Recurse -Force
Write-Host "Готово: $Out ($([math]::Round((Get-Item $Out).Length / 1MB, 1)) МБ)" -ForegroundColor Green
