"""Run a small, read-only inference smoke test on local validation images."""

import argparse
from pathlib import Path
from time import perf_counter


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=root / "models" / "best.pt")
    parser.add_argument("--images", type=Path, default=root / "data/raw/construction-ppe/images/val")
    parser.add_argument("--count", type=int, default=3)
    args = parser.parse_args()
    if not args.model.is_file() or not args.images.is_dir() or args.count < 1:
        parser.error("Provide an existing local model, image directory and positive count.")
    images = sorted(p for p in args.images.iterdir()
                    if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"})[:args.count]
    if not images:
        parser.error("No images found.")
    from ultralytics import YOLO
    model = YOLO(str(args.model))
    for image in images:
        start = perf_counter()
        result = model.predict(str(image), device="cpu", save=False, verbose=False)[0]
        elapsed = perf_counter() - start
        print(f"{image.name}: {len(result.boxes)} detections, {elapsed:.3f}s")
    print("Smoke test only; these counts do not measure detection accuracy.")


if __name__ == "__main__":
    main()
