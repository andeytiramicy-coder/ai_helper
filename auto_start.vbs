Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Projects\ai_helper"
WshShell.Run """C:\Projects\.venv\Scripts\pythonw.exe"" ""C:\Projects\ai_helper\desktop_hub.py""", 0, False
