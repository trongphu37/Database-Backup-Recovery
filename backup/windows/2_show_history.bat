@echo off
chcp 65001 >nul
title Backup history
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0show_history.ps1"
pause
