@echo off
rem Rebuilds RMIM_Setup.zip from this installation (RMIM, MusicAI) onto the Desktop.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_setup.ps1" %*
pause
