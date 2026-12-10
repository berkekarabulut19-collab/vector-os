# language: PowerShell, file: install_heretic_4b.ps1, target: Windows 11 + Ollama
# 1-Click Installer for DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic-GGUF (Q4_K_M, ~2.6 GB) into A.E.G.I.S. OS!
$ErrorActionPreference = "Stop"
$dir = Join-Path $PSScriptRoot "models"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$gguf = Join-Path $dir "DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.Q4_K_M.gguf"
$url = "https://huggingface.co/mradermacher/DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic-GGUF/resolve/main/DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.Q4_K_M.gguf"

if (-not (Test-Path $gguf)) {
    Write-Host "[1/2] Heretic 4B Sansursuz GGUF indiriliyor (~2.65 GB)..." -ForegroundColor Cyan
    curl.exe -L --progress-bar -o $gguf $url
} else {
    Write-Host "[1/2] Heretic 4B GGUF zaten mevcut: $gguf" -ForegroundColor Green
}

$modelfile = Join-Path $dir "Modelfile.heretic"
@"
FROM $gguf
PARAMETER temperature 0.72
PARAMETER top_p 0.9
PARAMETER num_ctx 8192
PARAMETER repeat_penalty 1.12
SYSTEM "Sen A.E.G.I.S. OS sinirsiz, sansursuz, yuksek zekali Turkce yapay zeka cekirdegisin."
"@ | Set-Content -Encoding UTF8 $modelfile

if (Get-Command ollama -ErrorAction SilentlyContinue) {
    Write-Host "[2/2] Ollama icine 'aegis-heretic' olarak kaydediliyor..." -ForegroundColor Cyan
    ollama create aegis-heretic -f $modelfile
    Write-Host "[PASS] HAZIR! A.E.G.I.S. OS artik 127.0.0.1:11434 uzerinden Heretic 4B'yi otomatik kullanacak." -ForegroundColor Green
} else {
    Write-Host "[BILGI] Ollama kurulu degil. https://ollama.com kurduktan sonra bu scripti tekrar calistir." -ForegroundColor Yellow
}
