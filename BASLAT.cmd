@echo off
chcp 65001 >nul
title VECTOR-APEX AI STUDIO
color 0B
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

for /f "usebackq tokens=*" %%i in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.*' } | Select-Object -First 1 -ExpandProperty IPAddress)"`) do set "LAN_IP=%%i"
if "%LAN_IP%"=="" set "LAN_IP=127.0.0.1"

echo ============================================================
echo   VECTOR-APEX AI + CODEX + VOXAGAME BASLATILIYOR
echo   PC Adresi      : http://127.0.0.1:8765
echo   Telefon Adresi : http://%LAN_IP%:8765
echo   OpenAI /v1 API : http://127.0.0.1:8765/v1
echo ============================================================
echo.

start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8765"
cd /d "%~dp0backend"
"%PY%" server.py
pause
