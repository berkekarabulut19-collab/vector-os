# language: PowerShell, file: android_app/build_apk.ps1, target: Windows 11 + Android SDK 36
# Compiles a REAL, signed, installable JARVIS-OS.apk with native UDP Wake-on-LAN + embedded React HUD!
$ErrorActionPreference = "Stop"

$AndroidRoot = $PSScriptRoot
$ProjectRoot = Split-Path -Parent $AndroidRoot
$SdkRoot     = Join-Path $env:LOCALAPPDATA "Android\Sdk"
$BuildTools  = Join-Path $SdkRoot "build-tools\36.1.0"
$AndroidJar  = Join-Path $SdkRoot "platforms\android-36\android.jar"
$JdkBin      = "C:\Program Files\Android\Android Studio\jbr\bin"

$Aapt2     = Join-Path $BuildTools "aapt2.exe"
$D8        = Join-Path $BuildTools "d8.bat"
$Zipalign  = Join-Path $BuildTools "zipalign.exe"
$Apksigner = Join-Path $BuildTools "apksigner.bat"
$Javac     = Join-Path $JdkBin "javac.exe"
$Keytool   = Join-Path $JdkBin "keytool.exe"

$BuildDir  = Join-Path $AndroidRoot "build"
$DistDir   = Join-Path $AndroidRoot "dist"
$AssetsWww = Join-Path $AndroidRoot "assets\www"
$Keystore  = Join-Path $AndroidRoot "jarvis_release.jks"

Write-Host "[1/6] Hazırlık & React HUD APK içine gömülüyor..." -ForegroundColor Cyan
Remove-Item $BuildDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path "$BuildDir\res_flat", "$BuildDir\gen", "$BuildDir\classes", "$BuildDir\dex", $DistDir -Force | Out-Null
Remove-Item $AssetsWww -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $AssetsWww -Force | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "frontend\dist\*") -Destination $AssetsWww -Recurse -Force

# Embed RIOT's real LAN IP, MAC, and API token into apk_defaults.json so phone needs ZERO typing!
$cfg = Get-Content (Join-Path $ProjectRoot "config.json") -Raw | ConvertFrom-Json
$lanIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -notlike "*Loopback*" -and $_.InterfaceAlias -notlike "*Radmin*" -and $_.IPAddress -like "192.168.*" } | Select-Object -First 1 -ExpandProperty IPAddress)
if (-not $lanIp) { $lanIp = "192.168.1.107" }
$bcast = ($lanIp -replace '\.\d+$', '.255')
$defaults = @{
    local_url          = "http://${lanIp}:8765"
    api_token          = $cfg.api_token
    pc_mac_address     = $cfg.pc_mac_address
    broadcast_ip       = $bcast
    cloud_beacon_topic = $cfg.cloud_beacon_topic
    gemini_api_key     = $cfg.gemini_api_key
}
$defaults | ConvertTo-Json | Set-Content (Join-Path $AssetsWww "apk_defaults.json") -Encoding UTF8
Write-Host "      Gömülü PC: http://${lanIp}:8765 | MAC: $($cfg.pc_mac_address) | Broadcast: $bcast" -ForegroundColor Gray

Write-Host "[2/6] aapt2 kaynak derleme & paketleme..." -ForegroundColor Cyan
& $Aapt2 compile --dir (Join-Path $AndroidRoot "res") -o "$BuildDir\res_flat\resources.zip"
& $Aapt2 link `
    -I $AndroidJar `
    --manifest (Join-Path $AndroidRoot "AndroidManifest.xml") `
    --java "$BuildDir\gen" `
    -A (Join-Path $AndroidRoot "assets") `
    -o "$BuildDir\base.apk" `
    "$BuildDir\res_flat\resources.zip"

Write-Host "[3/6] Java 11 uyumlu derleme (MainActivity + Native UDP WoL)..." -ForegroundColor Cyan
$javaFiles = @(
    (Join-Path $AndroidRoot "src\com\jarvis\os\MainActivity.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\EdgeNeuralTts.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\JarvisAutoSenderService.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\JarvisNotificationService.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\FloatingOrbService.java"),
    (Join-Path $BuildDir "gen\com\jarvis\os\R.java")
)
& $Javac --release 11 -classpath $AndroidJar -d "$BuildDir\classes" @javaFiles

Write-Host "[4/6] d8 DEX dönüştürme..." -ForegroundColor Cyan
$classFiles = Get-ChildItem -Path "$BuildDir\classes" -Recurse -Filter "*.class" | Select-Object -ExpandProperty FullName
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
& $D8 --min-api 24 --lib $AndroidJar --output "$BuildDir\dex" @classFiles

Write-Host "[5/6] classes.dex APK'ya ekleniyor & zipalign..." -ForegroundColor Cyan
$VenvPy = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
& $VenvPy -c "import zipfile; z = zipfile.ZipFile(r'$BuildDir\base.apk', 'a', zipfile.ZIP_DEFLATED); z.write(r'$BuildDir\dex\classes.dex', 'classes.dex'); z.close()"

& $Zipalign -f 4 "$BuildDir\base.apk" "$BuildDir\aligned.apk"

Write-Host "[6/6] APK imzalanıyor (JARVIS-OS.apk)..." -ForegroundColor Cyan
$ErrorActionPreference = "Continue"
if (-not (Test-Path $Keystore)) {
    & $Keytool -genkeypair -keystore $Keystore -storepass jarvis2026 -keypass jarvis2026 -alias jarvis -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=JARVIS OS, OU=RIOT, O=Stark, C=TR" 2>&1 | Out-Null
}
$OutApk = Join-Path $DistDir "JARVIS-OS.apk"
& $Apksigner sign --ks $Keystore --ks-pass pass:jarvis2026 --key-pass pass:jarvis2026 --ks-key-alias jarvis --out $OutApk "$BuildDir\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "apksigner failed with exit code $LASTEXITCODE" }
& $Apksigner verify --verbose $OutApk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed" }
$ApexApk = Join-Path $DistDir "APEX.apk"
Copy-Item -Path $OutApk -Destination $ApexApk -Force

$sizeKb = [math]::Round((Get-Item $ApexApk).Length / 1KB, 1)
Write-Host "`n[PASS] GERÇEK ANDROID APK HAZIR: $ApexApk ($sizeKb KB)" -ForegroundColor Green
