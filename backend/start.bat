@echo off
cd /d "%~dp0.."
set "PATH=%ProgramFiles%\MySQL\MySQL Server 8.0\bin;%ProgramFiles%\MySQL\MySQL Server 8.4\bin;%PATH%"
where mysql >nul || goto missing
where mysqldump >nul || goto missing
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto end
.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 goto end
echo After signing in, open http://127.0.0.1:8765/
.venv\Scripts\python.exe backend\dashboard.py
goto end
:missing
echo Add the MySQL bin folder containing mysql.exe and mysqldump.exe to PATH.
:end
pause
