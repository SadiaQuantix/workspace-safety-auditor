"""Measure local CPU image decoding and YOLO inference latency."""

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "data/raw/construction-ppe/images/val")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    model_path = args.model or ROOT / "outputs/runs/ppe_yolo11n_full/weights/best.pt"
    if args.model is None and not model_path.is_file():
        model_path = ROOT / "models/best.pt"
    if not model_path.is_file() or not args.images.is_dir() or args.limit < 1 or args.warmup < 0:
        parser.error("Provide a local model, image directory and valid counts.")
    images = sorted(p for p in args.images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"})
    if not images:
        parser.error("No images found.")
    import cv2
    from ultralytics import YOLO
    model = YOLO(str(model_path))
    for index in range(args.warmup):
        model.predict(str(images[index % len(images)]), imgsz=640, device="cpu", save=False, verbose=False)
    times = []
    for path in images[:args.limit]:
        start = perf_counter()
        image = cv2.imread(str(path))
        if image is None:
            raise ValueError(f"Could not decode {path.name}")
        model.predict(image, imgsz=640, device="cpu", save=False, verbose=False)
        times.append((perf_counter() - start) * 1000)
    ordered = sorted(times)
    report = {"images": len(times), "device": "cpu", "image_size": 640,
              "median_ms": median(times), "p95_ms": ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))],
              "note": "Includes image decoding and inference, excludes camera capture and dashboard rendering."}
    print(json.dumps(report, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)


if __name__ == "__main__":
    main()
