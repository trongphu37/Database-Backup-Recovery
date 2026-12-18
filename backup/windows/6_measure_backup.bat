@echo off
chcp 65001 >nul
title Measure backup performance
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0measure_backup.ps1" -Runs 5
pause
