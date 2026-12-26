Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Projects\ai_helper"
WshShell.Run "cmd /c Start_AI_Control_Center.bat", 0, False
