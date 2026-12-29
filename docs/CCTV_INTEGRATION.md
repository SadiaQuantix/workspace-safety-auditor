# IP CCTV and NVR/DVR integration plan

## Current implementation status (2026-12-29)

- Added `src/monitoring/rtsp_config.py` for RTSP/RTSPS URL validation and credential-redacted display values.
- Added `tests/test_rtsp_config.py` with six focused unit tests.
- This is configuration/security groundwork only. There is not yet a running relay, hosted media gateway, CCTV viewer, or RTSP-to-inference connection. Do not advertise IP CCTV/NVR as available until those phases are implemented and verified.

## Goal

Extend Live Monitoring without removing the existing Browser Webcam workflow. Support:
- Browser Webcam (existing WebRTC flow)
- IP cameras that expose an RTSP stream
- NVR/DVR channels that expose RTSP streams (and optional ONVIF discovery where supported)

This document is an implementation plan, not a claim that CCTV support is already available.

## Why a local relay is required

A Streamlit Cloud app cannot reliably reach cameras on a user's private LAN. RTSP endpoints are commonly private-network addresses and should not be exposed to the public internet. A small site-side relay/agent must connect to the camera locally and publish an authenticated, outbound media connection to the hosted application.

## Proposed architecture

1. **Dashboard control plane:** authenticated user creates a camera record with a display name, site/location, source type and relay pairing state. The dashboard stores metadata only; it must not store plaintext RTSP passwords.
2. **Site relay:** a user runs a lightweight service on a PC, mini-PC or server on the same LAN as the cameras. It pulls RTSP locally and publishes a secure outbound stream through a media gateway (MediaMTX is the initial candidate). No router port-forwarding or public RTSP exposure.
3. **Media transport:** relay converts RTSP to WebRTC for browser playback. The dashboard receives the WebRTC stream and feeds sampled frames into the existing PPE inference/incident pipeline.
4. **Event pipeline:** camera ID, tenant/user ID and site ID accompany every event and evidence object. Existing incident suppression, review states and alerts remain in use.
5. **Tenant isolation:** every camera, relay pairing, event and evidence operation is authorized against the signed-in user's identity. Enforce ownership in database policies and private object storage; never trust a client-supplied owner ID.
6. **Operations:** show relay online/offline, last-seen time, stream health, reconnect status and clear setup diagnostics. Provide explicit start/stop and bounded reconnect behavior.

## Camera onboarding

- **IP Camera:** enter a camera name and RTSP URL locally in the site relay setup. Credentials remain on the site relay; never put them in dashboard query strings, logs, browser storage or analytics.
- **NVR/DVR:** add one channel per camera using the vendor's RTSP channel URL. Support common RTSP-compatible devices first; ONVIF discovery is optional and must run only on the local network.
- **Browser Webcam:** retain the current browser permission and WebRTC flow as a separate source type.

## Security requirements

- Outbound-only relay connectivity; no public RTSP port or router port-forwarding requirement.
- TLS-protected relay control and media signaling, short-lived pairing tokens, token rotation and revocation.
- Store relay secrets in the local OS secret store or a permission-restricted local configuration file; redact credentials from logs and errors.
- Validate camera URL schemes and reject arbitrary non-RTSP protocols in the relay configuration.
- Apply authenticated ownership checks and row-level security to camera metadata, relay registrations, events and evidence.
- Private evidence bucket; tenant-scoped object paths and authorization on every read/write.
- Do not add a Supabase service-role key to the browser app or site relay.

## Delivery phases

1. **Foundation:** define camera/relay data model, threat model, ownership policies and API contract. No user-facing CCTV toggle until these exist.
2. **Local relay prototype:** package a Windows-friendly relay service, configure one RTSP source, publish WebRTC, and expose health/diagnostic status.
3. **Dashboard integration:** add IP Camera/NVR camera records, pairing flow, stream viewer and lifecycle controls while preserving Browser Webcam.
4. **Detection integration:** route relay frames through the existing PPE processor with stable camera identity and incident deduplication.
5. **Multi-tenant verification:** test two independent accounts/sites, credential redaction, RLS, private evidence access, reconnects and camera removal/revocation.
6. **Field validation:** test real camera/NVR models, network conditions, stream stability, CPU usage and end-to-end event/evidence behavior.

## Acceptance criteria

- Existing Browser Webcam still works unchanged.
- An RTSP IP camera and an NVR channel can each be added through the site relay and displayed in Live Monitoring.
- No RTSP password is sent to or stored in the hosted dashboard.
- Relay can be revoked; revoked pairing cannot publish or view streams.
- One tenant cannot list, view, modify or download another tenant's camera data or evidence.
- Stream loss is visible and recovery is bounded; it does not silently create duplicate incidents.
- Automated tests cover URL validation, pairing authorization, ownership checks and relay health state; real hardware testing is reported separately.

## Known limitations and rollout boundary

The current deployed application supports browser webcam streams, not direct IP CCTV/NVR ingestion. This plan requires a new relay service, deployment and security work. Initial release should target one or a small number of RTSP streams per site; broad ONVIF vendor compatibility and large multi-camera fleets require separate capacity and interoperability testing.
