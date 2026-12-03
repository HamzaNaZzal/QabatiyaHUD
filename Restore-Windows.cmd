@echo off
powershell.exe -NoProfile -File "%~dp0windows\restore_windows.ps1" %*
pause
