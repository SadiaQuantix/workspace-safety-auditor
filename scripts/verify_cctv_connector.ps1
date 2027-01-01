# Run from repository root: powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_cctv_connector.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Archive = Join-Path $Root "dist\WorkspaceSafetyCCTV-Windows.zip"
$ExtractRoot = Join-Path $Root "dist\cctv_connector_final"
if (Test-Path $Archive) {
    if (Test-Path $ExtractRoot) { Remove-Item $ExtractRoot -Recurse -Force }
    Expand-Archive -LiteralPath $Archive -DestinationPath $ExtractRoot -Force
}
$PackageRoot = Join-Path $ExtractRoot "WorkspaceSafetyCCTV"
$Exe = Join-Path $PackageRoot "WorkspaceSafetyCCTV.exe"
$SourceSecrets = Join-Path $Root ".streamlit\secrets.toml"
$TargetSecretsDir = Join-Path $PackageRoot ".streamlit"
$TargetSecrets = Join-Path $TargetSecretsDir "secrets.toml"
$CameraId = "f8254016-3fc3-48f4-8fd8-9e161362b04e"
$Python = "D:\Conda-Envs\aiml\python.exe"
if (-not (Test-Path $Python)) { $Python = (Get-Command python -ErrorAction Stop).Source }

Write-Host "[1/5] Checking extracted portable package..."
if (-not (Test-Path $Exe)) { throw "Packaged EXE not found: $Exe. Extract the existing ZIP to dist\cctv_connector_final first." }
$Model = Join-Path $PackageRoot "_internal\outputs\runs\ppe_yolo11n_full\weights\best.pt"
if (-not (Test-Path $Model)) { throw "Bundled PPE model is missing: $Model" }
if ((Get-Item $Model).Length -lt 1000000) { throw "Bundled PPE model is unexpectedly small." }
Write-Host "EXE and bundled model found."
$DiscoveryExe = Join-Path $PackageRoot "DiscoverONVIFCameras.exe"
if (-not (Test-Path $DiscoveryExe)) { Write-Warning "ONVIF discovery helper is missing from this older extracted package; rebuild after pulling latest main." } else { Write-Host "ONVIF discovery helper found." }

Write-Host "[2/5] Checking and copying external Supabase project configuration..."
if (-not (Test-Path $SourceSecrets)) { throw "Local .streamlit\secrets.toml not found. Do not paste credentials into chat." }
$ConfigText = Get-Content -Raw $SourceSecrets
if ($ConfigText -match "sb_secret_") { throw "Service-role/secret key detected. Use the Supabase publishable/anon key; never use a service-role key for login." }
if ($ConfigText -notmatch "(?m)^\s*SUPABASE_URL\s*=") { throw "SUPABASE_URL is missing from .streamlit\secrets.toml." }
if ($ConfigText -notmatch "(?m)^\s*SUPABASE_(ANON_KEY|KEY)\s*=") { throw "SUPABASE_ANON_KEY (publishable/anon key) is missing from .streamlit\secrets.toml." }
New-Item -ItemType Directory -Force -Path $TargetSecretsDir | Out-Null
Copy-Item -LiteralPath $SourceSecrets -Destination $TargetSecrets -Force
Write-Host "External config copied. Key values were not displayed."

Write-Host "[3/5] Checking packaged EXE command interface..."
# Capture native stdout/stderr to files so harmless Streamlit startup warnings
# cannot become terminating NativeCommandError records under PowerShell.
$HelpOut = Join-Path $env:TEMP ("wsa-cctv-help-" + [guid]::NewGuid().ToString("N") + ".out")
$HelpErr = Join-Path $env:TEMP ("wsa-cctv-help-" + [guid]::NewGuid().ToString("N") + ".err")
try {
    $HelpProcess = Start-Process -FilePath $Exe -ArgumentList "--help" -Wait -PassThru -NoNewWindow -RedirectStandardOutput $HelpOut -RedirectStandardError $HelpErr
    $Help = ""
    if (Test-Path $HelpOut) { $Help += Get-Content -Raw $HelpOut }
    if (Test-Path $HelpErr) { $Help += Get-Content -Raw $HelpErr }
    if ($HelpProcess.ExitCode -ne 0 -or $Help -notmatch "--camera-id" -or $Help -notmatch "--test-pattern") {
        throw "Packaged EXE help check failed (exit code $($HelpProcess.ExitCode))."
    }
    Write-Host "EXE command interface passed."
}
finally {
    Remove-Item -LiteralPath $HelpOut,$HelpErr -Force -ErrorAction SilentlyContinue
}

Write-Host "[4/5] Running repository tests..."
$env:PYTHONPATH = Join-Path $Root "src"
& $Python -m pytest tests -q
if ($LASTEXITCODE -ne 0) { throw "Repository tests failed. Packaged synthetic test was not started." }
Write-Host "Repository tests passed."

Write-Host "[5/5] Starting packaged synthetic remote CCTV test..."
Write-Host "This uses a synthetic image, NOT a physical camera."
Write-Host "Sign in with your own Supabase account when prompted."
Write-Host "After the agent says it is running, check the CCTV tab in the hosted app."
Write-Host "Press Ctrl+C in this terminal when the hosted preview has updated."
& $Exe --camera-id $CameraId --fps 0.5 --test-pattern
