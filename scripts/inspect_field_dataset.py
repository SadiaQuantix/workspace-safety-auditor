"""Check field dataset structure before running model evaluation."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from detection.field_dataset import inspect_field_dataset


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--labels", required=True, type=Path)
    parser.add_argument("--dataset-yaml", required=True, type=Path)
    args = parser.parse_args()
    import yaml
    raw = yaml.safe_load(args.dataset_yaml.read_text(encoding="utf-8-sig"))["names"]
    names = dict(enumerate(raw)) if isinstance(raw, list) else {int(k): str(v) for k, v in raw.items()}
    report = inspect_field_dataset(args.images, args.labels, names)
    print(json.dumps(report, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
