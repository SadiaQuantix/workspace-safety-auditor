# IP CCTV and NVR/DVR integration

## Customer connection guide

The **CCTV** tab is separate from **Laptop Webcam**. A user can register multiple IP cameras or NVR/DVR channels under their own signed-in account.

### What the user needs

- An IP camera or NVR/DVR that supports RTSP or RTSPS. Analog cameras need a DVR that exposes an RTSP stream.
- The camera/NVR and the site connector PC on the same local network (same router/LAN). They do not have to use the exact same Wi-Fi radio: for example, an Ethernet-wired NVR and a Wi-Fi laptop can work when both are on the same router/LAN.
- Internet access on the site connector PC for outbound HTTPS uploads.
- Camera/NVR IP address, RTSP port, channel/stream path, and camera login.
- A PC that remains powered on and connected while remote monitoring is needed.

No inbound router port-forwarding is required. A browser running on the hosted Streamlit site cannot directly reach a private home/shop LAN.

### Current connection flow

1. Sign in to Workspace Safety Auditor and open **CCTV**.
2. Read the network and compatibility checklist, then register the camera/NVR profile.
3. On a PC connected to the same local network, install the portable connector ZIP (or use the project Python setup).
4. For the portable EXE, copy `.streamlit/secrets.example.toml` to `.streamlit/secrets.toml` beside the EXE, then enter the Supabase project URL and publishable/anon key. The EXE checks this external config; it does not contain account credentials. Never use a service-role key. For the Python setup, use the project's existing `.streamlit/secrets.toml`.
5. Run the site agent with the camera profile ID. It authenticates the user, checks ownership of the selected camera profile, then asks for the RTSP URL using hidden terminal input.
6. Keep the site agent and PC running. The CCTV tab shows online/offline state, latest annotated preview, and active model observations.

Example command (advanced/manual setup only):

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5

The test-pattern command validates cloud transport only; it does not connect to a physical camera:

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5 --test-pattern

### Important current limitation

A portable Windows packaging script is now available at `scripts/build_cctv_connector.ps1`. It packages the site agent and the local `best.pt` model into `dist/WorkspaceSafetyCCTV-Windows.zip` using PyInstaller. Run it from the repository root in the existing Python environment after the trained model is present at `outputs/runs/ppe_yolo11n_full/weights/best.pt` (or `models/best.pt`).

This is a **portable packaged connector**, not yet a polished guided installer/MSI. It still requires a camera profile ID and account sign-in. It has not been built or field-tested on a Windows machine in CI, and real physical CCTV acceptance testing remains outstanding. Do not present it as a finished one-click customer experience.

## Network and RTSP checklist

- The camera/NVR and connector PC must be able to communicate over the local network. Guest Wi-Fi/client isolation can block this even when both devices show the same Wi-Fi name.
- Check that RTSP is enabled in the camera/NVR settings.
- The default RTSP port is often 554, but manufacturers may change it.
- NVR users must select the correct channel and stream profile (main or sub-stream).
- Some consumer cameras do not expose RTSP. Check the manufacturer's documentation before purchasing or attempting setup.
- Example format only: `rtsp://username:password@192.168.1.50:554/stream-path`.
- Camera credentials are separate from the Workspace Safety Auditor account credentials. Use a dedicated read-only camera account if supported.
- Never paste the full RTSP URL or password into chat, screenshots, GitHub, or support tickets.

## Privacy and data flow

The site agent runs on the user's own PC, reads RTSP locally, performs YOLO PPE inference locally, and uploads annotated JPEG previews and incident evidence over outbound HTTPS. RTSP URLs and camera passwords are not uploaded or persisted in the cloud. Camera profiles, status rows, preview objects, events and alerts are scoped to the signed-in account by Supabase RLS and private Storage policies.

## Transport and free-tier limits

- Remote CCTV is a low-rate near-live JPEG preview, not continuous full-motion video/audio or browser WebRTC.
- Default publishing is approximately one annotated image every two seconds, up to 720 px width.
- One agent process is needed per active camera.
- Supabase free-tier storage, egress and request quotas apply; this is not unlimited free video hosting.
- The site PC must remain on; sleep, shutdown, network loss or agent exit stops remote updates.
- No ONVIF auto-discovery, continuous video playback, audio, PTZ, mobile push notifications, hosted media gateway, or one-click customer installer is implemented.
- Real physical CCTV acceptance testing is still outstanding. Synthetic test mode verifies account authentication and remote preview transport only.

## Laptop Webcam

Laptop Webcam is a separate browser/WebRTC feature. It uses browser camera permissions and does not require an IP CCTV RTSP URL or the remote site agent.
