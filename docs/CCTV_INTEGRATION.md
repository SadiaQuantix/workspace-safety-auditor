# IP CCTV and NVR/DVR integration

## Current implementation status (2026-12-30)

The repository now contains an **opt-in, site-local RTSP-to-dashboard path**:

- `src/monitoring/rtsp_config.py`: RTSP/RTSPS validation and redacted display values.
- `src/monitoring/rtsp_relay.py`: local RTSP capture with bounded reconnect.
- `src/monitoring/local_rtsp_monitor.py`: passes local RTSP frames through the existing `LivePPEProcessor`, preserving incident suppression, evidence generation and event output.
- `src/dashboard/app.py`: an optional **IP Camera / NVR / DVR (local RTSP)** panel in Live Monitoring. It is enabled only when `WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP=1`.
- `scripts/run_cctv_remote_free.ps1`: starts the local app and a free Cloudflare Quick Tunnel for remote browser access.
- `tests/test_local_rtsp_monitor.py`: tests frame routing, disconnected streams and URL rejection.

This is not a hosted RTSP receiver. The local Streamlit process must run on a Windows PC that can reach the camera/NVR over its LAN. The existing Streamlit Community Cloud deployment cannot directly connect to a private home/shop camera network.

## How the free deployment path works

1. The Windows PC stays powered on and connected to the same LAN as the IP camera/NVR.
2. Run the local Streamlit app with the opt-in RTSP panel enabled.
3. The PowerShell launcher starts a Cloudflare Quick Tunnel. It provides a temporary HTTPS URL without buying a domain or VPS.
4. Sign in through the application's existing authentication. Do not share the temporary URL publicly.
5. In Live Monitoring, enter the camera's RTSP URL (for an NVR, use a channel-specific RTSP URL) and start monitoring.
6. The local process reads the camera stream, runs the existing YOLO PPE detector, and sends generated events/evidence through the existing save pipeline.

The camera URL is accepted as a password-style field and is held in the current Streamlit session only; it is not written to the camera registry or printed in logs. Stop the stream when finished. Do not paste camera credentials into chat or public issues.

## Free-tier and operational limitations

- Cloudflare Quick Tunnel URLs are temporary and may change each time the launcher is restarted.
- The Windows PC, local app, internet connection and camera network must remain online. Closing the terminal or sleeping the PC stops monitoring.
- The local app must have its normal Python dependencies and local Supabase/auth configuration. Cloud-only Streamlit secrets are not automatically copied to the PC.
- This first dashboard adapter supports one local RTSP stream per signed-in browser session. An NVR channel is treated as one stream; multiple channels need separate sessions/expansion work.
- No ONVIF discovery, persistent camera credential vault, hosted relay pairing, or guaranteed remote WebRTC media gateway is implemented.
- A Quick Tunnel is a connectivity option, not a managed production security perimeter. Keep app authentication enabled, use a strong account password, and never publish the tunnel URL.
- No public RTSP port or router port-forwarding is required. Do not expose the camera's RTSP port directly to the internet.

## Browser Webcam

Browser Webcam remains a separate existing WebRTC flow. The RTSP panel is opt-in and does not replace or remove it.

## Security notes

- RTSP credentials remain in the local process memory for the active session and are not persisted by this feature.
- The local RTSP source URL is redacted in status output by `RTSPFrameSource`.
- The existing authenticated save pipeline is reused for events and evidence.
- Do not add a Supabase service-role key to the browser app or local relay.
- For production multi-user CCTV, implement short-lived relay pairing, revocation, ownership-enforced camera metadata, private media transport, and two-tenant isolation tests before broad deployment.

## Verification boundary

Automated tests can verify URL validation, adapter behavior, frame routing and the existing application workflows. They cannot prove compatibility with an unprovided camera/NVR, router, ISP NAT behavior, or the temporary tunnel in the user's network. A real camera stream and remote access test are still required before calling the end-to-end CCTV deployment production-ready.
