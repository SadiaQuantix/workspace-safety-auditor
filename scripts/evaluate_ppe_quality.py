"""Measure per-class validation precision/recall at several confidence thresholds."""

import argparse
import json
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from detection.quality_metrics import evaluate_thresholds, yolo_box


def read_labels(path, names):
    truth = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        fields = line.split()
        if len(fields) != 5:
            raise ValueError(f"Invalid label in {path.name}")
        index = int(fields[0])
        coords = list(map(float, fields[1:]))
        if index not in names or not all(0 <= value <= 1 for value in coords) or min(coords[2:]) <= 0:
            raise ValueError(f"Invalid label in {path.name}")
        truth.append((names[index], yolo_box(*coords)))
    return truth


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "data/raw/construction-ppe/images/val")
    parser.add_argument("--labels", type=Path, default=ROOT / "data/raw/construction-ppe/labels/val")
    parser.add_argument("--dataset-yaml", type=Path, default=ROOT / "data/processed/dataset.yaml")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    model_path = args.model or ROOT / "outputs/runs/ppe_yolo11n_full/weights/best.pt"
    if args.model is None and not model_path.is_file():
        model_path = ROOT / "models/best.pt"
    if not model_path.is_file() or not args.images.is_dir() or not args.labels.is_dir() or args.limit < 1:
        parser.error("An existing local model, image and label directories, and positive limit are required.")
    import yaml
    from ultralytics import YOLO
    raw_names = yaml.safe_load(args.dataset_yaml.read_text(encoding="utf-8"))["names"]
    names = dict(enumerate(raw_names)) if isinstance(raw_names, list) else {int(k): str(v) for k, v in raw_names.items()}
    images = sorted(p for p in args.images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"})
    paired = [p for p in images if (args.labels / (p.stem + ".txt")).is_file()]
    random.Random(args.seed).shuffle(paired)
    if not paired:
        parser.error("No images with matching labels found.")
    model = YOLO(str(model_path))
    samples = []
    for image in paired[:args.limit]:
        truth = read_labels(args.labels / (image.stem + ".txt"), names)
        result = model.predict(str(image), conf=0.1, imgsz=640, device="cpu", save=False, verbose=False)[0]
        predictions = [(str(model.names[int(box.cls[0].item())]), float(box.conf[0].item()),
                        tuple(float(x) for x in box.xyxyn[0].tolist())) for box in result.boxes]
        samples.append((truth, predictions))
    scores = evaluate_thresholds(samples)
    recommendations = {}
    labels = {label for values in scores.values() for label in values}
    for label in sorted(labels):
        options = [(float(t), values[label]) for t, values in scores.items() if label in values]
        if options and options[0][1]["tp"] + options[0][1]["fn"] >= 10:
            threshold, _ = max(options, key=lambda pair: (pair[1]["f1"], pair[0]))
            recommendations[label] = threshold
    report = {"model": str(model_path), "images_evaluated": len(samples), "seed": args.seed,
              "images_without_labels": len(images) - len(paired), "iou": 0.5,
              "scores": scores, "candidate_thresholds": recommendations,
              "note": "Validation-only candidates. Confirm on a separate test set before deployment."}
    print(json.dumps(report, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)


if __name__ == "__main__":
    main()
