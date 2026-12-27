"""Evaluate candidates on validation images not used to select thresholds."""

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from detection.quality_metrics import evaluate_thresholds
from evaluate_ppe_quality import read_labels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selection-report", required=True, type=Path)
    parser.add_argument("--images", type=Path, default=ROOT / "data/raw/construction-ppe/images/val")
    parser.add_argument("--labels", type=Path, default=ROOT / "data/raw/construction-ppe/labels/val")
    parser.add_argument("--dataset-yaml", type=Path, default=ROOT / "data/processed/dataset.yaml")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    selection = json.loads(args.selection_report.read_text(encoding="utf-8"))
    model_path = Path(selection["model"])
    if not model_path.is_file() or not args.images.is_dir() or not args.labels.is_dir():
        parser.error("The local model, images and labels must exist.")
    images = sorted(p for p in args.images.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"})
    paired = [p for p in images if (args.labels / (p.stem + ".txt")).is_file()]
    random.Random(selection["seed"]).shuffle(paired)
    used = selection["images_evaluated"]
    holdout = paired[used:]
    if not holdout:
        parser.error("No unused validation images remain.")
    import yaml
    from ultralytics import YOLO
    raw_names = yaml.safe_load(args.dataset_yaml.read_text(encoding="utf-8"))["names"]
    names = dict(enumerate(raw_names)) if isinstance(raw_names, list) else {int(k): str(v) for k, v in raw_names.items()}
    model = YOLO(str(model_path))
    samples = []
    for image in holdout:
        truth = read_labels(args.labels / (image.stem + ".txt"), names)
        result = model.predict(str(image), conf=0.1, imgsz=640, device="cpu", save=False, verbose=False)[0]
        predictions = [(str(model.names[int(b.cls[0].item())]), float(b.conf[0].item()),
                        tuple(float(v) for v in b.xyxyn[0].tolist())) for b in result.boxes]
        samples.append((truth, predictions))
    candidates = selection["candidate_thresholds"]
    thresholds = sorted({0.5, *(float(v) for v in candidates.values())})
    scores = evaluate_thresholds(samples, thresholds)
    comparison = {}
    for label, threshold in candidates.items():
        comparison[label] = {"threshold": threshold, "baseline": scores["0.5"].get(label),
                             "candidate": scores[str(float(threshold))].get(label)}
    report = {"images_evaluated": len(samples), "selection_images": used, "seed": selection["seed"],
              "comparison": comparison,
              "note": "Held out from threshold selection only. Same validation dataset, not independent site footage."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    print(f"Evaluated {len(samples)} unused validation images. Report: {args.output}")


if __name__ == "__main__":
    main()
