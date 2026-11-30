# language: PowerShell, file: scripts/install_desktop_app.ps1, target: Windows 11
# Masaüstüne ve Başlat Menüsüne konsolsuz, gerçek uygulama gibi açılan "J.A.R.V.I.S. OS" kısayolu kurar.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VbsPath = Join-Path $ProjectRoot "scripts\jarvis_launcher.vbs"
$IconPng = Join-Path $ProjectRoot "frontend\public\icon.svg"

$WshShell = New-Object -ComObject WScript.Shell
$targets = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "J.A.R.V.I.S. OS.lnk"),
    (Join-Path ([Environment]::GetFolderPath("Programs")) "J.A.R.V.I.S. OS.lnk")
)

foreach ($lnkPath in $targets) {
    $sc = $WshShell.CreateShortcut($lnkPath)
    $sc.TargetPath = "wscript.exe"
    $sc.Arguments = "`"$VbsPath`""
    $sc.WorkingDirectory = $ProjectRoot
    $sc.Description = "J.A.R.V.I.S. OS — Sesli AI, Canlı Ekran ve Mobil Kontrol"
    $sc.IconLocation = "%SystemRoot%\System32\imageres.dll,109"
    $sc.Save()
    Write-Host "[OK] Kısayol oluşturuldu: $lnkPath" -ForegroundColor Green
}
