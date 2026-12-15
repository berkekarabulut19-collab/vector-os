@echo off
chcp 65001 >nul
title VECTOR-APEX — Tek Dosya EXE Paketleyici
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo [1/2] PyInstaller kontrol ediliyor...
"%PY%" -m pip install -q pyinstaller

echo [2/2] VECTOR-APEX.exe derleniyor (dist\VECTOR-APEX.exe)...
"%PY%" -m PyInstaller --noconfirm --onefile --name "VECTOR-APEX" ^
  --add-data "frontend\dist;frontend\dist" ^
  --paths "backend" ^
  backend\server.py

echo.
echo Tamamlandi! Cikti: %~dp0dist\VECTOR-APEX.exe
pause
