@echo off
cd /d C:\Projects\ai_helper
start /b "" C:\Projects\ai_helper\devtunnel.exe host ai-factory
:loop
C:\Projects\.venv\Scripts\python.exe C:\Projects\ai_helper\autopilot.py
timeout /t 2 /nobreak >nul
goto loop
