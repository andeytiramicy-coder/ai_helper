@echo off
cd /d C:\Projects\ai_helper
if exist STOP.flag del /f /q STOP.flag
C:\Projects\.venv\Scripts\python.exe C:\Projects\ai_helper\autopilot.py
