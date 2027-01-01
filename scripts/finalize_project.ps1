# Run from the project root after activating the aiml environment.
# This is the single local finalization command for tests, dashboard rendering,
# the Windows CCTV package, and the complete source/model release archive.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = (Get-Command python -ErrorAction Stop).Source
Write-Host "[1/5] Checking Python environment..."
& $Python -c "import sys, streamlit, ultralytics, cv2, pandas, numpy, plotly, PIL, supabase, streamlit_webrtc; assert sys.version_info >= (3,11)"
if ($LASTEXITCODE -ne 0) { throw "The active Python environment is missing required project dependencies." }

Write-Host "[2/5] Running complete automated test suite..."
$env:PYTHONPATH = Join-Path $Root "src"
& $Python -m pytest tests -q
if ($LASTEXITCODE -ne 0) { throw "Automated tests failed." }

Write-Host "[3/5] Rendering every dashboard tab in an isolated smoke test..."
& $Python scripts/smoke_dashboard.py
if ($LASTEXITCODE -ne 0) { throw "Dashboard rendering smoke test failed." }

Write-Host "[4/5] Validating/building the Windows CCTV connector..."
$Archive = Join-Path $Root "dist\WorkspaceSafetyCCTV-Windows.zip"
$RequiredEntries = @(
    "WorkspaceSafetyCCTV/WorkspaceSafetyCCTV.exe",
    "WorkspaceSafetyCCTV/DiscoverONVIFCameras.exe",
    "WorkspaceSafetyCCTV/Start-CCTV-Connector.cmd",
    "WorkspaceSafetyCCTV/Discover-CCTV-Cameras.cmd",
    "WorkspaceSafetyCCTV/FIRST_RUN.txt",
    "WorkspaceSafetyCCTV/.streamlit/secrets.example.toml",
    "WorkspaceSafetyCCTV/_internal/outputs/runs/ppe_yolo11n_full/weights/best.pt"
)
$NeedsBuild = -not (Test-Path $Archive)
if (-not $NeedsBuild) {
    $PackageInputs = @(
        (Join-Path $Root "scripts\build_cctv_connector.ps1"),
        (Join-Path $Root "scripts\run_cctv_site_agent.py"),
        (Join-Path $Root "src\monitoring\live_camera.py"),
        (Join-Path $Root "src\monitoring\local_rtsp_monitor.py"),
        (Join-Path $Root "src\monitoring\rtsp_relay.py"),
        (Join-Path $Root "src\monitoring\rtsp_config.py"),
        (Join-Path $Root "src\monitoring\person_tracking.py"),
        (Join-Path $Root "src\monitoring\tracking_overlay.py"),
        (Join-Path $Root "src\monitoring\incident_window.py"),
        (Join-Path $Root "src\monitoring\evidence_naming.py"),
        (Join-Path $Root "src\detection\threshold_profile.py"),
        (Join-Path $Root "requirements.txt"),
        (Join-Path $Root "outputs\runs\ppe_yolo11n_full\weights\best.pt"),
        (Join-Path $Root "models\best.pt")
    ) | Where-Object { Test-Path $_ }
    $NewestInput = ($PackageInputs | ForEach-Object { (Get-Item $_).LastWriteTime } | Measure-Object -Maximum).Maximum
    if ($NewestInput -gt (Get-Item $Archive).LastWriteTime) { $NeedsBuild = $true }
}
if (-not $NeedsBuild) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $ZipCheck = $null
    try {
        $ZipCheck = [System.IO.Compression.ZipFile]::OpenRead($Archive)
        $Entries = @($ZipCheck.Entries | ForEach-Object { $_.FullName })
        foreach ($Required in $RequiredEntries) {
            if ($Entries -notcontains $Required) { $NeedsBuild = $true; break }
        }
    } catch {
        Write-Warning "Existing CCTV archive is unreadable; it will be rebuilt."
        $NeedsBuild = $true
    } finally {
        if ($ZipCheck) { $ZipCheck.Dispose() }
    }
}
if ($NeedsBuild) {
    & (Join-Path $PSScriptRoot "build_cctv_connector.ps1")
    if ($LASTEXITCODE -ne 0) { throw "CCTV connector build failed." }
}
if (-not (Test-Path $Archive)) { throw "CCTV connector ZIP was not created." }

$Zip = [System.IO.Compression.ZipFile]::OpenRead($Archive)
try {
    $Entries = @($Zip.Entries | ForEach-Object { $_.FullName })
    foreach ($Required in $RequiredEntries) {
        if ($Entries -notcontains $Required) { throw "CCTV package is missing: $Required" }
    }
} finally { $Zip.Dispose() }

Write-Host "Checking packaged executable interface..."
$PackageRoot = Join-Path $Root "dist\cctv_connector_verify"
if (Test-Path $PackageRoot) { Remove-Item $PackageRoot -Recurse -Force }
Expand-Archive -LiteralPath $Archive -DestinationPath $PackageRoot
$Exe = Join-Path $PackageRoot "WorkspaceSafetyCCTV\WorkspaceSafetyCCTV.exe"
$Out = Join-Path $env:TEMP "wsa-cctv-help.out"
$Err = Join-Path $env:TEMP "wsa-cctv-help.err"
try {
    $Process = Start-Process -FilePath $Exe -ArgumentList "--help" -Wait -PassThru -NoNewWindow -RedirectStandardOutput $Out -RedirectStandardError $Err
    $Help = ""
    if (Test-Path $Out) { $Help += Get-Content -Raw $Out }
    if (Test-Path $Err) { $Help += Get-Content -Raw $Err }
    if ($Process.ExitCode -ne 0 -or $Help -notmatch "--camera-id" -or $Help -notmatch "--test-pattern") {
        throw "Packaged connector command-line verification failed."
    }
} finally {
    Remove-Item -LiteralPath $Out,$Err -Force -ErrorAction SilentlyContinue
}

Write-Host "[5/5] Creating a complete source + model release archive..."
$ReleaseDir = Join-Path $Root "outputs\releases"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$Release = Join-Path $ReleaseDir "workspace_safety_auditor_$Stamp.zip"
& $Python scripts/package_release.py --output $Release
if ($LASTEXITCODE -ne 0) { throw "Source/model release archive creation failed." }
if (-not (Test-Path $Release)) { throw "Release archive is missing." }

Write-Host ""
Write-Host "ALL LOCAL FINALIZATION CHECKS PASSED"
Write-Host "CCTV connector: $Archive"
Write-Host "Source/model release: $Release"
Write-Host "No physical CCTV camera was required for these checks."
Write-Host "No src_backup or tests_backup folders were modified."
