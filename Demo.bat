@echo off
setlocal
cd /d "%~dp0"
if not defined MYSQL_BIN_DIR if exist "..\work\mysql-8.4.13.1-winx64\bin\mysqld.exe" set "MYSQL_BIN_DIR=%CD%\..\work\mysql-8.4.13.1-winx64\bin"
if not defined MYSQL_BIN_DIR if exist "%ProgramFiles%\MySQL\MySQL Server 8.4\bin\mysqld.exe" set "MYSQL_BIN_DIR=%ProgramFiles%\MySQL\MySQL Server 8.4\bin"
if defined MYSQL_BIN_DIR set "PATH=%MYSQL_BIN_DIR%;%PATH%"
for %%P in (mysql mysqld mysqldump mysqlbinlog) do (
    where %%P.exe >nul 2>&1 || goto missing
)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -c "import flask, pymysql, cryptography" >nul 2>&1
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 goto failed
if /i "%~1"=="--check" goto check
echo Starting the private lab in the background. Use Stop_Demo.bat when finished.
.venv\Scripts\python.exe -m recovery.launcher %*
if errorlevel 1 goto failed
exit /b 0
:check
.venv\Scripts\python.exe -m recovery.demo --check
if errorlevel 1 goto failed
exit /b 0
:missing
echo Set MYSQL_BIN_DIR to the bin directory of MySQL Community Server 8.4.
echo See recovery\README.md for setup instructions.
:failed
pause
exit /b 1
