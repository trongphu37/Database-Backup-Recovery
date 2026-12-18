@echo off
setlocal
cd /d "%~dp0"
.venv\Scripts\python.exe -m recovery.launcher --stop
if errorlevel 1 pause
