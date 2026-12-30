# Local Windows RTSP relay prototype

This prototype runs on a Windows PC on the same LAN as an RTSP IP camera or
NVR/DVR. It reads the stream locally and passes frames through the existing
YOLO PPE processor. It is free to run with the project's existing dependencies.

## Requirements

- Windows PC on the same network as the camera/NVR.
- RTSP stream enabled on the camera/NVR.
- Python environment with this project's `requirements.txt` installed.
- Model file at `models/best.pt` (or provide `--model`).

## Start in PowerShell

From the repository root:

```powershell
$env:WORKSPACE_SAFETY_RTSP_URL = "rtsp://USERNAME:PASSWORD@192.168.1.50:554/STREAM_PATH"
D:\Conda-Envs\aiml\python.exe scripts\run_rtsp_relay.py --name "Shop NVR Channel 1" --camera-id "shop-nvr-01"
```

Replace the sample address and stream path with the values supplied by the
camera/NVR manufacturer. Do not commit the URL or paste it into screenshots,
issues, chat, or logs. The runner intentionally accepts the URL from an
environment variable rather than a command-line argument.

Press **Q** in the preview window or **Ctrl+C** in the terminal to stop.
Use `--headless` to run without a preview window.

## Local outputs

- Evidence images: `outputs/local_cctv/<camera-id>/evidence/`
- Event CSV: `outputs/local_cctv/<camera-id>/events.csv`

The runner uses the existing incident suppression in `LivePPEProcessor`.
Events remain local and are not automatically uploaded to the hosted
Streamlit app or Supabase.

## Security and current boundary

- Camera credentials stay in the local process and are not sent to Streamlit.
- The runner opens no listening port and does not expose RTSP to the internet.
- It uses bounded reconnect backoff and RTSP read/open timeouts.
- Do not use a camera's default password; set a unique strong password and
  restrict camera access to the local network.
- This is **not** a remote viewing gateway and does not add IP Camera/NVR
  controls to the hosted dashboard. It provides local CCTV-to-YOLO processing.
- Remote viewing without paid hosting needs a separate, authenticated,
  free-tier-compatible networking/media design and real device testing. Do not
  expose an unauthenticated preview server or forward RTSP ports on the router.

## Test status

Automated tests are run by the GitHub Actions workflow at
`.github/workflows/tests.yml`. Hardware acceptance still requires a real
RTSP camera/NVR on the user's local network.
