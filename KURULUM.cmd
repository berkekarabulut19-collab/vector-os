@echo off
chcp 65001 >nul
title VECTOR-APEX — Tek Tikla PC Kurulumu
color 0B
cd /d "%~dp0"

echo ============================================================
echo   VECTOR-APEX AI + CODEX + VOXAGAME — TEK TIKLA KURULUM
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
  echo [HATA] Python 3.10+ bulunamadi. Lutfen python.org'dan kurun.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Python sanal ortam (.venv) olusturuluyor...
  python -m venv .venv
)

echo [2/4] Backend paketleri kuruluyor...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
if exist "backend\requirements.txt" (
  ".venv\Scripts\python.exe" -m pip install -q -r backend\requirements.txt
)

if not exist "config.json" (
  if exist "config.example.json" (
    copy /y "config.example.json" "config.json" >nul
    echo [3/4] config.json olusturuldu.
  )
) else (
  echo [3/4] config.json mevcut, korundu.
)

if not exist "frontend\dist\index.html" (
  where npm >nul 2>&1
  if not errorlevel 1 (
    echo [4/4] Frontend HUD derleniyor...
    pushd frontend
    call npm install --silent
    call npm run build
    popd
  )
) else (
  echo [4/4] Frontend HUD hazir (frontend\dist).
)

powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\VECTOR-APEX.lnk'); $s.TargetPath = '%~dp0BASLAT.cmd'; $s.WorkingDirectory = '%~dp0'; $s.Description = 'VECTOR-APEX AI Studio'; $s.Save()" >nul 2>&1

echo.
echo ============================================================
echo   KURULUM TAMAMLANDI! Masaustune 'VECTOR-APEX' kisayolu eklendi.
echo   Baslatmak icin BASLAT.cmd veya masaustu kisayoluna cift tikla.
echo ============================================================
pause
