# language: PowerShell, file: scripts/start_jarvis.ps1, target: Windows 11
param(
    [switch]$NoWindow,
    [switch]$NoTunnel
)

$ErrorActionPreference = "SilentlyContinue"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    $VenvPython = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $VenvPython) { $VenvPython = "python" }
$BackendDir = Join-Path $ProjectRoot "backend"

function Get-ApexHealth {
    try {
        return Invoke-RestMethod -Uri "http://127.0.0.1:8765/api/version" -TimeoutSec 2
    } catch {
        return $null
    }
}

function Stop-AllApexServers {
    $pids = @()
    Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.OwningProcess -gt 4) { $pids += [int]$_.OwningProcess }
    }
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "server\.py" } | ForEach-Object {
        $pids += [int]$_.ProcessId
    }
    $pids | Select-Object -Unique | ForEach-Object {
        Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Milliseconds 600
}

$needStart = $true
$health = Get-ApexHealth
$hasPortListener = [bool](Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue)

if ($health -and $health.ok) {
    $stale = $false
    try {
        if ($health.pid) {
            $p = Get-Process -Id ([int]$health.pid) -ErrorAction SilentlyContinue
            $srvFile = Get-Item (Join-Path $BackendDir "server.py") -ErrorAction SilentlyContinue
            if ($p -and $srvFile -and ($srvFile.LastWriteTime -gt $p.StartTime)) {
                $stale = $true
            }
        }
    } catch {}
    if ($stale -or ($health.desktop -and ($health.desktop -ne "Default"))) {
        Stop-AllApexServers
        $needStart = $true
    } else {
        $needStart = $false
    }
} elseif ($hasPortListener) {
    # Port 8765 is held by a frozen/deadlocked old process -> terminate it forcefully!
    Stop-AllApexServers
    $needStart = $true
}

if ($needStart) {
    if ($NoTunnel) { $env:JARVIS_NO_TUNNEL = "1" }
    Start-Process -FilePath $VenvPython -ArgumentList "server.py" -WorkingDirectory $BackendDir -WindowStyle Hidden
    for ($i = 0; $i -lt 48; $i++) {
        $h = Get-ApexHealth
        if ($h -and $h.ok) { break }
        Start-Sleep -Milliseconds 250
    }
}

if (-not $NoWindow) {
    $ts = [int][double]::Parse((Get-Date -UFormat %s))
    $url = "http://127.0.0.1:8765/?mode=desktop&v=$ts"
    $hasWebview = $false
    try {
        $chk = & $VenvPython -c "import webview; print('OK')" 2>$null
        if ($chk -match "OK") { $hasWebview = $true }
    } catch {}

    if ($hasWebview -and (Test-Path (Join-Path $BackendDir "desktop_app.py"))) {
        $proc = Start-Process -FilePath $VenvPython -ArgumentList "desktop_app.py" -WorkingDirectory $BackendDir -WindowStyle Hidden -PassThru
        Start-Sleep -Milliseconds 1500
        if ($proc.HasExited -and $proc.ExitCode -ne 0) {
            Start-Process $url
        }
    } else {
        $chrome = @("C:\Program Files\Google\Chrome\Application\chrome.exe", "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
        if ($chrome) {
            Start-Process -FilePath $chrome -ArgumentList "--app=$url"
        } else {
            Start-Process $url
        }
    }
}
