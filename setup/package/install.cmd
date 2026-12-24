@echo off
rem Nocturne + MusicAI setup from scratch. Usage:
rem   install.cmd                      asks for the install folder (default D:\Tools or C:\Tools)
rem   install.cmd -InstallRoot E:\Studio -Yes     no questions
rem   install.cmd -DryRun              check only, change nothing
rem   install.cmd -SkipMusicAI         Nocturne only
setlocal
set "HERE=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%HERE%NocturneMCP\setup\bootstrap.ps1" %*
set RC=%ERRORLEVEL%
echo.
if not "%RC%"=="0" (
  echo Setup stopped with error %RC%. Log: %TEMP%\Nocturne_Setup_*.log
) else (
  echo Setup finished. Install the plugins from the Claude_Plugins folder and restart Claude.
)
pause
exit /b %RC%
