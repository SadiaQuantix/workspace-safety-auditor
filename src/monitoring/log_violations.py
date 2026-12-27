
from pathlib import Path
from datetime import datetime
import shutil
import pandas as pd

PROJECT_ROOT = Path.cwd()

RESULTS_FILE = (
    PROJECT_ROOT
    / "outputs/batch_evaluation/detection_results.csv"
)

ANNOTATED_DIR = (
    PROJECT_ROOT
    / "outputs/batch_evaluation/annotated"
)

VIOLATIONS_DIR = (
    PROJECT_ROOT
    / "outputs/violations"
)

EVIDENCE_DIR = VIOLATIONS_DIR / "evidence"
EVENTS_FILE = VIOLATIONS_DIR / "violation_events.csv"

CONFIDENCE_THRESHOLD = 0.50

VIOLATION_CLASSES = {
    "no_helmet",
    "no_goggle",
    "no_gloves",
    "no_boots",
    "no_vest"
}


def main():
    if not RESULTS_FILE.exists():
        raise FileNotFoundError(
            f"Detection results not found: {RESULTS_FILE}"
        )

    if not ANNOTATED_DIR.exists():
        raise FileNotFoundError(
            f"Annotated images not found: {ANNOTATED_DIR}"
        )

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(RESULTS_FILE)

    violations = df[
        (df["class_name"].isin(VIOLATION_CLASSES))
        & (df["confidence"] >= CONFIDENCE_THRESHOLD)
    ].copy()

    events = []

    print("Processing safety violation detections...")

    for index, row in enumerate(
        violations.itertuples(index=False), start=1
    ):
        source_image = row.image

        annotated_image = ANNOTATED_DIR / source_image

        if not annotated_image.exists():
            print(f"Evidence missing: {source_image}")
            continue

        timestamp = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        evidence_name = (
            f"event_{index:04d}_{source_image}"
        )

        evidence_path = EVIDENCE_DIR / evidence_name

        shutil.copy2(annotated_image, evidence_path)

        events.append({
            "event_id": f"EVT-{index:04d}",
            "processed_at": timestamp,
            "source_image": source_image,
            "violation_type": row.class_name,
            "confidence": round(float(row.confidence), 4),
            "evidence_path": str(evidence_path),
            "status": "UNVERIFIED"
        })

    columns = [
        "event_id",
        "processed_at",
        "source_image",
        "violation_type",
        "confidence",
        "evidence_path",
        "status"
    ]

    events_df = pd.DataFrame(events, columns=columns)

    events_df.to_csv(EVENTS_FILE, index=False)

    print("\n========== VIOLATION REPORT ==========")
    print(f"Total predictions: {len(df)}")
    print(f"Potential violations: {len(events_df)}")
    print(f"Evidence images saved: {len(events_df)}")

    if not events_df.empty:
        print("\nViolation counts:")
        print(events_df["violation_type"].value_counts())

    print(f"\nEvent report: {EVENTS_FILE}")
    print(f"Evidence folder: {EVIDENCE_DIR}")

    print(
        "\nNote: These are model-generated alerts. "
        "Human verification is required."
    )


if __name__ == "__main__":
    main()
