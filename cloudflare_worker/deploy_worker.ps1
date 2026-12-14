# language: PowerShell, file: cloudflare_worker/deploy_worker.ps1, target: Windows 11
# One-click Cloudflare Worker v22.0 Deploy + Sandbase AI (Kimi K3.1 Pro + GPT-6.2-Astra + Fable-5.2)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== VECTOR-APEX WORKER v22.0 CLOUDFLARE DEPLOY ===" -ForegroundColor Cyan
$cfgPath = Join-Path (Split-Path $PSScriptRoot -Parent) "runtime\config.json"
if (Test-Path $cfgPath) {
    $cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
    if ($cfg.sandbase_api_key) {
        Write-Host "[1/2] SANDBASE_API_KEY Cloudflare Secret olarak yukleniyor..." -ForegroundColor Yellow
        $cfg.sandbase_api_key | npx wrangler secret put SANDBASE_API_KEY
    }
}
Write-Host "[2/2] Worker v22.0 (Kimi K3.1 Pro + 16K + reset_ts) deploy ediliyor..." -ForegroundColor Green
npx wrangler deploy
Write-Host "TAMAMLANDI! Canli kontrol: https://aegis-super-brain.aegis-os-riot.workers.dev/v1/limits" -ForegroundColor Cyan
