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
Write-Host ("Model: {0} ({1:N2} MB)" -f $Model, ($ModelSize / 1MB))
& $Python -m pip install --upgrade pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller." }
$Dist = Join-Path $Root "build\cctv_connector"
$Work = Join-Path $Root "build\pyinstaller_work"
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
    "--collect-all", "torch",
    "--collect-all", "torchvision",
    "--hidden-import", "monitoring.local_rtsp_monitor",
    "--hidden-import", "monitoring.live_camera",
    "--hidden-import", "monitoring.rtsp_config",
    "scripts\run_cctv_site_agent.py"
)
& $Python -m PyInstaller @PyArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed. No package was created." }
$Bundle = Join-Path $Dist "WorkspaceSafetyCCTV"
$Readme = Join-Path $Bundle "FIRST_RUN.txt"
@'
WORKSPACE SAFETY AUDITOR — CCTV SITE CONNECTOR

This is a portable packaged connector, not yet a guided consumer installer.
The package includes the trained PPE model.

The current agent still requires a camera profile ID and account sign-in.
Keep this Windows PC on the same local network as the camera/NVR and connected
to the internet. Outbound HTTPS is used; router port forwarding is not required.

Never share your camera password or RTSP URL. The stream URL is entered locally
and is not sent to the hosted dashboard. Keep this PC powered on while monitoring.

Remote display is a low-rate JPEG preview, not continuous video/audio streaming.
'@ | Set-Content -Encoding UTF8 $Readme
$Archive = Join-Path $Root "dist\WorkspaceSafetyCCTV-Windows.zip"
New-Item -ItemType Directory -Force -Path (Split-Path $Archive) | Out-Null
if (Test-Path $Archive) { Remove-Item $Archive -Force }
Compress-Archive -Path $Bundle -DestinationPath $Archive -CompressionLevel Optimal
Write-Host "BUILD COMPLETE"
Write-Host "Package: $Archive"
Write-Host "This is a portable packaged connector, not an MSI installer."
