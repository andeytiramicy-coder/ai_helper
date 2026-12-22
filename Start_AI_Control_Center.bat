@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example
    )
)

if not exist "session_pin.txt" (
    > session_pin.txt echo 1234
    echo [INFO] Created default session_pin.txt ^(PIN: 1234^)
)

set "CURRENT_PIN=1234"
if exist "session_pin.txt" (
    set /p CURRENT_PIN=<session_pin.txt
)
echo [INFO] Web Panel: http://localhost:8765/panel ^| PIN: !CURRENT_PIN!

set "PY_EXE=%~dp0.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=C:\Projects\.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
start "" /B "%PY_EXE%" "%~dp0safe_boot.py"
exit /b 0
