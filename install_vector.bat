@echo off
chcp 65001 >nul
title V.E.C.T.O.R. OS — Tek Tik Kurulum
echo ====================================================
echo   V.E.C.T.O.R. OS (V.E.C.T.O.R. / N.O.V.A. / V.O.I.D.)
echo   Otomatik Windows Kurulum Sihirbazi
echo ====================================================
echo.

cd /d "%~dp0"

if not exist "config.json" (
    copy /Y "config.example.json" "config.json" >nul
    echo [1/4] config.json olusturuldu.
)

if not exist ".venv\Scripts\python.exe" (
    echo [2/4] Python sanal ortami (.venv) olusturuluyor...
    python -m venv .venv
)

echo [3/4] Bagimliliklar kuruluyor...
".venv\Scripts\python.exe" -m pip install --upgrade pip -q
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt -q

echo [4/4] Masaustu kisayolu olusturuluyor...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\V.E.C.T.O.R. OS.lnk'); $s.TargetPath = 'powershell.exe'; $s.Arguments = '-WindowStyle Hidden -ExecutionPolicy Bypass -File \"' + (Get-Location).Path + '\scripts\start_jarvis.ps1\"'; $s.WorkingDirectory = (Get-Location).Path; $s.Save()"

echo.
echo [BASARILI] Kurulum tamamlandi! V.E.C.T.O.R. OS baslatiliyor...
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "%~dp0scripts\start_jarvis.ps1"
pause
