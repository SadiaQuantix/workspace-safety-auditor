
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("data/raw/construction-ppe")
OUTPUT = Path("outputs/dataset_preview.jpg")

CLASS_NAMES = [
    "helmet", "gloves", "vest", "boots", "goggles",
    "Person", "no_helmet", "no_goggle", "no_gloves",
    "no_boots", "forklift", "no_vest"
]

image_dir = ROOT / "images" / "train"
label_dir = ROOT / "labels" / "train"

images = sorted(
    p for p in image_dir.iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png", ".bmp"]
)

if not images:
    raise FileNotFoundError("No training images found.")

image_path = images[0]
label_path = label_dir / f"{image_path.stem}.txt"

image = Image.open(image_path).convert("RGB")
draw = ImageDraw.Draw(image)

width, height = image.size

if label_path.exists():
    for line in label_path.read_text().splitlines():
        if not line.strip():
            continue

        class_id, x, y, w, h = map(float, line.split())

        x1 = (x - w / 2) * width
        y1 = (y - h / 2) * height
        x2 = (x + w / 2) * width
        y2 = (y + h / 2) * height

        name = CLASS_NAMES[int(class_id)]

        draw.rectangle(
            [x1, y1, x2, y2],
            outline="red",
            width=3
        )

        draw.text(
            (x1, max(0, y1 - 15)),
            name,
            fill="yellow"
        )

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
image.save(OUTPUT)

print("Preview created successfully!")
print(f"Image: {OUTPUT}")
print(f"Original image: {image_path.name}")
print(f"Image dimensions: {width} x {height}")
