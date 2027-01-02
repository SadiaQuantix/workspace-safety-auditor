# 🦺 Workspace Safety Auditor

**AI-powered PPE observation and workplace safety review dashboard**

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://workspace-safety-auditor-k8x3do5vwzckfrphhgcvra.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![YOLO](https://img.shields.io/badge/Model-Ultralytics%20YOLO11n-111F68)](https://docs.ultralytics.com/)

Workspace Safety Auditor is a computer-vision portfolio project that analyzes construction imagery for visible personal protective equipment (PPE), organizes potential observations into reviewable evidence, and provides dashboards for monitoring and reporting.

> **Important:** This is a prototype decision-support tool, not a certified safety system. Model predictions are potential observations only. A qualified human reviewer must verify incidents before operational decisions are made.

## Live demo

**[Open Workspace Safety Auditor](https://workspace-safety-auditor-k8x3do5vwzckfrphhgcvra.streamlit.app/)**

The hosted dashboard requires an individual account. Use your own authorized account; do not share credentials or upload private employee/site footage to a public demo.

## Main capabilities

- **Image Detection** — analyze an image and inspect annotated PPE detections.
- **Video Analysis** — process recorded video, review annotated output and export anonymous track observations.
- **Laptop Webcam** — browser-based webcam monitoring with camera permissions and WebRTC.
- **IP CCTV / NVR** — separate CCTV tab for account-private camera profiles, ONVIF LAN discovery, RTSP/RTSPS site connector, and owner-private near-live previews. The Windows build script creates a portable ZIP and, when Inno Setup 6 is installed, a guided installer. See the CCTV guide.
- **Evidence Review** — inspect potential incidents and record human review decisions.
- **Worker Registry** — maintain manually verified worker profiles.
- **Alert Center** — filter alerts and track operator actions.
- **Reports** — filter observations and export summaries.
- **Private account workspaces** — isolate user-owned events, alerts and evidence through Supabase Auth, row-level security and private storage.

## Technology

| Layer | Tools |
|---|---|
| Dashboard | Streamlit |
| Computer vision | Ultralytics YOLO11n, OpenCV |
| Data processing | Python, Pandas, NumPy |
| Visualization | Plotly |
| Live camera transport | streamlit-webrtc / WebRTC |
| Authentication and cloud data | Supabase Auth, Postgres, Storage |
| Quality checks | pytest and project validation scripts |

## Architecture at a glance

1. The Streamlit dashboard accepts image, recorded-video and browser-camera inputs.
2. YOLO inference produces bounding boxes, class labels and confidence scores.
3. Anonymous person tracks associate visible PPE observations with detected people where the spatial match is sufficiently clear.
4. Potential incidents are deduplicated during a continuous detection period and stored with evidence references.
5. Reviewers classify observations in Evidence Review; reports summarize observations and review coverage.
6. Optional cloud synchronization stores account-owned records and evidence under authenticated ownership rules.

See [Architecture and behavior](docs/ARCHITECTURE.md) for component details and known constraints. For CCTV network requirements, RTSP compatibility, connection steps, privacy details and current installer limitations, see [IP CCTV / NVR setup](docs/CCTV_INTEGRATION.md).

## Run locally

Requirements: Python 3.11 and a compatible environment.

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
```

Linux/macOS:
```bash
source .venv/bin/activate
```

Install dependencies and start the dashboard:
```bash
python -m pip install -r requirements-dev.txt
streamlit run src/dashboard/app.py
```

The dashboard expects the trained model at `models/best.pt` (or the configured local training-run path). Model weights and datasets are not included in this repository. Follow [Local deployment](docs/DEPLOYMENT.md) for additional setup notes. To connect IP CCTV/NVR, first register a camera profile in the separate CCTV tab. Build the Windows site connector with `powershell -NoProfile -ExecutionPolicy Bypass -File .\\scripts\\build_cctv_connector.ps1` on a Windows PC with the trained model and project dependencies; read [CCTV integration notes](docs/CCTV_INTEGRATION.md) first. The connector must run on a PC that can reach the camera LAN; Streamlit Community Cloud cannot reach a private camera network.

## Configuration

For hosted cloud features, add the following values to Streamlit Secrets. Never commit credentials or secret keys to Git.

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_PUBLISHABLE_OR_LEGACY_ANON_KEY"
SUPABASE_BUCKET = "safety-evidence"
```

Use the publishable/anon key only with correctly configured Supabase row-level security and storage policies. **Never use a service-role key in the client app.**

## Verification

Run the repository checks:
```bash
python scripts/run_checks.py
```

Additional local validation:
```bash
python scripts/smoke_model.py --count 3
python scripts/benchmark_pipeline.py --limit 20
python scripts/smoke_dashboard.py
```

The model smoke test and pipeline benchmark require local validation images and model weights. Dashboard smoke testing does not verify a physical camera or browser WebRTC session.

### Latest local finalization

On 2 January 2027, the complete local finalization script reported **ALL LOCAL FINALIZATION CHECKS PASSED**:

- Python environment and dependency check passed.
- Automated suite: **122 passed, 10 subtests passed**.
- Dashboard smoke test rendered all **9 tabs**.
- Windows CCTV connector package and executable interface validation passed.
- Complete source + model release archive created with **104 files**, including the trained PPE model, tests, CCTV connector, migrations and documentation.
- `src_backup` and `tests_backup` were preserved.

These are local validation results, not a claim of physical CCTV field acceptance. The portable CCTV ZIP and source/model release archive are generated locally under `dist/` and `outputs/releases/`; they are not download links hosted by this repository.

## Portfolio walkthrough

A suggested presentation sequence is documented in [Portfolio demo](docs/DEMO.md). It covers image analysis, recorded-video review, live camera monitoring (when available), reports and limitations.

**Screenshots and demo media:** No verified application screenshots or finished demo video are currently stored in this repository. The demo guide includes a recording sequence and a synthetic CCTV transport demonstration that does not require a physical camera. Only genuine captures from the running application should be published, with personal data and credentials removed.

## Limitations and responsible use

- Predictions may miss PPE or produce false positives; lighting, occlusion, camera angle and distance affect results.
- Human review is required. The system does not independently establish a confirmed safety violation.
- Person tracking is anonymous and can change after occlusion or ambiguous crossings.
- Browser camera availability depends on browser permissions, network conditions and the user's device.
- Simulated tests and dashboard smoke tests do not replace physical camera, site or field acceptance testing.
- Independent, representative site footage and labels are needed to measure real-world performance.

See [Field evaluation](docs/FIELD_EVALUATION.md) for an evaluation procedure. The training dataset is not redistributed here; review the applicable dataset and [Ultralytics licensing terms](https://docs.ultralytics.com/) before reuse.

## Repository documentation

- [Architecture and behavior](docs/ARCHITECTURE.md)
- [Local deployment](docs/DEPLOYMENT.md)
- [Free local Windows RTSP/CCTV relay prototype](docs/LOCAL_RTSP_RELAY.md)
- [IP CCTV and NVR/DVR integration status](docs/CCTV_INTEGRATION.md)
- [Portfolio demo walkthrough](docs/DEMO.md)
- [Field evaluation procedure](docs/FIELD_EVALUATION.md)
- [Portfolio summary and LinkedIn post draft](docs/PORTFOLIO.md)

## Author

**SadiaQuantix** · [GitHub profile](https://github.com/SadiaQuantix)


## CCTV connector packaging

The Windows connector build includes the trained PPE model, local ONVIF WS-Discovery helper (`DiscoverONVIFCameras.exe`), first-run instructions, and a launcher. An Inno Setup 6 installer (`installer/WorkspaceSafetyCCTV.iss`) is compiled when Inno Setup 6 is installed on the Windows build PC. Physical camera hardware is not required for the dashboard or synthetic transport test; real RTSP acceptance requires a compatible camera/NVR and site LAN.
