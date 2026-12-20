
from pathlib import Path
from ultralytics import YOLO

MODEL_PATH = Path(
    "outputs/runs/ppe_yolo11n_full/weights/best.pt"
)

IMAGE_DIR = Path(
    "data/raw/construction-ppe/images/val"
)

OUTPUT_DIR = Path("outputs/predictions")

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

images = sorted(
    p for p in IMAGE_DIR.iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
)

if not images:
    raise FileNotFoundError("No validation images found.")

image_path = images[0]

print("Loading trained safety model...")
model = YOLO(str(MODEL_PATH))

print(f"Testing image: {image_path.name}")

results = model.predict(
    source=str(image_path),
    conf=0.25,
    imgsz=416,
    device="cpu",
    save=True,
    project=str(OUTPUT_DIR.resolve()),
    name="validation_test",
    exist_ok=True
)

print("\nPREDICTION RESULTS")

for result in results:
    if result.boxes is None or len(result.boxes) == 0:
        print("No objects detected.")
        continue

    for box in result.boxes:
        class_id = int(box.cls[0])
        confidence = float(box.conf[0])

        class_name = model.names[class_id]

        print(
            f"{class_name}: {confidence:.2%}"
        )

print("\nPrediction completed!")
print(f"Results saved in: {OUTPUT_DIR.resolve()}")
