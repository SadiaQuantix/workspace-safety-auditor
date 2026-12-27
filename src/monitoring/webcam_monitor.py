
from pathlib import Path
from datetime import datetime
import csv
import time
import argparse

import cv2
from ultralytics import YOLO

if __package__:
    from .camera_recovery import RecoveringCapture
else:
    from camera_recovery import RecoveringCapture


PROJECT_ROOT = Path(__file__).resolve().parents[2]

MODEL_PATH = PROJECT_ROOT / "models" / "best.pt"
if not MODEL_PATH.exists():
    MODEL_PATH = (
        PROJECT_ROOT
        / "outputs"
        / "runs"
        / "ppe_yolo11n_full"
        / "weights"
        / "best.pt"
    )

OUTPUT_DIR = PROJECT_ROOT / "outputs" / "webcam_monitoring"
EVIDENCE_DIR = OUTPUT_DIR / "evidence"
CSV_PATH = OUTPUT_DIR / "webcam_violations.csv"

VIOLATION_CLASSES = {
    "no_helmet",
    "no_goggle",
    "no_gloves",
    "no_boots",
    "no_vest",
}

CONFIDENCE_THRESHOLD = 0.50
CAMERA_INDEX = 0
IMAGE_SIZE = 416

# Minimum time between evidence captures for the same class
COOLDOWN_SECONDS = 10


def initialize_csv():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    if not CSV_PATH.exists():
        with CSV_PATH.open(
            "w", newline="", encoding="utf-8"
        ) as file:
            writer = csv.writer(file)
            writer.writerow([
                "event_id",
                "timestamp",
                "violation_type",
                "confidence",
                "evidence_image",
                "review_status",
            ])


def log_violation(
    writer,
    frame,
    class_name,
    confidence,
    frame_number,
    event_number,
):
    timestamp = datetime.now()
    timestamp_text = timestamp.strftime("%Y-%m-%d %H:%M:%S")

    event_id = f"WEB-{event_number:04d}"

    image_name = (
        f"{event_id}_{class_name}_"
        f"{timestamp.strftime('%Y%m%d_%H%M%S')}.jpg"
    )

    image_path = EVIDENCE_DIR / image_name

    saved = cv2.imwrite(str(image_path), frame)

    if not saved:
        print(f"Could not save evidence: {image_path}")
        return False

    writer.writerow([
        event_id,
        timestamp_text,
        class_name,
        round(confidence, 4),
        str(image_path.relative_to(PROJECT_ROOT)),
        "UNVERIFIED",
    ])

    print(
        f"[EVIDENCE SAVED] {event_id} | "
        f"{class_name} | {confidence:.0%}"
    )

    return True


def main(retry_interval=2.0, max_attempts=5):
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Trained model not found: {MODEL_PATH}"
        )

    initialize_csv()

    print("Loading PPE detection model...")
    model = YOLO(str(MODEL_PATH))

    def open_camera():
        capture = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        return capture

    def report_camera_event(event):
        print(f"[CAMERA {event['transition']}] {event['occurred_at']}"
              + (f" attempt={event['attempt']}" if "attempt" in event else ""))

    camera = RecoveringCapture(
        open_camera, retry_interval=retry_interval, max_attempts=max_attempts,
        on_event=report_camera_event,
    )

    frame_count = 0
    event_count = 0
    violation_frames = 0

    last_saved_time = {
        class_name: 0
        for class_name in VIOLATION_CLASSES
    }

    print("\nWebcam monitoring started.")
    print("Evidence logging enabled.")
    print("Press Q to stop monitoring.\n")

    try:
        with CSV_PATH.open(
            "a", newline="", encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            while True:
                success, frame = camera.read()

                if not success:
                    print("Camera recovery attempts exhausted. Monitoring stopped.")
                    break

                frame_count += 1

                results = model.predict(
                    source=frame,
                    imgsz=IMAGE_SIZE,
                    conf=CONFIDENCE_THRESHOLD,
                    device="cpu",
                    verbose=False,
                )

                annotated_frame = results[0].plot()

                detected_violations = []

                for box in results[0].boxes:
                    class_id = int(box.cls[0].item())
                    confidence = float(box.conf[0].item())
                    class_name = model.names[class_id]

                    if class_name not in VIOLATION_CLASSES:
                        continue

                    detected_violations.append(class_name)

                    current_time = time.time()

                    if (
                        current_time
                        - last_saved_time[class_name]
                        >= COOLDOWN_SECONDS
                    ):
                        next_event = event_count + 1

                        saved = log_violation(
                            writer,
                            annotated_frame,
                            class_name,
                            confidence,
                            frame_count,
                            next_event,
                        )

                        if saved:
                            event_count += 1
                            last_saved_time[class_name] = (
                                current_time
                            )
                            file.flush()

                if detected_violations:
                    violation_frames += 1

                    warning = "POTENTIAL PPE VIOLATION"

                    cv2.putText(
                        annotated_frame,
                        warning,
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.65,
                        (0, 0, 255),
                        2,
                    )
                else:
                    cv2.putText(
                        annotated_frame,
                        "No potential violation detected",
                        (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.55,
                        (0, 255, 0),
                        2,
                    )

                cv2.putText(
                    annotated_frame,
                    f"Frames: {frame_count} | Events: {event_count}",
                    (10, 60),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1,
                )

                cv2.imshow(
                    "Workspace Safety Auditor - Live Monitoring",
                    annotated_frame,
                )

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    finally:
        camera.release()
        cv2.destroyAllWindows()

    print("\nWEBCAM MONITORING STOPPED")
    print(f"Frames processed: {frame_count}")
    print(f"Frames with potential violations: {violation_frames}")
    print(f"Evidence events saved: {event_count}")
    print(f"Evidence folder: {EVIDENCE_DIR}")
    print(f"CSV log: {CSV_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--retry-interval", type=float, default=2.0)
    parser.add_argument("--max-attempts", type=int, default=5)
    args = parser.parse_args()
    main(retry_interval=args.retry_interval, max_attempts=args.max_attempts)
