
from pathlib import Path
from ultralytics import YOLO

DATASET_CONFIG = Path("data/processed/dataset.yaml")

if not DATASET_CONFIG.exists():
    raise FileNotFoundError(
        f"Dataset configuration not found: {DATASET_CONFIG}"
    )

print("=" * 50)
print("WORKSPACE SAFETY AUDITOR - MODEL TRAINING")
print("=" * 50)

model = YOLO("yolo11n.pt")

results = model.train(
    data=str(DATASET_CONFIG),
    epochs=10,
    imgsz=416,
    batch=4,
    device="cpu",
    workers=0,
    fraction=1.0,
    cache=False,
    amp=False,
    patience=5,
    plots=True,
    project=str(Path("outputs/runs").resolve()),
    name="ppe_yolo11n_full",
    exist_ok=True,
    seed=42,
    verbose=True
)

print("\n" + "=" * 50)
print("FULL TRAINING COMPLETED!")
print("=" * 50)

print(
    "Best model:",
    "outputs/runs/ppe_yolo11n_full/weights/best.pt"
)
