
from pathlib import Path
import argparse
import csv
import uuid
import sys
import cv2
from ultralytics import YOLO

if __package__ and __package__.startswith("src."):
    from ..monitoring.person_tracking import PersonTracker
    from ..monitoring.tracking_overlay import TRACK_COLUMNS, draw_tracks, person_boxes, track_rows
else:
    if not __package__:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from monitoring.person_tracking import PersonTracker
    from monitoring.tracking_overlay import TRACK_COLUMNS, draw_tracks, person_boxes, track_rows


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "models" / "best.pt"
if not MODEL_PATH.exists():
    MODEL_PATH = PROJECT_ROOT / "outputs" / "runs" / "ppe_yolo11n_full" / "weights" / "best.pt"
OUTPUT_DIR = PROJECT_ROOT / "outputs" / "video_analysis"

VIOLATION_CLASSES = {
    "no_helmet",
    "no_goggle",
    "no_gloves",
    "no_boots",
    "no_vest",
}

CONFIDENCE_THRESHOLD = 0.50


def process_video(video_path: str):
    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Trained model not found: {MODEL_PATH}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_video = OUTPUT_DIR / f"{video_path.stem}_annotated.mp4"
    output_csv = OUTPUT_DIR / f"{video_path.stem}_violations.csv"
    tracks_csv = OUTPUT_DIR / f"{video_path.stem}_tracks_{uuid.uuid4().hex[:8]}.csv"
    tracker = PersonTracker()

    print("Loading trained YOLO model...")
    model = YOLO(str(MODEL_PATH))

    capture = cv2.VideoCapture(str(video_path))

    if not capture.isOpened():
        raise RuntimeError("Could not open the input video.")

    fps = capture.get(cv2.CAP_PROP_FPS)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))

    if fps <= 0 or width <= 0 or height <= 0:
        capture.release()
        raise ValueError("Invalid video properties.")

    writer = cv2.VideoWriter(
        str(output_video),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height),
    )

    if not writer.isOpened():
        capture.release()
        raise RuntimeError("Could not create output video.")

    frame_number = 0
    violation_count = 0
    detection_count = 0

    with output_csv.open("w", newline="", encoding="utf-8") as file, tracks_csv.open(
        "x", newline="", encoding="utf-8"
    ) as track_file:
        csv_writer = csv.writer(file)
        track_writer = csv.writer(track_file)
        track_writer.writerow(TRACK_COLUMNS)

        csv_writer.writerow([
            "frame",
            "timestamp_seconds",
            "class",
            "confidence",
            "x1",
            "y1",
            "x2",
            "y2",
            "review_status",
        ])

        print(f"\nProcessing video: {video_path.name}")
        print(f"Resolution: {width}x{height}")
        print(f"FPS: {fps:.2f}")
        print(f"Total frames: {total_frames}\n")

        try:
            while True:
                success, frame = capture.read()

                if not success:
                    break

                frame_number += 1

                results = model.predict(
                    source=frame,
                    imgsz=416,
                    conf=CONFIDENCE_THRESHOLD,
                    device="cpu",
                    verbose=False,
                )

                annotated_frame = results[0].plot()
                tracks = tracker.update(person_boxes(results[0], model.names), [])
                draw_tracks(annotated_frame, tracks)
                track_writer.writerows(track_rows(tracks, frame_number, (frame_number - 1) / fps))

                for box in results[0].boxes:
                    class_id = int(box.cls[0].item())
                    confidence = float(box.conf[0].item())
                    class_name = model.names[class_id]

                    detection_count += 1

                    if class_name in VIOLATION_CLASSES:
                        violation_count += 1

                        x1, y1, x2, y2 = map(
                            int, box.xyxy[0].tolist()
                        )

                        timestamp = (frame_number - 1) / fps

                        csv_writer.writerow([
                            frame_number,
                            round(timestamp, 2),
                            class_name,
                            round(confidence, 4),
                            x1,
                            y1,
                            x2,
                            y2,
                            "UNVERIFIED",
                        ])

                writer.write(annotated_frame)

                if frame_number % 30 == 0:
                    print(
                        f"Processed {frame_number}/{total_frames} frames"
                    )

        finally:
            capture.release()
            writer.release()

    print("\nVIDEO PROCESSING COMPLETE")
    print(f"Frames processed: {frame_number}")
    print(f"Total detections: {detection_count}")
    print(f"Potential violation detections: {violation_count}")
    print(f"Annotated video: {output_video}")
    print(f"Violation CSV: {output_csv}")
    print(f"Person tracks CSV: {tracks_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Analyze a video for missing PPE using YOLO."
    )

    parser.add_argument(
        "--source",
        required=True,
        help="Path to input video file.",
    )

    args = parser.parse_args()
    process_video(args.source)
