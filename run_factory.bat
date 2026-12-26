@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
if not exist ".env" if exist ".env.example" copy ".env.example" ".env" >nul
if not exist "session_pin.txt" (> session_pin.txt echo 1234)
if exist "STOP.flag" del /f /q "STOP.flag"
set /p CURRENT_PIN=<session_pin.txt
echo [INFO] Web Panel: http://localhost:8765/panel ^| PIN: !CURRENT_PIN!
set "PYTHONPATH=%~dp0;%~dp0core;%~dp0guards;%~dp0scripts"
set "PY_EXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=C:\Projects\.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
"%PY_EXE%" "%~dp0guards\safe_boot.py"
if %errorlevel% neq 0 pause
