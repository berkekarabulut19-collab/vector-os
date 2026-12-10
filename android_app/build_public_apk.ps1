# language: PowerShell, file: android_app/build_public_apk.ps1, target: Windows 11 + Android SDK 36
# Builds a 100% CLEAN PUBLIC DISTRIBUTABLE VECTOR-OS-PUBLIC.apk (ZERO personal keys, ZERO personal MAC/token!)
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

$BuildDir  = Join-Path $AndroidRoot "build_public"
$DistDir   = Join-Path $AndroidRoot "dist"
$AssetsWww = Join-Path $AndroidRoot "assets\www"
$Keystore  = Join-Path $AndroidRoot "jarvis_release.jks"

Write-Host "[1/6] PUBLIC APK hazırlığı (sıfır kişisel veri)..." -ForegroundColor Cyan
Remove-Item $BuildDir -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path "$BuildDir\res_flat", "$BuildDir\gen", "$BuildDir\classes", "$BuildDir\dex", $DistDir -Force | Out-Null
Remove-Item $AssetsWww -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $AssetsWww -Force | Out-Null
Copy-Item -Path (Join-Path $ProjectRoot "frontend\dist\*") -Destination $AssetsWww -Recurse -Force

# Clean public defaults — triggers Onboarding Wizard for every new user!
@{
    public_release     = $true
    local_url          = ""
    api_token          = ""
    pc_mac_address     = ""
    broadcast_ip       = "255.255.255.255"
    cloud_beacon_topic = ""
    gemini_api_key     = ""
} | ConvertTo-Json | Set-Content (Join-Path $AssetsWww "apk_defaults.json") -Encoding UTF8

& $Aapt2 compile --dir (Join-Path $AndroidRoot "res") -o "$BuildDir\res_flat\resources.zip"
& $Aapt2 link -I $AndroidJar --manifest (Join-Path $AndroidRoot "AndroidManifest.xml") --java "$BuildDir\gen" -A (Join-Path $AndroidRoot "assets") -o "$BuildDir\base.apk" "$BuildDir\res_flat\resources.zip"

$javaFiles = @(
    (Join-Path $AndroidRoot "src\com\jarvis\os\MainActivity.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\EdgeNeuralTts.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\JarvisAutoSenderService.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\JarvisNotificationService.java"),
    (Join-Path $AndroidRoot "src\com\jarvis\os\FloatingOrbService.java"),
    (Join-Path $BuildDir "gen\com\jarvis\os\R.java")
)
& $Javac --release 11 -classpath $AndroidJar -d "$BuildDir\classes" @javaFiles

$classFiles = Get-ChildItem -Path "$BuildDir\classes" -Recurse -Filter "*.class" | Select-Object -ExpandProperty FullName
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
& $D8 --min-api 24 --lib $AndroidJar --output "$BuildDir\dex" @classFiles

$VenvPy = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
& $VenvPy -c "import zipfile; z = zipfile.ZipFile(r'$BuildDir\base.apk', 'a', zipfile.ZIP_DEFLATED); z.write(r'$BuildDir\dex\classes.dex', 'classes.dex'); z.close()"
& $Zipalign -f 4 "$BuildDir\base.apk" "$BuildDir\aligned.apk"

$ErrorActionPreference = "Continue"
if (-not (Test-Path $Keystore)) {
    & $Keytool -genkeypair -keystore $Keystore -storepass jarvis2026 -keypass jarvis2026 -alias jarvis -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=VECTOR OS, OU=Public, O=Vector, C=TR" 2>&1 | Out-Null
}
$OutApk = Join-Path $DistDir "VECTOR-OS-PUBLIC.apk"
& $Apksigner sign --ks $Keystore --ks-pass pass:jarvis2026 --key-pass pass:jarvis2026 --ks-key-alias jarvis --out $OutApk "$BuildDir\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }
& $Apksigner verify $OutApk
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed" }
$sizeKb = [math]::Round((Get-Item $OutApk).Length / 1KB, 1)
Write-Host "[PASS] PUBLIC APK HAZIR: $OutApk ($sizeKb KB)" -ForegroundColor Green
