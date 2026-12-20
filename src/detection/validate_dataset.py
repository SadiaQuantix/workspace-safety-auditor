
from pathlib import Path
from collections import Counter
from PIL import Image

ROOT = Path("data/raw/construction-ppe")

CLASS_NAMES = [
    "helmet", "gloves", "vest", "boots", "goggles",
    "Person", "no_helmet", "no_goggle", "no_gloves",
    "no_boots", "forklift", "no_vest"
]

errors = []
class_counts = Counter()

for split in ["train", "val"]:
    image_dir = ROOT / "images" / split
    label_dir = ROOT / "labels" / split

    images = [
        p for p in image_dir.iterdir()
        if p.is_file() and p.suffix.lower()
        in [".jpg", ".jpeg", ".png", ".bmp"]
    ]

    print(f"\nChecking {split}: {len(images)} images")

    for image_path in images:
        label_path = label_dir / f"{image_path.stem}.txt"

        try:
            with Image.open(image_path) as img:
                img.verify()
        except Exception as e:
            errors.append(f"Invalid image: {image_path} ({e})")
            continue

        if not label_path.exists():
            errors.append(f"Missing label: {label_path}")
            continue

        try:
            lines = label_path.read_text(
                encoding="utf-8"
            ).splitlines()

            for line_number, line in enumerate(lines, 1):
                if not line.strip():
                    continue

                values = line.split()

                if len(values) != 5:
                    errors.append(
                        f"Invalid label format: {label_path}, "
                        f"line {line_number}"
                    )
                    continue

                class_id = int(values[0])
                coords = [float(x) for x in values[1:]]

                if not 0 <= class_id < len(CLASS_NAMES):
                    errors.append(
                        f"Invalid class ID: {label_path}, "
                        f"line {line_number}"
                    )
                    continue

                if not all(0 <= x <= 1 for x in coords):
                    errors.append(
                        f"Invalid coordinates: {label_path}, "
                        f"line {line_number}"
                    )
                    continue

                if coords[2] <= 0 or coords[3] <= 0:
                    errors.append(
                        f"Invalid box dimensions: {label_path}, "
                        f"line {line_number}"
                    )
                    continue

                class_counts[class_id] += 1

        except Exception as e:
            errors.append(
                f"Label reading error: {label_path} ({e})"
            )

print("\n========== DATASET VALIDATION ==========")

for class_id, name in enumerate(CLASS_NAMES):
    print(f"{name}: {class_counts[class_id]}")

if errors:
    print(f"\nFAILED: {len(errors)} issues found")
    for error in errors[:20]:
        print(error)
else:
    print("\nSUCCESS: All checked images and labels are valid!")
