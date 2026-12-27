"""Inspect paired YOLO images and labels before field evaluation."""

from collections import Counter
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp"}


def inspect_field_dataset(images: Path, labels: Path, names: dict[int, str]) -> dict:
    if not images.is_dir() or not labels.is_dir() or not names:
        raise ValueError("Image and label directories and class names are required.")
    files = sorted(p for p in images.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    errors = []
    counts = Counter()
    seen = set()
    paired = 0
    for image in files:
        if image.stem in seen:
            errors.append(f"Duplicate image stem: {image.stem}")
            continue
        seen.add(image.stem)
        label = labels / f"{image.stem}.txt"
        if not label.is_file():
            errors.append(f"Missing label: {image.name}")
            continue
        paired += 1
        for number, line in enumerate(label.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not line.strip():
                continue
            try:
                fields = line.split()
                if len(fields) != 5:
                    raise ValueError
                cls = int(fields[0])
                x, y, w, h = map(float, fields[1:])
                if cls not in names or not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                    raise ValueError
                counts[names[cls]] += 1
            except ValueError:
                errors.append(f"Invalid label: {label.name}:{number}")
    if not files:
        errors.append("No images found.")
    return {"images": len(files), "paired": paired, "class_boxes": dict(sorted(counts.items())),
            "errors": errors, "ready": not errors and bool(counts)}
