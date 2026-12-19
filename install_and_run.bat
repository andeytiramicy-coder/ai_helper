@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ===================================================
echo   AI Code Factory - One-Click Setup & Launcher
echo ===================================================

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in PATH.
    pause
    exit /b 1
)

if not exist ".venv" (
    echo [1/3] Creating virtual environment (.venv)...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

if exist "requirements.txt" (
    echo [2/3] Installing dependencies...
    python -m pip install --upgrade pip >nul 2>&1
    pip install -r requirements.txt
) else (
    echo [2/3] No requirements.txt found, skipping pip install.
)

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo [INFO] Created .env from .env.example
    )
)

echo [3/3] Starting AI Code Factory (Desktop Hub + Autopilot Server)...
start "AI Autopilot Server" cmd /c ".venv\Scripts\python.exe autopilot.py"
timeout /t 2 /nobreak >nul
.venv\Scripts\python.exe desktop_hub.py

pause