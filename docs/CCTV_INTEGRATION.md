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
3. On a PC connected to the same local network, install the project and its Python requirements.
4. Configure the PC's local `.streamlit/secrets.toml` with the same Supabase project URL and publishable `SUPABASE_ANON_KEY`. Never use a service-role key.
5. Run the site agent from the project folder. It authenticates the user, checks ownership of the selected camera profile, then asks for the RTSP URL using hidden terminal input.
6. Keep the site agent and PC running. The CCTV tab shows online/offline state, latest annotated preview, and active model observations.

Example command (advanced/manual setup only):

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5

The test-pattern command validates cloud transport only; it does not connect to a physical camera:

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5 --test-pattern

### Important current limitation

A customer-friendly one-click Windows installer, automatic AI model download, and unattended connector setup are **not implemented yet**. The current site agent requires a technical manual setup and a local copy of the trained model file. Do not present the current flow as a one-click customer experience.

The trained model weights are not stored in this repository. A distributable installer cannot be completed until the project owner provides an approved model artifact and a stable, access-controlled or intentionally public distribution location. The hosted app itself cannot read the user's local CCTV network.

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
