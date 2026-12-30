"""Run local RTSP CCTV through the existing PPE detector on Windows.

Set WORKSPACE_SAFETY_RTSP_URL in the current terminal before launching. The
camera URL is never accepted as a command-line argument, printed, or uploaded.
This local runner does not create a public listener or remote media gateway.
"""
from __future__ import annotations

import argparse
import csv
import os
import signal
import sys
import time
from pathlib import Path

import av
import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from monitoring.live_camera import LivePPEProcessor
from monitoring.rtsp_relay import RTSPFrameSource


def append_events(path: Path, events: list[dict]) -> None:
    if not events:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "event_id", "processed_at", "source_image", "violation_type",
        "confidence", "evidence_path", "status", "source_type",
    ]
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        for event, _evidence_file in events:
            writer.writerow(event)


def main() -> int:
    parser = argparse.ArgumentParser(description="Local RTSP CCTV + PPE detection")
    parser.add_argument("--name", default="Local IP Camera", help="Safe display name")
    parser.add_argument("--camera-id", default="local-rtsp-camera", help="Stable local camera ID")
    parser.add_argument("--model", default=str(ROOT / "models" / "best.pt"))
    parser.add_argument("--confidence", type=float, default=0.35)
    parser.add_argument("--image-size", type=int, choices=(416, 512, 640), default=512)
    parser.add_argument("--headless", action="store_true", help="Run without a preview window")
    args = parser.parse_args()

    if not 0.10 <= args.confidence <= 0.90:
        parser.error("--confidence must be between 0.10 and 0.90")
    if not Path(args.model).is_file():
        print("Model file not found. Check --model.", file=sys.stderr)
        return 2

    raw_url = os.environ.get("WORKSPACE_SAFETY_RTSP_URL", "").strip()
    if not raw_url:
        print("Set WORKSPACE_SAFETY_RTSP_URL in this terminal; the URL is not accepted as a command-line argument.")
        return 2

    source = RTSPFrameSource(raw_url)
    del raw_url
    output_dir = ROOT / "outputs" / "local_cctv" / args.camera_id
    processor = LivePPEProcessor(
        model_path=args.model,
        project_root=str(ROOT),
        evidence_dir=str(output_dir / "evidence"),
        confidence=args.confidence,
        image_size=args.image_size,
        process_every_n_frames=2,
        max_inference_fps=2.0,
        camera_name=args.name,
        camera_id=args.camera_id,
        worker_id=None,
    )
    events_path = output_dir / "events.csv"
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGINT, stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop)

    print(f"Starting local PPE monitor for {args.name}. Camera URL is hidden.")
    print("Press Q in the preview window or Ctrl+C to stop.")
    try:
        while not stopping:
            frame = source.read()
            if frame is None:
                state = source.snapshot()
                print(f"Camera reconnecting; attempts={state['reconnect_attempts']} status={state['error'] or 'waiting'}")
                time.sleep(0.25)
                continue

            annotated = processor.recv(av.VideoFrame.from_ndarray(frame, format="bgr24"))
            display = annotated.to_ndarray(format="bgr24")
            append_events(events_path, processor.drain_events())
            if not args.headless:
                cv2.imshow("Workspace Safety Auditor - Local CCTV", display)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        source.close()
        if not args.headless:
            cv2.destroyAllWindows()

    append_events(events_path, processor.drain_events())
    print(f"Stopped. Local event log: {events_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
