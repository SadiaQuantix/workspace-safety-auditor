# IP CCTV and NVR/DVR integration

## Multi-account camera registry

Each signed-in account now has its own cloud camera-profile registry in
Supabase (public.camera_devices). Row Level Security scopes SELECT, INSERT,
UPDATE and DELETE to auth.uid(). Profiles contain only non-secret metadata:
camera name, site label, device type, protocol, host/IP and optional NVR
channel label. The full RTSP URL, username and password are deliberately never
stored in the registry.

In Live Monitoring, users can register multiple camera/NVR profiles, enable or
disable them, delete their own profiles, and select a saved profile to start a
local stream. The RTSP URL is entered as a password field and kept only in the
active Streamlit session. The entered host and protocol are checked against
the selected profile before starting.

The existing Browser Webcam flow remains available. Camera profiles and
detection/evidence data are isolated per authenticated account by Supabase RLS
and private Storage policies.

## Current implementation status (2026-12-30)

The repository contains an opt-in, site-local RTSP-to-dashboard path:

- src/monitoring/rtsp_config.py: RTSP/RTSPS validation and redacted display values.
- src/monitoring/rtsp_relay.py: local RTSP capture with bounded reconnect.
- src/monitoring/local_rtsp_monitor.py: passes local RTSP frames through the existing LivePPEProcessor.
- src/storage/camera_registry_store.py: authenticated per-account camera profile CRUD; credentials are excluded.
- src/dashboard/app.py: private camera registry and local RTSP connection UI, enabled with WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP=1.
- supabase/migrations/20261230133000_user_owned_cctv_camera_registry.sql: camera table and owner-only RLS policies.
- scripts/run_cctv_remote_free.ps1: starts the local app and attempts a free Cloudflare Quick Tunnel.

## Important deployment boundary

This is a multi-account metadata and data-isolation foundation, not yet a
fully hosted multi-site CCTV relay service. The local Streamlit process must
run on a PC that can reach the selected camera's LAN. Each signed-in browser
session has one active local RTSP stream at a time; each account can save
multiple camera profiles. Users at different physical sites still need their
own site-side agent/relay and a secure authenticated media/control channel.
The existing Streamlit Community Cloud app cannot directly reach arbitrary
users' private home/shop/factory camera networks.

## Free local deployment path

1. Keep the Windows PC powered on and connected to the same LAN as the camera/NVR.
2. Start the local dashboard with WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP=1.
3. A free Cloudflare Quick Tunnel can provide temporary HTTPS access if its POST
   endpoint is reachable. Quick Tunnel URLs are temporary and have no uptime
   guarantee.
4. Sign in using the app's normal account authentication.
5. In Live Monitoring, register a profile, then enter its RTSP URL to connect.
6. The local process reads frames and runs YOLO PPE inference. Events and
   evidence use the existing owner-scoped save pipeline.

## Security and free-tier limitations

- No RTSP port forwarding or public camera port is required or recommended.
- RTSP credentials remain in the active Streamlit session memory and are not
  saved to Supabase or the camera profile.
- Camera profile metadata, violation records, alerts and evidence use
  account-scoped RLS/private Storage policies.
- Cloudflare Quick Tunnel is temporary and is not a managed production security perimeter.
- No ONVIF discovery, multi-camera simultaneous inference per session,
  unattended relay pairing/revocation, or hosted media gateway is implemented.
- A physical camera/NVR and remote browser test are still required for
  end-to-end acceptance. Automated tests cannot verify a real camera, ISP NAT,
  router or Cloudflare tunnel behavior.

## Browser Webcam

Browser Webcam remains a separate existing WebRTC flow and is not removed by
the optional local RTSP panel.
