<#
.SYNOPSIS
  Nocturne + MusicAI: установка с нуля на чистый Windows 10/11 одной командой (install.cmd рядом с папками NocturneMCP и MusicAI).

.DESCRIPTION
  Идемпотентно, можно запускать повторно. Шаги:
    1. Папка установки (спрашивает; по умолчанию D:\Tools, если есть диск D, иначе C:\Tools).
    2. winget (App Installer) — нужен для установки программ.
    3. Python 3.12 (для пользователя, без прав администратора) и Git.
    4. Cubase: только проверка (Cubase ставит и активирует пользователь).
    5. Nocturne: код, виртуальное окружение, конфигурация, тесты (scripts\install.ps1).
    6. MusicAI: окружения MusicAI и NeoCP (мост к открытому Cubase), loopMIDI, FFmpeg, bridges.json, Codex, каталог инструментов.
    7. Плагины Claude nocturne.plugin и musicai.plugin с путями этой установки (папка Claude_Plugins).
  Не отключает Defender/UAC/брандмауэр, не трогает лицензии, существующие проекты и плагины VST.
  Существующие папки NocturneMCP/MusicAI обновляются: код заменяется, workspace, .venv, logs, backups и проекты сохраняются.

.PARAMETER InstallRoot   Корневая папка (NocturneMCP, MusicAI, Claude_Plugins). Без неё — вопрос.
.PARAMETER Yes           Не задавать вопросов: путь по умолчанию, ответы «да».
.PARAMETER DryRun        Только проверить и показать план; ничего не менять.
.PARAMETER SkipMusicAI   Не ставить MusicAI (без него нет моста к открытому проекту Cubase).
.PARAMETER RegisterClaudeDesktop  Дополнительно прописать серверы в claude_desktop_config.json (если плагины не ставите).
#>
param(
    [string]$InstallRoot,
    [switch]$Yes,
    [switch]$DryRun,
    [switch]$SkipMusicAI,
    [switch]$RegisterClaudeDesktop
)
$ErrorActionPreference = 'Stop'
$PkgRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path          # папка с install.cmd
$PayloadNocturne = Join-Path $PkgRoot 'NocturneMCP'
$PayloadMusicAI = Join-Path $PkgRoot 'MusicAI'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$LogFile = Join-Path $env:TEMP "Nocturne_Setup_$Stamp.log"
$Report = [ordered]@{ started = (Get-Date).ToString('s'); dry_run = [bool]$DryRun; steps = [ordered]@{} }
try { Start-Transcript -Path $LogFile -Force | Out-Null } catch {}

function Step($t) { Write-Host ''; Write-Host "==> $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "  [OK] $t" -ForegroundColor Green }
function Warn($t) { Write-Host "  [!!] $t" -ForegroundColor Yellow }
function Bad($t) { Write-Host "  [XX] $t" -ForegroundColor Red }
function Plan($t) { Write-Host "  [план] $t" -ForegroundColor Gray }
function Stop-Setup($msg) {
    Bad $msg
    $Report.failed = $msg; Save-Report
    Write-Host "Журнал: $LogFile"
    try { Stop-Transcript | Out-Null } catch {}
    exit 1
}
function Save-Report {
    $Report.finished = (Get-Date).ToString('s')
    $dir = $(if (-not $DryRun -and $script:Root -and (Test-Path $script:Root)) { $script:Root } else { $env:TEMP })
    $p = Join-Path $dir "Nocturne_Setup_report_$Stamp.json"
    [IO.File]::WriteAllText($p, ($Report | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding $false))
    $script:ReportPath = $p
}
function Ask([string]$q, [string]$default) {
    if ($Yes) { return $default }
    $a = Read-Host "$q [$default]"
    if ([string]::IsNullOrWhiteSpace($a)) { return $default } else { return $a.Trim().Trim('"') }
}
function Confirm-Step([string]$q) {
    if ($Yes) { return $true }
    $a = Read-Host "$q (Y/n)"
    return -not ($a -match '^(n|no|н|нет)$')
}
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}
function Invoke-Winget([string]$Id, [string]$Label, [string[]]$Extra = @()) {
    # код winget не главное: после установки программа ищется заново, и решает именно это
    if ($DryRun) { Plan "winget install --id $Id ($Label)"; return }
    Write-Host "  winget install $Id ($Label) ..."
    & winget install --id $Id -e --source winget --accept-package-agreements --accept-source-agreements --disable-interactivity @Extra
    Write-Host "  winget: код $LASTEXITCODE"
    Refresh-Path
}
function Find-Python {
    $c = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in '3.12', '3.11') { try { $p = (& py "-$v" -c "import sys;print(sys.executable)" 2>$null); if ($LASTEXITCODE -eq 0 -and $p) { $c += "$p".Trim() } } catch {} }
    }
    foreach ($b in "$env:LOCALAPPDATA\Programs\Python\Python312", "$env:LOCALAPPDATA\Programs\Python\Python311", "$env:ProgramFiles\Python312", "$env:ProgramFiles\Python311") {
        $e = Join-Path $b 'python.exe'; if (Test-Path $e) { $c += $e }
    }
    foreach ($p in $c) { if ($p -and ($p -notlike '*\WindowsApps\*') -and (Test-Path $p)) { return $p } }
    return $null
}
function Find-Git {
    $g = Get-Command git -ErrorAction SilentlyContinue
    if ($g) { return $g.Source }
    foreach ($p in "$env:ProgramFiles\Git\cmd\git.exe", "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe") { if (Test-Path $p) { return $p } }
    return $null
}
function Copy-Tree([string]$From, [string]$To, [string[]]$KeepDirs) {
    # robocopy: обновить код, не трогая рабочие папки пользователя (они исключены и не удаляются)
    if ($DryRun) { Plan "копировать $From -> $To (кроме: $($KeepDirs -join ', '))"; return }
    New-Item -ItemType Directory -Force -Path $To | Out-Null
    $xd = @(); foreach ($k in $KeepDirs) { $xd += (Join-Path $To $k) }
    & robocopy $From $To /E /R:1 /W:1 /NFL /NDL /NJH /NJS /NP /XD $xd '__pycache__' '.pytest_cache' | Out-Null
    if ($LASTEXITCODE -ge 8) { Stop-Setup "Не удалось скопировать $From в $To (robocopy код $LASTEXITCODE)" }
    $global:LASTEXITCODE = 0
}
function Invoke-ChildScript([string]$Script, [string]$ArgText, [string]$Label) {
    # отдельный процесс PowerShell: чужие скрипты со своим ErrorActionPreference/exit не ломают этот
    if ($DryRun) { Plan "$Label : powershell -File $Script $ArgText"; return 0 }
    $cmd = "& '$($Script -replace "'", "''")' $ArgText; exit `$LASTEXITCODE"
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -Command $cmd
    return $LASTEXITCODE
}
function Write-PluginZip([string]$Template, [string]$Zip, [hashtable]$Vars) {
    if ($DryRun) { Plan "плагин $Zip"; return }
    $tmp = Join-Path $env:TEMP ("nocturne_plugin_" + [guid]::NewGuid().ToString('N'))
    Copy-Item $Template $tmp -Recurse -Force
    $mt = Join-Path $tmp 'mcp.template.json'                       # шаблон хранится без точки, в плагине он .mcp.json
    if (Test-Path $mt) { Move-Item $mt (Join-Path $tmp '.mcp.json') -Force }
    Get-ChildItem $tmp -Recurse -File | Where-Object { $_.Extension -in '.json', '.md', '.py' } | ForEach-Object {
        $t = [IO.File]::ReadAllText($_.FullName, [Text.Encoding]::UTF8)
        foreach ($k in $Vars.Keys) { $t = $t.Replace('{{' + $k + '}}', $Vars[$k]) }
        [IO.File]::WriteAllText($_.FullName, $t, (New-Object Text.UTF8Encoding $false))
    }
    if (Test-Path $Zip) { Remove-Item $Zip -Force }
    Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
    $z = [IO.Compression.ZipFile]::Open($Zip, 'Create')
    try {
        Get-ChildItem $tmp -Recurse -File -Force | ForEach-Object {
            $rel = $_.FullName.Substring($tmp.Length + 1).Replace('\', '/')     # прямые слэши: zip читается везде
            [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($z, $_.FullName, $rel)
        }
    } finally { $z.Dispose() }
    Remove-Item $tmp -Recurse -Force
}

# ======================================================================== 0. пакет и Windows
Step '0. Пакет и система'
if (-not (Test-Path (Join-Path $PayloadNocturne 'src\nocturne'))) { Stop-Setup "Рядом с install.cmd нет папки NocturneMCP: $PayloadNocturne" }
$os = Get-CimInstance Win32_OperatingSystem
Ok "$($os.Caption) $($os.Version); пакет: $PkgRoot"
if ([Environment]::Is64BitOperatingSystem -eq $false) { Stop-Setup 'Нужна 64-битная Windows' }
$Report.steps.windows = "$($os.Caption) $($os.Version)"

# ======================================================================== 1. папка установки
Step '1. Папка установки'
$defRoot = $(if (Test-Path 'D:\') { 'D:\Tools' } else { 'C:\Tools' })
$script:Root = $(if ($InstallRoot) { $InstallRoot } else { Ask 'Куда установить Nocturne и MusicAI?' $defRoot })
$script:Root = [IO.Path]::GetFullPath($script:Root)
$NocturneHome = Join-Path $Root 'NocturneMCP'
$MusicAIHome = Join-Path $Root 'MusicAI'
$PluginsOut = Join-Path $Root 'Claude_Plugins'
if ($PkgRoot.TrimEnd('\') -ieq $Root.TrimEnd('\')) { Stop-Setup 'Запускайте install.cmd из распакованного архива Nocturne_Setup, а не из папки установки.' }
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $Root | Out-Null }
Ok "Nocturne: $NocturneHome"; Ok "MusicAI: $MusicAIHome"
$Report.steps.root = $Root

# ======================================================================== 2. winget
Step '2. winget'
if (Get-Command winget -ErrorAction SilentlyContinue) { Ok ((& winget --version) -join ' ') }
else { Stop-Setup 'winget не найден. Установите «App Installer» из Microsoft Store (https://apps.microsoft.com/detail/9NBLGGH4NNS1) и запустите install.cmd снова.' }

# ======================================================================== 3. Python и Git
Step '3. Python 3.12 и Git'
$py = Find-Python
if (-not $py) {
    Invoke-Winget 'Python.Python.3.12' 'Python 3.12' @('--scope', 'user')
    $py = Find-Python
}
if ($py) { Ok "Python: $py" } elseif ($DryRun) { Plan 'Python будет установлен' } else { Stop-Setup 'Python 3.12 не установился через winget. Поставьте его с python.org (вариант «Install for me only») и повторите.' }
$git = Find-Git
if (-not $git) {
    Invoke-Winget 'Git.Git' 'Git for Windows'
    $git = Find-Git
}
if ($git) { Ok "Git: $git" } elseif ($DryRun) { Plan 'Git будет установлен' } else { Stop-Setup 'Git не установился через winget. Поставьте его с https://git-scm.com и повторите.' }
$Report.steps.python = $py; $Report.steps.git = $git

# ======================================================================== 4. Cubase
Step '4. Cubase'
$cubase = @(Get-ChildItem (Join-Path $env:ProgramFiles 'Steinberg') -Directory -Filter 'Cubase*' -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
if ($cubase.Count) { Ok ($cubase -join ', ') } else { Warn 'Cubase не найден: сочинение, гитара и файлы MIDI/DAWproject работают, а для работы с открытым проектом нужен Cubase 16 Pro.' }
$Report.steps.cubase = $cubase

# ======================================================================== 5. Nocturne
Step '5. Nocturne'
Copy-Tree $PayloadNocturne $NocturneHome @('workspace', '.venv', 'config', 'studio')
$rmArgs = $(if ($RegisterClaudeDesktop) { '-RegisterClaudeDesktop' } else { '' })
$code = Invoke-ChildScript (Join-Path $NocturneHome 'scripts\install.ps1') $rmArgs 'Nocturne install.ps1'
if (-not $DryRun) {
    # код последней команды install.ps1 — это часто код тестов; решают venv и конфигурация
    if (-not (Test-Path (Join-Path $NocturneHome '.venv\Scripts\python.exe')) -or -not (Test-Path (Join-Path $NocturneHome 'config\nocturne.json'))) {
        Stop-Setup "Nocturne не установился (код $code). Журнал: $NocturneHome\workspace\logs"
    }
    if ($code) { Warn "install.ps1 Nocturne закончил с кодом ${code}: проверьте $NocturneHome\workspace\logs (tests, health)" }
}
if (-not $DryRun) { Ok 'Nocturne установлен' }
$Report.steps.nocturne = $NocturneHome

# ======================================================================== 6. MusicAI
if (-not $SkipMusicAI -and (Test-Path $PayloadMusicAI)) {
    Step '6. MusicAI (Cubase, Scaler, NeoCP)'
    Copy-Tree $PayloadMusicAI $MusicAIHome @('logs', 'backups', 'projects', 'audio', 'midi', 'servers\musicai\.venv', 'servers\cubase\.venv', 'tests\scratch')
    if (-not $DryRun) { New-Item -ItemType Directory -Force -Path (Join-Path $MusicAIHome 'config') | Out-Null }
    Write-Host '  Windows может спросить разрешение администратора для loopMIDI и Visual C++ (это официальные установщики через winget).'
    $code = Invoke-ChildScript (Join-Path $MusicAIHome 'scripts\install.ps1') '-Stage dirs,system,musicai,neocp,bridges,clients,agents -WithFFmpeg -NoClaude' 'MusicAI install.ps1'
    if ($code) { Warn "MusicAI install.ps1 вернул код $code (журнал: $MusicAIHome\logs\install-latest.json)" } elseif (-not $DryRun) { Ok 'MusicAI установлен' }
    $code = Invoke-ChildScript (Join-Path $MusicAIHome 'scripts\inventory.ps1') '' 'каталог инструментов'
    if ($code) { Warn 'каталог инструментов не собран: запустите позже scripts\inventory.ps1' } elseif (-not $DryRun) { Ok 'каталог инструментов собран' }
    $Report.steps.musicai = $MusicAIHome
} else { Step '6. MusicAI пропущен' }

# ======================================================================== 7. плагины Claude
Step '7. Плагины Claude'
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $PluginsOut | Out-Null }
$jsonEsc = { param($p) $p.Replace('\', '\\') }
$vars = @{ NOCTURNE_HOME = $NocturneHome; NOCTURNE_HOME_JSON = (& $jsonEsc $NocturneHome); MUSICAI_HOME = $MusicAIHome; MUSICAI_HOME_JSON = (& $jsonEsc $MusicAIHome) }
Write-PluginZip (Join-Path $PayloadNocturne 'setup\plugins\nocturne') (Join-Path $PluginsOut 'nocturne.plugin') $vars
if (-not $SkipMusicAI) { Write-PluginZip (Join-Path $PayloadNocturne 'setup\plugins\musicai') (Join-Path $PluginsOut 'musicai.plugin') $vars }
if (-not $DryRun) { Ok "плагины: $PluginsOut" }
$Report.steps.plugins = $PluginsOut

# ======================================================================== итог
Save-Report
Step 'Готово'
if ($DryRun) { Write-Host '  Это была проверка (-DryRun): ничего не изменено.' -ForegroundColor Yellow }
Write-Host @"
  Осталось в Claude:
    1. Установите плагины из $PluginsOut (nocturne.plugin, musicai.plugin): откройте их в приложении Claude так же,
       как ставили плагины раньше. Если ставить плагины не хотите — запустите install.cmd -RegisterClaudeDesktop.
    2. Перезапустите приложение Claude.
  В Cubase: Studio > MIDI Remote — скрипт NeoCP должен быть включён (docs\INSTALLATION.md, раздел «Мост»).
  Отчёт: $script:ReportPath
  Журнал: $LogFile
"@
try { Stop-Transcript | Out-Null } catch {}
exit 0
