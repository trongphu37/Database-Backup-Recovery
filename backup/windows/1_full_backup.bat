@echo off
chcp 65001 >nul
title Full backup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0full_backup.ps1" -Mode manual
pause
