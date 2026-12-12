@echo off
cd /d "%~dp0"
if exist "C:\Projects\.venv\Scripts\pythonw.exe" (
    start "" "C:\Projects\.venv\Scripts\pythonw.exe" "%~dp0desktop_hub.py"
) else (
    start "" pythonw "%~dp0desktop_hub.py"
)
exit /b 0
