@echo off
chcp 65001 >nul
title Enable automatic backup
echo Choose the automatic backup schedule:
echo   1. Every day at 23:00
echo   2. Every 5 minutes (for demonstrations)
echo   3. Every 60 minutes
choice /c 123 /n /m "Press 1, 2 or 3: "
if errorlevel 3 (set "ARGS=-Schedule minutes -IntervalMinutes 60") else if errorlevel 2 (set "ARGS=-Schedule minutes -IntervalMinutes 5") else (set "ARGS=-Schedule daily -At 23:00")
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0schedule_backup.ps1" -Action enable %ARGS%
pause
