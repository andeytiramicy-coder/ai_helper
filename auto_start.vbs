Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Projects"
WScript.Sleep 3000
sh.Run "C:\Projects\ai_helper\run_factory.bat", 0, False
sh.Run "code C:\Projects", 2, False
WScript.Sleep 5000
url = "https://google.com" & "/search?udm=50"
sh.Run "chrome.exe --new-window """ & url & """", 1, False
