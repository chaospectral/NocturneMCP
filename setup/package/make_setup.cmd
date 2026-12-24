@echo off
rem Rebuilds Nocturne_Setup.zip from this installation (Nocturne, MusicAI) onto the Desktop.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_setup.ps1" %*
pause
