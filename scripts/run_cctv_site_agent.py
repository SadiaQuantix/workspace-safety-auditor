"""Run a site-side CCTV agent that publishes owner-private near-live JPEG frames.

The agent makes outbound HTTPS calls to Supabase. It opens no inbound port and
never uploads or stores the RTSP URL in the cloud. This is a low-rate live
preview transport, not a continuous audio/video WebRTC stream.
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import av
from supabase import create_client

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
# Bundled resources are read from _MEIPASS; generated evidence must live beside
# the EXE so it survives upgrades and is not written into PyInstaller internals.
APP_ROOT = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else ROOT
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from monitoring.local_rtsp_monitor import LocalRTSPMonitor
from monitoring.live_camera import LivePPEProcessor
from monitoring.rtsp_config import parse_rtsp_source

BUCKET = "camera-live-frames"


class TestPatternMonitor:
    """Synthetic source for validating remote transport without a physical camera."""

    def __init__(self, *, model_path: str, project_root: str, evidence_dir: str,
                 camera_name: str, camera_id: str):
        self.processor = LivePPEProcessor(
            model_path=model_path,
            project_root=project_root,
            evidence_dir=evidence_dir,
            confidence=0.35,
            image_size=512,
            process_every_n_frames=1,
            max_inference_fps=1.0,
            camera_name=camera_name,
            camera_id=camera_id,
        )
        self.frame_number = 0

    def next_frame(self):
        self.frame_number += 1
        frame = np.zeros((480, 854, 3), dtype=np.uint8)
        frame[:] = (34, 48, 66)
        cv2.rectangle(frame, (30, 30), (824, 450), (70, 90, 110), 3)
        cv2.putText(frame, "SYNTHETIC CCTV TEST", (70, 180),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (255, 255, 255), 3, cv2.LINE_AA)
        cv2.putText(frame, "NO PHYSICAL CAMERA CONNECTED", (70, 235),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, f"Frame {self.frame_number}", (70, 300),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (210, 230, 245), 2, cv2.LINE_AA)
        annotated = self.processor.recv(av.VideoFrame.from_ndarray(frame, format="bgr24"))
        return (
            annotated.to_ndarray(format="bgr24"),
            self.processor.drain_events(),
            {"connected": True, "error": ""},
            self.processor.snapshot(),
        )

    def close(self):
        return None


def setting(name: str) -> str:
    """Read public Supabase project config without bundling account secrets."""
    value = os.getenv(name)
    if value:
        return value

    # In a PyInstaller build, ROOT points inside _internal. Customer config
    # belongs beside the executable, not inside the immutable application bundle.
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / ".streamlit" / "secrets.toml")
    candidates.extend([
        Path.cwd() / ".streamlit" / "secrets.toml",
        ROOT / ".streamlit" / "secrets.toml",
    ])

    seen = set()
    for secrets in candidates:
        try:
            resolved = secrets.resolve()
            if resolved in seen or not resolved.is_file():
                continue
            seen.add(resolved)
            import tomllib
            with resolved.open("rb") as handle:
                value = tomllib.load(handle).get(name)
            if value:
                return str(value)
        except (OSError, ValueError, TypeError):
            continue
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Workspace Safety Auditor site-side CCTV agent")
    parser.add_argument("--camera-id", required=True, help="Camera profile UUID from Live Monitoring")
    parser.add_argument("--fps", type=float, default=0.5, help="Remote preview publish rate (0.2–1 FPS)")
    parser.add_argument("--width", type=int, default=720, help="Maximum published frame width")
    parser.add_argument("--test-pattern", action="store_true", help="Use a synthetic test image instead of an RTSP camera")
    args = parser.parse_args()

    if not 0.2 <= args.fps <= 1.0:
        parser.error("--fps must be between 0.2 and 1.0")
    if not 320 <= args.width <= 1920:
        parser.error("--width must be between 320 and 1920")

    url = setting("SUPABASE_URL")
    key = setting("SUPABASE_ANON_KEY") or setting("SUPABASE_KEY")
    if not url or not key or key.startswith("sb_secret_"):
        print("Configure SUPABASE_URL and the publishable SUPABASE_ANON_KEY in .streamlit/secrets.toml.")
        return 2

    email = input("Supabase account email: ").strip()
    password = getpass.getpass("Supabase account password: ")
    client = create_client(url, key)
    try:
        client.auth.sign_in_with_password({"email": email, "password": password})
        user = client.auth.get_user().user
        if not user:
            raise RuntimeError("Supabase login did not return a user.")
    except Exception as exc:
        print(f"Sign-in failed: {type(exc).__name__}: {str(exc)[:240]}")
        return 2

    owner_id = str(user.id)
    profile = (
        client.table("camera_devices").select(
            "id,name,protocol,endpoint_host,enabled"
        ).eq("id", args.camera_id).eq("owner_id", owner_id).single().execute().data
    )
    if not profile or not profile.get("enabled"):
        print("Camera profile not found, disabled, or not owned by this account.")
        return 2

    stream_url = ""
    if not args.test_pattern:
        stream_url = getpass.getpass("RTSP/RTSPS URL (hidden; never uploaded): ").strip()
        try:
            parsed = parse_rtsp_source(stream_url)
            expected_host = str(profile.get("endpoint_host") or "").strip().strip("[]").casefold()
            if expected_host and parsed.host.strip("[]").casefold() != expected_host:
                raise ValueError("RTSP host does not match the saved camera profile.")
            if parsed.scheme != profile["protocol"]:
                raise ValueError("RTSP protocol does not match the saved camera profile.")
        except Exception as exc:
            print(f"Invalid stream URL: {str(exc)[:180]}")
            return 2
    else:
        print("TEST MODE: synthetic frames only; no physical camera will be accessed.")

    model_path = ROOT / "outputs" / "runs" / "ppe_yolo11n_full" / "weights" / "best.pt"
    if not model_path.is_file():
        model_path = ROOT / "models" / "best.pt"
    if not model_path.is_file():
        print("PPE model not found. Restore the project model file before starting the agent.")
        return 2

    evidence_dir = APP_ROOT / "outputs" / "violations" / "remote_agent_evidence" / str(profile["id"])
    monitor = None
    object_path = None
    published = 0
    last_publish = 0.0
    print(f"Starting private site agent for {profile['name']}. Press Ctrl+C to stop.")
    print("Outbound HTTPS only; no router port forwarding is required.")
    try:
        if args.test_pattern:
            monitor = TestPatternMonitor(
                model_path=str(model_path),
                project_root=str(APP_ROOT),
                evidence_dir=str(evidence_dir),
                camera_name=profile["name"] + " (TEST)",
                camera_id=str(profile["id"]),
            )
        else:
            monitor = LocalRTSPMonitor(
                stream_url,
                model_path=str(model_path),
                project_root=str(APP_ROOT),
                evidence_dir=str(evidence_dir),
                camera_name=profile["name"],
                camera_id=str(profile["id"]),
            )
        while True:
            frame, events, source_status, detector_status = monitor.next_frame()
            now = time.monotonic()
            if frame is not None and now - last_publish >= 1.0 / args.fps:
                height, width = frame.shape[:2]
                if width > args.width:
                    new_height = max(1, int(height * args.width / width))
                    frame = cv2.resize(frame, (args.width, new_height), interpolation=cv2.INTER_AREA)
                ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                if ok:
                    previous_path = object_path
                    object_path = f"{owner_id}/{profile['id']}/live/{int(time.time() * 1000)}.jpg"
                    client.storage.from_(BUCKET).upload(
                        object_path,
                        encoded.tobytes(),
                        {"content-type": "image/jpeg"},
                    )
                    published += 1
                    last_publish = now

                    client.table("camera_live_status").upsert({
                        "camera_id": str(profile["id"]),
                        "owner_id": owner_id,
                        "object_path": object_path,
                        "status": "online",
                        "active_violations": detector_status.get("active", []),
                        "frames_published": published,
                        "last_seen_at": datetime.now(timezone.utc).isoformat(),
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }, on_conflict="camera_id").execute()
                    if previous_path:
                        try:
                            client.storage.from_(BUCKET).remove([previous_path])
                        except Exception:
                            pass

            if frame is None and source_status.get("error"):
                print(f"Camera reconnecting; state={source_status.get('error')}")
                time.sleep(0.2)
            for event, evidence_file in events:
                event_id = str(event.get("event_id") or "")
                if not event_id:
                    continue
                evidence_path = f"{owner_id}/events/{event_id}/{Path(evidence_file).name}"
                try:
                    client.storage.from_("safety-evidence").upload(
                        evidence_path,
                        Path(evidence_file).read_bytes(),
                        {"content-type": "image/jpeg", "upsert": "true"},
                    )
                    record = {
                        "event_id": event_id,
                        "processed_at": event.get("processed_at"),
                        "source_image": event.get("source_image"),
                        "violation_type": event.get("violation_type"),
                        "confidence": event.get("confidence"),
                        "evidence_path": evidence_path,
                        "status": "UNVERIFIED",
                        "source_type": "live_camera",
                        "owner_id": owner_id,
                    }
                    client.table("violation_events").upsert(
                        record, on_conflict="event_id", ignore_duplicates=True
                    ).execute()
                    violation = str(event.get("violation_type") or "PPE violation")
                    severity = "HIGH" if violation == "no_helmet" else "MEDIUM"
                    client.table("safety_alerts").upsert({
                        "event_id": event_id,
                        "severity": severity,
                        "title": f"PPE observation: {violation.replace('_', ' ')}",
                        "message": f"Potential {violation.replace('_', ' ')} detected by {profile['name']}. Human review required.",
                        "status": "ACTIVE",
                        "owner_id": owner_id,
                    }, on_conflict="event_id", ignore_duplicates=True).execute()
                    print(f"Uploaded private PPE evidence: {event_id}")
                except Exception as exc:
                    print(f"Could not sync PPE event {event_id}: {type(exc).__name__}")
            time.sleep(0.02)
    except KeyboardInterrupt:
        print("\nStopping CCTV agent...")
    except Exception as exc:
        print(f"Agent stopped after {type(exc).__name__}: {str(exc)[:180]}")
        return 1
    finally:
        if monitor is not None:
            monitor.close()
        try:
            client.table("camera_live_status").update({
                "status": "offline",
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }).eq("camera_id", str(profile["id"])).eq("owner_id", owner_id).execute()
        except Exception:
            pass
        try:
            client.auth.sign_out()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
