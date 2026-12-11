@echo off
cd /d "C:\Projects\ai_helper"
if exist "C:\Projects\.venv\Scripts\pythonw.exe" (
    start "" "C:\Projects\.venv\Scripts\pythonw.exe" "C:\Projects\ai_helper\desktop_hub.py"
) else (
    start "" pythonw "C:\Projects\ai_helper\desktop_hub.py"
)
