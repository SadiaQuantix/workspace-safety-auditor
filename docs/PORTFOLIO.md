# Portfolio profile and LinkedIn post

## One-line project description

Workspace Safety Auditor is a computer-vision decision-support application that reviews PPE observations from images, recorded video, browser webcams and separately connected IP CCTV/NVR streams.

## Portfolio summary

**Problem:** Safety teams need a consistent way to review visible PPE observations and retain evidence for human follow-up.

**Solution:** A Streamlit dashboard uses an Ultralytics YOLO11n model and OpenCV to analyze image, video and live camera inputs. It organizes potential observations into an evidence-review workflow, supports anonymous person tracking, camera health monitoring, alert lifecycle management, worker registry, and report exports.

**Account and data isolation:** Supabase Auth identifies the signed-in user. Postgres row-level security scopes camera profiles, live status, alerts and events to the owner. Evidence and camera preview objects use private Storage buckets and owner-folder policies.

**CCTV design:** A Windows site connector runs on a PC that can reach the camera/NVR over the local network. It performs inference locally and publishes owner-private, low-rate annotated JPEG previews over outbound HTTPS. The hosted dashboard does not directly access private LAN devices. The transport is a near-live preview, not continuous video/audio streaming.

**Responsible-use boundary:** Predictions are potential observations, not confirmed safety violations. A human reviewer must verify evidence. Model quality depends on camera angle, lighting, distance, occlusion and the PPE class; independent site footage and labels are required for field acceptance.

## LinkedIn post draft

I built **Workspace Safety Auditor**, a computer-vision project focused on PPE observation and workplace safety review.

The application uses an Ultralytics YOLO11n model with OpenCV and Streamlit to analyze images, recorded videos and live camera feeds. It includes anonymous person tracking, evidence review, alert management, worker registry, reporting, and account-private data storage.

I also implemented a separate IP CCTV/NVR workflow: a Windows site connector runs locally on the camera network, performs inference on-site, and sends private annotated preview frames to the signed-in user's dashboard over outbound HTTPS. This avoids exposing RTSP streams or opening inbound router ports.

The project uses Supabase Auth, PostgreSQL row-level security and private Storage policies for account separation.

**Important:** This is a decision-support prototype. Model detections remain unverified until reviewed by a person; real-world accuracy requires independent field evaluation on representative site footage.

Live demo: https://workspace-safety-auditor-k8x3do5vwzckfrphhgcvra.streamlit.app/

Repository: https://github.com/SadiaQuantix/workspace-safety-auditor

#ComputerVision #AI #MachineLearning #YOLO #Python #WorkplaceSafety #OpenSource

## Before publishing

- Replace the demo URL only if the deployment changes.
- Attach genuine screenshots and the reviewed screen-recorded demo.
- Do not publish credentials, private camera URLs, employee identities or private site evidence.
- Clearly label any synthetic CCTV preview as a test pattern.
