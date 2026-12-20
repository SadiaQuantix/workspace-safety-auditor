
from pathlib import Path
import pandas as pd
from ultralytics import YOLO

MODEL_PATH = Path(
    "outputs/runs/ppe_yolo11n_full/weights/best.pt"
)

IMAGE_DIR = Path(
    "data/raw/construction-ppe/images/val"
)

OUTPUT_DIR = Path("outputs/batch_evaluation")

if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

if not IMAGE_DIR.exists():
    raise FileNotFoundError(f"Image folder not found: {IMAGE_DIR}")

images = sorted(
    p for p in IMAGE_DIR.iterdir()
    if p.suffix.lower() in [".jpg", ".jpeg", ".png"]
)

if not images:
    raise FileNotFoundError("No validation images found.")

print(f"Loading model: {MODEL_PATH}")
model = YOLO(str(MODEL_PATH))

print(f"Evaluating {len(images)} validation images...")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

records = []

results = model.predict(
    source=str(IMAGE_DIR),
    conf=0.25,
    imgsz=416,
    device="cpu",
    save=True,
    save_conf=True,
    project=str(OUTPUT_DIR.resolve()),
    name="annotated",
    exist_ok=True,
    stream=True,
    verbose=False
)

for result in results:
    image_name = Path(result.path).name

    if result.boxes is None:
        continue

    for box in result.boxes:
        class_id = int(box.cls[0])
        confidence = float(box.conf[0])

        records.append({
            "image": image_name,
            "class_id": class_id,
            "class_name": model.names[class_id],
            "confidence": round(confidence, 4)
        })

df = pd.DataFrame(
    records,
    columns=["image", "class_id", "class_name", "confidence"]
)

csv_path = OUTPUT_DIR / "detection_results.csv"
df.to_csv(csv_path, index=False)

print("\n========== EVALUATION SUMMARY ==========")
print(f"Images processed: {len(images)}")
print(f"Total detections: {len(df)}")

if not df.empty:
    print("\nDetection counts by class:")
    print(df["class_name"].value_counts().to_string())

    print("\nAverage confidence by class:")
    print(
        df.groupby("class_name")["confidence"]
        .mean()
        .round(3)
        .to_string()
    )
else:
    print("No objects detected.")

print(f"\nCSV saved: {csv_path}")
print("Annotated images saved successfully!")
