@echo off
cd /d "%~dp0"
set "PY_EXE=C:\Projects\.venv\Scripts\python.exe"
if not exist "%PY_EXE%" set "PY_EXE=python"
start "" /B "%PY_EXE%" "%~dp0safe_boot.py"
exit /b 0
