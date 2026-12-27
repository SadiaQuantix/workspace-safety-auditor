"""Evaluate a local PPE model at a fixed confidence on a separate dataset."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from detection.field_dataset import IMAGE_SUFFIXES, inspect_field_dataset
from detection.quality_metrics import evaluate_thresholds
from evaluate_ppe_quality import read_labels


def main():
    parser = argparse.ArgumentParser()
    for name in ("model", "images", "labels", "dataset-yaml", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--confidence", type=float, default=0.5)
    args = parser.parse_args()
    if not args.model.is_file() or not 0 < args.confidence <= 1:
        parser.error("Provide an existing local model and confidence in (0, 1].")
    if args.output.exists():
        parser.error("Output already exists. Choose a new report path.")

    import yaml
    raw = yaml.safe_load(args.dataset_yaml.read_text(encoding="utf-8-sig"))["names"]
    names = dict(enumerate(raw)) if isinstance(raw, list) else {int(k): str(v) for k, v in raw.items()}
    inventory = inspect_field_dataset(args.images, args.labels, names)
    if not inventory["ready"]:
        parser.error(f"Dataset is incomplete: {inventory['errors'][:5] or 'no labeled boxes'}")

    from ultralytics import YOLO
    model = YOLO(str(args.model))
    model_names = model.names
    if any(model_names.get(i) != name for i, name in names.items()):
        parser.error("Dataset class IDs and names must match the model.")
    samples = []
    images = sorted(p for p in args.images.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    for image in images:
        truth = read_labels(args.labels / f"{image.stem}.txt", names)
        result = model.predict(str(image), conf=args.confidence, imgsz=640, device="cpu", save=False, verbose=False)[0]
        predictions = [(str(model_names[int(b.cls[0].item())]), float(b.conf[0].item()),
                        tuple(float(v) for v in b.xyxyn[0].tolist())) for b in result.boxes]
        samples.append((truth, predictions))
    scores = evaluate_thresholds(samples, thresholds=(args.confidence,))
    report = {"model": str(args.model), "images_evaluated": len(samples), "confidence": args.confidence,
              "iou": 0.5, "scores": scores[str(args.confidence)],
              "note": "Site independence and label accuracy require external review. No thresholds selected."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(f"Evaluated {len(samples)} images. Report: {args.output}")


if __name__ == "__main__":
    main()
