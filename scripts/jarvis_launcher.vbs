' language: VBScript, file: scripts/jarvis_launcher.vbs, target: Windows 11
' Konsol penceresi göstermeden J.A.R.V.I.S. OS uygulamasını başlatır (argüman destekli, ör: -NoWindow).
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
ps1Path   = fso.BuildPath(scriptDir, "start_jarvis.ps1")
extraArgs = ""
If WScript.Arguments.Count > 0 Then
    extraArgs = " " & WScript.Arguments(0)
End If
cmd = "powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass -File """ & ps1Path & """" & extraArgs
sh.Run cmd, 0, False
