# language: PowerShell, file: scripts/start_jarvis.ps1, target: Windows 11
param(
    [switch]$NoWindow,
    [switch]$NoTunnel
)

$ErrorActionPreference = "SilentlyContinue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $ProjectRoot "backend"

function Get-JarvisHealth {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/version" -TimeoutSec 2
        return $resp
    } catch {
        return $null
    }
}

$needStart = $true
$health = Get-JarvisHealth
if ($health -and $health.ok) {
    # Replace backend automatically if it is an older version or running on a non-Default isolated desktop!
    if (($health.desktop -and ($health.desktop -ne "Default")) -or ($health.version -ne "17.4.0")) {
        if ($health.pid) {
            Stop-Process -Id ([int]$health.pid) -Force -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 600
        }
        $needStart = $true
    } else {
        $needStart = $false
    }
}

if ($needStart) {
    if ($NoTunnel) { $env:JARVIS_NO_TUNNEL = "1" }
    Start-Process -FilePath $VenvPython -ArgumentList "server.py" -WorkingDirectory $BackendDir -WindowStyle Hidden
    for ($i = 0; $i -lt 48; $i++) {
        $h = Get-JarvisHealth
        if ($h -and $h.ok) { break }
        Start-Sleep -Milliseconds 250
    }
}

if (-not $NoWindow) {
    # Launch TRUE Native Windows Desktop App (pywebview WebView2 — zero browser bars!)
    Start-Process -FilePath $VenvPython -ArgumentList "desktop_app.py" -WorkingDirectory $BackendDir -WindowStyle Hidden
}
