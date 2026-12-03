@echo off
powershell.exe -NoProfile -WindowStyle Hidden -File "%~dp0windows\tray_windows.ps1" %*
