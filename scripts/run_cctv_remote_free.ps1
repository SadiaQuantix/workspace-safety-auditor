$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = "D:\Conda-Envs\aiml\python.exe"
if (-not (Test-Path $Python)) { $Python = (Get-Command python -ErrorAction Stop).Source }
$SecretsFile = Join-Path $Root ".streamlit\secrets.toml"
if (-not (Test-Path $SecretsFile) -and (-not $env:SUPABASE_URL -or -not $env:SUPABASE_ANON_KEY)) {
    Write-Error "Local sign-in config missing. Add SUPABASE_URL and SUPABASE_ANON_KEY to .streamlit/secrets.toml or set them as environment variables, then rerun."
    exit 1
}

$Cloudflared = Join-Path $Root "tools\cloudflared.exe"
if (-not (Test-Path $Cloudflared)) {
    New-Item -ItemType Directory -Force -Path (Split-Path $Cloudflared) | Out-Null
    Write-Host "Downloading Cloudflare Tunnel client (free Quick Tunnel)..."
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $Cloudflared
}

$env:WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP = "1"
Write-Host "Starting the local Workspace Safety Auditor. Keep this PC powered on and connected to the camera network."
$App = Start-Process -FilePath $Python -ArgumentList @("-m","streamlit","run","src/dashboard/app.py","--server.address","127.0.0.1","--server.port","8501","--server.headless","true") -PassThru -WorkingDirectory $Root
Start-Sleep -Seconds 8
try {
    Write-Host "Opening a free temporary HTTPS tunnel. Copy the trycloudflare.com URL shown below."
    Write-Host "Sign in to the app normally. Do not share the tunnel URL publicly."
    & $Cloudflared tunnel --url http://127.0.0.1:8501
}
finally {
    if ($App -and -not $App.HasExited) { Stop-Process -Id $App.Id -Force }
}
