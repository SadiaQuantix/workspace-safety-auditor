# Build the Windows CCTV site connector using the trained local PPE model.
# Run from the repository root in the aiml environment:
# powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\build_cctv_connector.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = (Get-Command python -ErrorAction Stop).Source
$Model = Join-Path $Root "outputs\runs\ppe_yolo11n_full\weights\best.pt"
if (-not (Test-Path $Model)) {
    $Fallback = Join-Path $Root "models\best.pt"
    if (Test-Path $Fallback) { $Model = $Fallback }
    else { throw "Trained model best.pt not found. Expected: $Model" }
}
$ModelSize = (Get-Item $Model).Length
if ($ModelSize -lt 1000000) { throw "Model file looks too small; refusing to package." }
Write-Host "Preparing Workspace Safety Auditor CCTV Connector..."
Write-Host ("Python: {0}" -f $Python)
Write-Host ("Model: {0} ({1:N2} MB)" -f $Model, ($ModelSize / 1MB))
& $Python -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11 or newer is required'; import torch, ultralytics, cv2, av, supabase, streamlit_webrtc"
if ($LASTEXITCODE -ne 0) { throw "The selected Python environment is missing a required connector dependency. Activate the aiml environment and install requirements first." }
& $Python -m pip install --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }
$Dist = Join-Path $Root "build\cctv_connector"
$Work = Join-Path $Root "build\pyinstaller_work"
if (Test-Path $Dist) { Remove-Item $Dist -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Dist | Out-Null
$ModelRelative = "outputs\runs\ppe_yolo11n_full\weights\best.pt"
$PyArgs = @(
    "--noconfirm", "--clean", "--onedir",
    "--name", "WorkspaceSafetyCCTV",
    "--distpath", $Dist, "--workpath", $Work,
    "--add-data", "$Model;$(Split-Path -Parent $ModelRelative)",
    "--add-data", "$(Join-Path $Root 'src');src",
    "--paths", (Join-Path $Root "src"),
    "--collect-all", "ultralytics",
    "--collect-all", "cv2",
    "--collect-all", "av",
    "--collect-all", "supabase",
    "--collect-all", "streamlit_webrtc",
    "--copy-metadata", "streamlit",
    "--copy-metadata", "streamlit-webrtc",
    "--copy-metadata", "ultralytics",
    "--copy-metadata", "supabase",
    "--collect-all", "torch",
    "--collect-all", "torchvision",
    "--hidden-import", "monitoring.local_rtsp_monitor",
    "--hidden-import", "monitoring.live_camera",
    "--hidden-import", "monitoring.rtsp_config",
    "scripts\run_cctv_site_agent.py"
)
& $Python -m PyInstaller @PyArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed. No package was created." }
# Build a separate LAN ONVIF discovery helper; it never requests camera credentials.
$DiscoveryArgs = @(
    "--noconfirm", "--clean", "--onefile",
    "--name", "DiscoverONVIFCameras",
    "--distpath", (Join-Path $Dist "WorkspaceSafetyCCTV"),
    "--workpath", (Join-Path $Root "build\pyinstaller_discovery_work"),
    "scripts\discover_onvif_cameras.py"
)
& $Python -m PyInstaller @DiscoveryArgs
if ($LASTEXITCODE -ne 0) { throw "ONVIF discovery helper build failed." }
$Bundle = Join-Path $Dist "WorkspaceSafetyCCTV"
$Readme = Join-Path $Bundle "FIRST_RUN.txt"
$ConfigDir = Join-Path $Bundle ".streamlit"
New-Item -ItemType Directory -Force -Path $ConfigDir | Out-Null
@'
# Copy this file to .streamlit/secrets.toml and replace the placeholders.
SUPABASE_URL = "https://YOUR-PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_PUBLISHABLE_OR_ANON_KEY"
'@ | Set-Content -Encoding UTF8 (Join-Path $ConfigDir "secrets.example.toml")
@'
WORKSPACE SAFETY AUDITOR — CCTV SITE CONNECTOR

This is a portable packaged connector, not a guided installer.
The package includes the trained PPE model.

BEFORE FIRST RUN:
1. Open the .streamlit folder beside this EXE.
2. Copy secrets.example.toml and rename the copy to secrets.toml.
3. Enter your Workspace Safety Auditor Supabase project URL and publishable/anon key.
   Never use a service-role/secret key. These are project settings, not your login.
4. Start the EXE with the camera profile ID shown in the CCTV dashboard.
5. Sign in with your own Workspace Safety Auditor account when prompted.

The current agent still requires a camera profile ID and account sign-in.
Keep this Windows PC on the same local network as the camera/NVR and connected
to the internet. Outbound HTTPS is used; router port forwarding is not required.

Never share your camera password or RTSP URL. The stream URL is entered locally
and is not sent to the hosted dashboard. Keep this PC powered on while monitoring.

Remote display is a low-rate JPEG preview, not continuous video/audio streaming.

Use Discover-CCTV-Cameras.cmd to list ONVIF devices on this same LAN. Discovery does not log in or configure RTSP; cameras without ONVIF discovery must be entered manually.
'@ | Set-Content -Encoding UTF8 $Readme
@'
@echo off
setlocal
set /p CAMERA_ID=Enter the camera profile ID from your signed-in dashboard: 
if "%CAMERA_ID%"=="" (
  echo Camera profile ID is required.
  pause
  exit /b 2
)
"%~dp0WorkspaceSafetyCCTV.exe" --camera-id "%CAMERA_ID%" --fps 0.5
pause
'@ | Set-Content -Encoding ASCII (Join-Path $Bundle "Start-CCTV-Connector.cmd")
@'
@echo off
"%~dp0DiscoverONVIFCameras.exe" %*
pause
'@ | Set-Content -Encoding ASCII (Join-Path $Bundle "Discover-CCTV-Cameras.cmd")
$IsccPath = $null
$IsccCommand = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($IsccCommand) {
    $IsccPath = $IsccCommand.Source
} else {
    foreach ($Candidate in @("$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe")) {
        if (Test-Path $Candidate) { $IsccPath = $Candidate; break }
    }
}
if ($IsccPath) {
    Write-Host ("Compiling Windows setup with Inno Setup: {0}" -f $IsccPath)
    & $IsccPath (Join-Path $Root "installer\WorkspaceSafetyCCTV.iss")
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup installer compilation failed." }
    $Installer = Join-Path $Root "dist\WorkspaceSafetyCCTV-Setup.exe"
    if (-not (Test-Path $Installer)) { throw "Inno Setup returned success but the installer file is missing: $Installer" }
    if ((Get-Item $Installer).Length -lt 1000000) { throw "Windows installer is unexpectedly small; refusing to report a successful build." }
    Write-Host ("Windows installer created: {0} ({1:N2} MB)" -f $Installer, ((Get-Item $Installer).Length / 1MB))
} else {
    Write-Warning "Inno Setup 6 (ISCC.exe) not found. Portable ZIP will be created; compile installer\WorkspaceSafetyCCTV.iss after installing Inno Setup 6."
}
$Archive = Join-Path $Root "dist\WorkspaceSafetyCCTV-Windows.zip"
New-Item -ItemType Directory -Force -Path (Split-Path $Archive) | Out-Null
if (Test-Path $Archive) { Remove-Item $Archive -Force }
Write-Host "Packaging portable ZIP (large PyTorch bundle; this stage can take several minutes)..."
$ZipTimer = [System.Diagnostics.Stopwatch]::StartNew()
Compress-Archive -Path $Bundle -DestinationPath $Archive -CompressionLevel Fastest
$ZipTimer.Stop()
if (-not (Test-Path $Archive) -or (Get-Item $Archive).Length -lt 1000000) { throw "Portable ZIP is missing or unexpectedly small." }
Write-Host ("ZIP packaging finished in {0:N1} seconds." -f $ZipTimer.Elapsed.TotalSeconds)
Write-Host "BUILD COMPLETE"
Write-Host "Package: $Archive"
if ($IsccPath) {
    Write-Host "Windows setup EXE and portable ZIP are ready."
} else {
    Write-Host "Portable ZIP is ready. Install Inno Setup 6 to compile the guided Windows setup EXE."
}
