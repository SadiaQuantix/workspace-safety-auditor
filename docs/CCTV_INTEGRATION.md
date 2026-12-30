# IP CCTV and NVR/DVR integration

## Account-private camera profiles

Every signed-in account can register multiple IP camera and NVR/DVR channel
profiles in Supabase. Row Level Security scopes camera profiles and remote
status rows to auth.uid(). Full RTSP URLs and credentials are never stored in
the camera registry.

## Remote site agent (no inbound port forwarding)

The site agent runs on a Windows/Linux PC that can reach the camera/NVR over
its local network. It signs into Supabase as the account owner, validates that
the selected camera profile belongs to that account, reads RTSP locally,
runs the existing YOLO PPE processor, and publishes annotated JPEG preview
frames using outbound HTTPS to a private Supabase Storage bucket.

The hosted Streamlit dashboard refreshes the latest frame and status. New
PPE incidents and evidence are uploaded under the authenticated owner's
private evidence folder and inserted into the existing owner-scoped event and
alert tables. No RTSP URL or camera password is uploaded.

### Setup

1. Install the repository and its requirements on a PC on the camera's LAN.
2. Configure .streamlit/secrets.toml with SUPABASE_URL and the publishable
   SUPABASE_ANON_KEY for the same project. Never use a service-role key.
3. Sign in to the hosted Workspace Safety Auditor dashboard.
4. Open Live Monitoring, register an IP camera or NVR channel, and select
   its site-agent command.
5. On the camera-site PC, pull the latest repository and run that command
   from the repository root. The agent prompts for the account password and
   RTSP URL using hidden terminal input.
6. Leave the agent process and camera-site PC running. The hosted dashboard
   will show the latest private frame and online/offline status.

Example:

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5

To verify the cloud upload and dashboard without a physical camera, use the synthetic source:

    python scripts/run_cctv_site_agent.py --camera-id YOUR-CAMERA-PROFILE-UUID --fps 0.5 --test-pattern

The test pattern is clearly labelled and does not access any camera. It still requires the local PPE model file.

The default publishes approximately one annotated JPEG every two seconds at
720 px maximum width. The agent can be stopped with Ctrl+C. The browser
dashboard uses a short-lived signed URL to display each frame. Old preview
objects are replaced/removed by the agent. The private camera-live-frames
bucket is owner-folder protected by Storage RLS.

## Local RTSP viewer

The optional local Streamlit viewer remains available when
WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP=1. It is intended for a site-local
dashboard process. It is separate from the remote site-agent path.

## Transport and free-tier limits

- This remote path is a low-rate near-live JPEG preview, not continuous
  full-motion video or audio/WebRTC. The dashboard updates every few seconds.
- Every site needs an always-on PC on the camera LAN and a compatible RTSP
  stream. No inbound router port is opened.
- YOLO runs on the site PC. The trained weights file must be present locally;
  it is not included in this repository.
- Supabase free-tier storage, egress and request quotas apply. This is not
  unlimited free video hosting; reduce FPS/resolution or stop agents when
  not needed.
- Camera credentials are entered into the agent's hidden terminal prompt and
  kept in process memory only. They are not persisted in the cloud.
- Multiple camera profiles are supported per account; run one agent process
  per active camera for simultaneous remote previews. CPU, network and quota
  usage increase with each camera.
- No ONVIF auto-discovery, continuous video playback, audio, mobile push
  notifications, remote PTZ controls, unattended agent service installation,
  or hosted media gateway is implemented.
- Real end-to-end acceptance still requires a physical RTSP camera/NVR and
  a remote browser test. CI cannot emulate a user's camera, NAT, router, or ISP.

## Browser Webcam

Browser Webcam remains a separate WebRTC flow and is not removed.
