<#
.SYNOPSIS
  RMIM + MusicAI: установка с нуля на чистый Windows 10/11 одной командой (install.cmd рядом с папками RMIM и MusicAI).

.DESCRIPTION
  Идемпотентно, можно запускать повторно. Шаги:
    1. Папка установки (спрашивает; по умолчанию D:\Tools, если есть диск D, иначе C:\Tools).
    2. winget (App Installer) — нужен для установки программ.
    3. Python 3.12 (для пользователя, без прав администратора) и Git.
    4. REAPER (winget Cockos.REAPER) и первый запуск, чтобы появилась папка настроек REAPER.
    5. SWS Extension (официальный тихий установщик с GitHub reaper-oss/sws, версия -SwsVersion).
    6. reaper-daemon (git clone github.com/wretcher207/reaper-daemon, закреплённая версия -DaemonRef),
       автозагрузка моста в REAPER и разрешения моста.
    7. RMIM: код, виртуальное окружение, конфигурация, JSFX, тесты (scripts\install.ps1).
    8. MusicAI: окружения MusicAI и NeoCP, loopMIDI, FFmpeg, bridges.json, Codex, каталог инструментов.
    9. Плагины Claude rmim.plugin и musicai.plugin с путями этой установки (папка Claude_Plugins).
  Не отключает Defender/UAC/брандмауэр, не трогает лицензии, существующие проекты и плагины VST.
  Существующие папки RMIM/MusicAI обновляются: код заменяется, workspace, .venv, logs, backups и проекты сохраняются.

.PARAMETER InstallRoot   Корневая папка (RMIM, MusicAI, reaper-daemon, Claude_Plugins). Без неё — вопрос.
.PARAMETER Yes           Не задавать вопросов: путь по умолчанию, ответы «да».
.PARAMETER DryRun        Только проверить и показать план; ничего не менять.
.PARAMETER SkipMusicAI   Не ставить MusicAI.
.PARAMETER SafeGates     Мосту reaper-daemon разрешить только рендер и скрипты (без сохранения проекта и записи настроек REAPER).
.PARAMETER RegisterClaudeDesktop  Дополнительно прописать серверы в claude_desktop_config.json (если плагины не ставите).
#>
param(
    [string]$InstallRoot,
    [switch]$Yes,
    [switch]$DryRun,
    [switch]$SkipMusicAI,
    [switch]$SafeGates,
    [switch]$RegisterClaudeDesktop,
    [string]$DaemonRef = '189cc90dd9f7debb95282b616259a5482b5c7819',
    [string]$SwsVersion = '2.14.0.7'
)
$ErrorActionPreference = 'Stop'
$PkgRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path          # папка с install.cmd
$PayloadRmim = Join-Path $PkgRoot 'RMIM'
$PayloadMusicAI = Join-Path $PkgRoot 'MusicAI'
$DaemonRepo = 'https://github.com/wretcher207/reaper-daemon.git'
$Stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$LogFile = Join-Path $env:TEMP "RMIM_Setup_$Stamp.log"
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
    $p = Join-Path $dir "RMIM_Setup_report_$Stamp.json"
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
function Find-Reaper {
    $c = @()
    try { $reg = (Get-ItemProperty 'HKCU:\Software\REAPER' -ErrorAction SilentlyContinue).'(default)'; if ($reg) { $c += (Join-Path $reg 'reaper.exe') } } catch {}
    try { $reg = (Get-ItemProperty 'HKLM:\SOFTWARE\REAPER' -ErrorAction SilentlyContinue).'(default)'; if ($reg) { $c += (Join-Path $reg 'reaper.exe') } } catch {}
    $c += "$env:ProgramFiles\REAPER (x64)\reaper.exe", "$env:ProgramFiles\REAPER\reaper.exe", 'D:\Tools\REAPER\reaper.exe', 'C:\Tools\REAPER\reaper.exe'
    foreach ($p in $c) { if ($p -and (Test-Path $p)) { return $p } }
    return $null
}
function Get-ReaperResource([string]$exe) {
    if ($exe) { $dir = Split-Path $exe; if (Test-Path (Join-Path $dir 'reaper.ini')) { return $dir } }   # портативная установка
    return (Join-Path $env:APPDATA 'REAPER')
}
function Test-ReaperRunning { return [bool](Get-Process -Name reaper -ErrorAction SilentlyContinue) }
function Wait-ReaperClosed([string]$why) {
    if (-not (Test-ReaperRunning)) { return }
    Warn "REAPER открыт. $why"
    if ($Yes) {
        Get-Process -Name reaper -ErrorAction SilentlyContinue | ForEach-Object { [void]$_.CloseMainWindow() }
    } else {
        Write-Host '  Сохраните работу и закройте REAPER (File > Quit). Установка продолжится сама.' -ForegroundColor Yellow
    }
    $t = 0
    while ((Test-ReaperRunning) -and $t -lt 600) { Start-Sleep -Seconds 2; $t += 2 }
    if (Test-ReaperRunning) { Stop-Setup 'REAPER так и не закрылся. Закройте его и запустите install.cmd ещё раз.' }
    Ok 'REAPER закрыт'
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
    $tmp = Join-Path $env:TEMP ("rmim_plugin_" + [guid]::NewGuid().ToString('N'))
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
if (-not (Test-Path (Join-Path $PayloadRmim 'src\rmim'))) { Stop-Setup "Рядом с install.cmd нет папки RMIM: $PayloadRmim" }
$os = Get-CimInstance Win32_OperatingSystem
Ok "$($os.Caption) $($os.Version); пакет: $PkgRoot"
if ([Environment]::Is64BitOperatingSystem -eq $false) { Stop-Setup 'Нужна 64-битная Windows' }
$Report.steps.windows = "$($os.Caption) $($os.Version)"

# ======================================================================== 1. папка установки
Step '1. Папка установки'
$defRoot = $(if (Test-Path 'D:\') { 'D:\Tools' } else { 'C:\Tools' })
$script:Root = $(if ($InstallRoot) { $InstallRoot } else { Ask 'Куда установить RMIM, MusicAI и reaper-daemon?' $defRoot })
$script:Root = [IO.Path]::GetFullPath($script:Root)
$RmimHome = Join-Path $Root 'RMIM'
$MusicAIHome = Join-Path $Root 'MusicAI'
$DaemonHome = Join-Path $Root 'reaper-daemon'
$PluginsOut = Join-Path $Root 'Claude_Plugins'
if ($PkgRoot.TrimEnd('\') -ieq $Root.TrimEnd('\')) { Stop-Setup 'Запускайте install.cmd из распакованного архива RMIM_Setup, а не из папки установки.' }
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $Root | Out-Null }
Ok "RMIM: $RmimHome"; Ok "MusicAI: $MusicAIHome"; Ok "reaper-daemon: $DaemonHome"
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

# ======================================================================== 4. REAPER
Step '4. REAPER'
$reaper = Find-Reaper
if (-not $reaper) {
    Invoke-Winget 'Cockos.REAPER' 'REAPER'
    $reaper = Find-Reaper
}
if ($reaper) { Ok "REAPER: $reaper $((Get-Item $reaper).VersionInfo.ProductVersion)" } elseif ($DryRun) { Plan 'REAPER будет установлен' } else { Stop-Setup 'REAPER не установился через winget. Скачайте его с https://www.reaper.fm/download.php, установите и повторите.' }
$res = Get-ReaperResource $reaper
if (-not (Test-Path (Join-Path $res 'reaper.ini'))) {
    if ($DryRun) { Plan "первый запуск REAPER, чтобы создать $res" }
    else {
        Warn 'REAPER ещё ни разу не запускался: запускаю его один раз, чтобы он создал папку настроек.'
        $p = Start-Process -FilePath $reaper -PassThru
        $t = 0; while ($t -lt 120 -and -not $p.HasExited) { $p.Refresh(); if ($p.MainWindowHandle -ne 0) { break }; Start-Sleep -Seconds 2; $t += 2 }
        Start-Sleep -Seconds 8
        if ($Yes) { [void]$p.CloseMainWindow() }
        else { Write-Host '  Когда REAPER откроется (и, если спросит, вы закроете окно лицензии), закройте REAPER: File > Quit.' -ForegroundColor Yellow }
        Wait-ReaperClosed 'Его нужно закрыть, чтобы поставить SWS и мост.'
        if (-not (Test-Path (Join-Path $res 'reaper.ini'))) { Stop-Setup "REAPER не создал $res\reaper.ini. Запустите REAPER вручную, закройте его и повторите." }
        Ok "папка настроек REAPER: $res"
    }
} else { Ok "папка настроек REAPER: $res" }
$Report.steps.reaper = @{ exe = $reaper; resource = $res }

# ======================================================================== 5. SWS
Step "5. SWS Extension $SwsVersion"
$swsDll = Get-ChildItem (Join-Path $res 'UserPlugins') -Filter 'reaper_sws*.dll' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($swsDll) { Ok "SWS уже есть: $($swsDll.Name)"; $Report.steps.sws = 'present' }
elseif ($DryRun) { Plan "скачать и тихо установить SWS $SwsVersion в $res" }
else {
    Wait-ReaperClosed 'Установщик SWS работает только при закрытом REAPER.'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    $rel = Invoke-RestMethod -UseBasicParsing -Headers @{ 'User-Agent' = 'RMIM-Setup' } "https://api.github.com/repos/reaper-oss/sws/releases/tags/v$SwsVersion"
    $asset = $rel.assets | Where-Object { $_.name -match '(?i)windows' -and $_.name -match '(?i)x64' -and $_.name -match '\.exe$' } | Select-Object -First 1
    if (-not $asset) { Stop-Setup "В релизе SWS v$SwsVersion нет установщика Windows x64. Поставьте SWS с https://www.sws-extension.org и повторите." }
    $exe = Join-Path $env:TEMP $asset.name
    Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $exe
    Ok "скачано: $($asset.name)"
    # NSIS: /S тихо, /D=папка настроек REAPER (последним аргументом, без кавычек)
    $p = Start-Process -FilePath $exe -ArgumentList @('/S', "/D=$res") -PassThru -Wait
    $swsDll = Get-ChildItem (Join-Path $res 'UserPlugins') -Filter 'reaper_sws*.dll' -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $swsDll) { Stop-Setup "SWS не установился (код $($p.ExitCode)). Запустите $exe вручную." }
    Ok "SWS установлен: $($swsDll.FullName)"; $Report.steps.sws = $asset.name
}

# ======================================================================== 6. reaper-daemon
Step '6. reaper-daemon (мост RMIM <-> REAPER)'
if ((Test-Path (Join-Path $DaemonHome '.git')) -and -not $git) { Plan "обновить существующий $DaemonHome до $DaemonRef (после установки Git)" }
elseif (Test-Path (Join-Path $DaemonHome '.git')) {
    $origin = (& $git -C $DaemonHome remote get-url origin 2>$null)
    if ("$origin" -notmatch 'reaper-daemon') { Stop-Setup "$DaemonHome уже существует и это не reaper-daemon. Выберите другую папку." }
    if ($DryRun) { Plan "git fetch + checkout $DaemonRef в $DaemonHome" }
    else { & $git -C $DaemonHome fetch --quiet origin; & $git -C $DaemonHome checkout --quiet $DaemonRef; if ($LASTEXITCODE) { Stop-Setup "git checkout $DaemonRef не удался" } }
} elseif (Test-Path $DaemonHome) { Stop-Setup "$DaemonHome существует и это не git-клон reaper-daemon. Переименуйте папку или выберите другой корень." }
elseif ($DryRun) { Plan "git clone $DaemonRepo $DaemonHome; checkout $DaemonRef" }
else {
    & $git clone --quiet $DaemonRepo $DaemonHome; if ($LASTEXITCODE) { Stop-Setup 'git clone reaper-daemon не удался (нет интернета или GitHub недоступен)' }
    & $git -C $DaemonHome checkout --quiet $DaemonRef; if ($LASTEXITCODE) { Stop-Setup "версия $DaemonRef не найдена в reaper-daemon" }
}
if (-not $DryRun) { Ok "reaper-daemon: $DaemonRef" }
# разрешения моста: RMIM выполняет свои Lua-операции (script-execution), рендерит и меряет звук (audio-writes),
# пишет плейлист SWS в сохранённый проект (project-save) и включает подкраску в настройках по просьбе (preference-writes)
$gateArgs = $(if ($SafeGates) { @('--allow-audio-writes', '--allow-script-execution') } else { @('--allow-disk-writes', '--allow-script-execution') })
if ($DryRun) { Plan "python setup\install.py $($gateArgs -join ' ') (REAPER_RESOURCE_PATH=$res)" }
else {
    Wait-ReaperClosed 'Мост подключается к автозагрузке REAPER при закрытом REAPER.'
    $env:REAPER_RESOURCE_PATH = $res
    & $py (Join-Path $DaemonHome 'setup\install.py') --bridge-root $DaemonHome @gateArgs
    if ($LASTEXITCODE) { Stop-Setup 'setup\install.py reaper-daemon завершился с ошибкой' }
    Ok "автозагрузка моста: $res\Scripts\__startup.lua; разрешения: $($gateArgs -join ' ')"
}
$Report.steps.reaper_daemon = @{ path = $DaemonHome; ref = $DaemonRef; gates = $gateArgs }

# ======================================================================== 6b. запуск REAPER с мостом
Step '6b. Запуск REAPER с мостом'
$hb = Join-Path $DaemonHome 'bridge\heartbeat.json'
if ($DryRun) { Plan 'запустить REAPER и дождаться heartbeat моста' }
else {
    if (-not (Test-ReaperRunning)) { Start-Process -FilePath $reaper | Out-Null }
    $t = 0; $alive = $false
    while ($t -lt 120) {
        if ((Test-Path $hb) -and ((Get-Item $hb).LastWriteTime -gt (Get-Date).AddSeconds(-10))) { $alive = $true; break }
        Start-Sleep -Seconds 2; $t += 2
    }
    if ($alive) { Ok 'мост отвечает (heartbeat свежий)' } else { Warn 'мост пока не ответил: если REAPER показал окно лицензии, закройте его — RMIM подключится позже.' }
    $Report.steps.bridge_alive = $alive
}

# ======================================================================== 7. RMIM
Step '7. RMIM'
Copy-Tree $PayloadRmim $RmimHome @('workspace', '.venv', 'config', 'studio')
$env:RMIM_REAPER_DAEMON = $DaemonHome
$rmArgs = $(if ($RegisterClaudeDesktop) { '-RegisterClaudeDesktop' } else { '' })
$code = Invoke-ChildScript (Join-Path $RmimHome 'scripts\install.ps1') $rmArgs 'RMIM install.ps1'
if (-not $DryRun) {
    # код последней команды install.ps1 — это часто код тестов или проверки моста; решают venv и конфигурация
    if (-not (Test-Path (Join-Path $RmimHome '.venv\Scripts\python.exe')) -or -not (Test-Path (Join-Path $RmimHome 'config\rmim.json'))) {
        Stop-Setup "RMIM не установился (код $code). Журнал: $RmimHome\workspace\logs"
    }
    if ($code) { Warn "install.ps1 RMIM закончил с кодом ${code}: проверьте $RmimHome\workspace\logs (tests, health)" }
}
if (-not $DryRun) { Ok 'RMIM установлен' }
$Report.steps.rmim = $RmimHome

# ======================================================================== 8. MusicAI
if (-not $SkipMusicAI -and (Test-Path $PayloadMusicAI)) {
    Step '8. MusicAI (Cubase, Scaler, NeoCP)'
    Copy-Tree $PayloadMusicAI $MusicAIHome @('logs', 'backups', 'projects', 'audio', 'midi', 'servers\musicai\.venv', 'servers\cubase\.venv', 'tests\scratch')
    if (-not $DryRun) { New-Item -ItemType Directory -Force -Path (Join-Path $MusicAIHome 'config') | Out-Null }
    Write-Host '  Windows может спросить разрешение администратора для loopMIDI и Visual C++ (это официальные установщики через winget).'
    $code = Invoke-ChildScript (Join-Path $MusicAIHome 'scripts\install.ps1') '-Stage dirs,system,musicai,neocp,bridges,clients,agents -WithFFmpeg -NoClaude' 'MusicAI install.ps1'
    if ($code) { Warn "MusicAI install.ps1 вернул код $code (журнал: $MusicAIHome\logs\install-latest.json)" } elseif (-not $DryRun) { Ok 'MusicAI установлен' }
    $code = Invoke-ChildScript (Join-Path $MusicAIHome 'scripts\inventory.ps1') '' 'каталог инструментов'
    if ($code) { Warn 'каталог инструментов не собран: запустите позже scripts\inventory.ps1' } elseif (-not $DryRun) { Ok 'каталог инструментов собран' }
    $Report.steps.musicai = $MusicAIHome
} else { Step '8. MusicAI пропущен' }

# ======================================================================== 9. плагины Claude
Step '9. Плагины Claude'
if (-not $DryRun) { New-Item -ItemType Directory -Force -Path $PluginsOut | Out-Null }
$jsonEsc = { param($p) $p.Replace('\', '\\') }
$vars = @{ RMIM_HOME = $RmimHome; RMIM_HOME_JSON = (& $jsonEsc $RmimHome); MUSICAI_HOME = $MusicAIHome; MUSICAI_HOME_JSON = (& $jsonEsc $MusicAIHome) }
Write-PluginZip (Join-Path $PayloadRmim 'setup\plugins\rmim') (Join-Path $PluginsOut 'rmim.plugin') $vars
if (-not $SkipMusicAI) { Write-PluginZip (Join-Path $PayloadRmim 'setup\plugins\musicai') (Join-Path $PluginsOut 'musicai.plugin') $vars }
if (-not $DryRun) { Ok "плагины: $PluginsOut" }
$Report.steps.plugins = $PluginsOut

# ======================================================================== итог
Save-Report
Step 'Готово'
if ($DryRun) { Write-Host '  Это была проверка (-DryRun): ничего не изменено.' -ForegroundColor Yellow }
Write-Host @"
  Осталось в Claude:
    1. Установите плагины из $PluginsOut (rmim.plugin, musicai.plugin): откройте их в приложении Claude так же,
       как ставили плагины раньше. Если ставить плагины не хотите — запустите install.cmd -RegisterClaudeDesktop.
    2. Перезапустите приложение Claude.
  В REAPER: введите лицензию, если REAPER её просит. Мост загружается сам при каждом запуске REAPER.
  Отчёт: $script:ReportPath
  Журнал: $LogFile
"@
try { Stop-Transcript | Out-Null } catch {}
exit 0
