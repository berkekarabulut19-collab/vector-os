# language: PowerShell, file: scripts/enable_autostart.ps1, target: Windows 11
# Windows açıldığında sadece arka plan sunucusunu + 4G/5G tünelini sessizce başlatır (-NoWindow).
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VbsPath = Join-Path $ProjectRoot "scripts\jarvis_launcher.vbs"

$StartupDir = [Environment]::GetFolderPath("Startup")
$StartupLnk = Join-Path $StartupDir "JARVIS_OS_AutoStart.lnk"
$WshShell = New-Object -ComObject WScript.Shell
$sc = $WshShell.CreateShortcut($StartupLnk)
$sc.TargetPath = "wscript.exe"
$sc.Arguments = "`"$VbsPath`" -NoWindow"
$sc.WorkingDirectory = $ProjectRoot
$sc.Description = "J.A.R.V.I.S. OS Auto-Start (Arka Plan + 4G/5G Tünel)"
$sc.Save()

Write-Host "[OK] Windows Otomatik Başlatma güncellendi (-NoWindow): $StartupLnk" -ForegroundColor Green
