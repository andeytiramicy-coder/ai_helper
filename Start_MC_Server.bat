@echo off
cd /d "%~dp0"
if exist "C:\Projects\.venv\Scripts\pythonw.exe" (
    start "" "C:\Projects\.venv\Scripts\pythonw.exe" launcher_ui.py
) else (
    start "" pythonw launcher_ui.py
)
