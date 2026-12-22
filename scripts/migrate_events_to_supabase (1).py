from __future__ import annotations

import csv
import os
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "outputs" / "violations" / "violation_events.csv"
EVIDENCE_DIR = ROOT / "outputs" / "violations" / "evidence"
BUCKET = "safety-evidence"
BATCH_SIZE = 50


def load_config() -> tuple[str, str, str]:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    bucket = os.getenv("SUPABASE_BUCKET", BUCKET)

    secrets_path = ROOT / ".streamlit" / "secrets.toml"
    if (not url or not key) and secrets_path.exists():
        with secrets_path.open("rb") as f:
            secrets = tomllib.load(f)
        url = url or secrets.get("SUPABASE_URL")
        key = key or secrets.get("SUPABASE_KEY")
        bucket = secrets.get("SUPABASE_BUCKET", bucket)

    if not url or not key or "PASTE_YOUR_SECRET_KEY_HERE" in str(key):
        raise RuntimeError(
            "Supabase credentials missing. Check .streamlit/secrets.toml "
            "or set SUPABASE_URL and SUPABASE_KEY environment variables."
        )
    return str(url), str(key), str(bucket)


def clean_number(value: Any):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def find_evidence(raw_path: str | None) -> Path | None:
    if not raw_path:
        return None
    candidate = Path(raw_path.strip().strip('"'))
    if candidate.is_file():
        return candidate
    fallback = EVIDENCE_DIR / candidate.name
    if fallback.is_file():
        return fallback
    # Also tolerate a CSV path stored with Windows separators on another OS.
    fallback = EVIDENCE_DIR / raw_path.replace("\\", "/").split("/")[-1]
    return fallback if fallback.is_file() else None


def main() -> int:
    if not CSV_PATH.is_file():
        print(f"ERROR: CSV not found: {CSV_PATH}")
        return 1
    if not EVIDENCE_DIR.is_dir():
        print(f"ERROR: Evidence folder not found: {EVIDENCE_DIR}")
        print("Extract your evidence ZIP into outputs\\violations\\evidence first.")
        return 1

    url, key, bucket = load_config()
    supabase = create_client(url, key)

    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("ERROR: CSV has no event rows.")
        return 1

    required = {"event_id", "violation_type", "status"}
    missing = required - set(rows[0].keys())
    if missing:
        print(f"ERROR: CSV is missing required columns: {sorted(missing)}")
        print(f"Found columns: {list(rows[0].keys())}")
        return 1

    print(f"CSV events found: {len(rows)}")
    print(f"Evidence directory: {EVIDENCE_DIR}")
    print(f"Supabase bucket: {bucket}")
    print("Starting migration. Existing event IDs will be upserted safely.\n")

    uploaded = 0
    missing_images = 0
    db_rows: list[dict[str, Any]] = []
    failed: list[str] = []

    for index, row in enumerate(rows, start=1):
        event_id = str(row.get("event_id", "")).strip()
        if not event_id:
            failed.append(f"CSV row {index}: empty event_id")
            continue

        evidence = find_evidence(row.get("evidence_path"))
        storage_path = None

        if evidence:
            storage_path = f"legacy/{event_id}/{evidence.name}"
            try:
                content_type = "image/png" if evidence.suffix.lower() == ".png" else "image/jpeg"
                with evidence.open("rb") as image_file:
                    supabase.storage.from_(bucket).upload(
                        path=storage_path,
                        file=image_file.read(),
                        file_options={
                            "content-type": content_type,
                            "upsert": "true",
                        },
                    )
                uploaded += 1
            except Exception as exc:
                # If the object already exists, retry with explicit update.
                try:
                    content_type = "image/png" if evidence.suffix.lower() == ".png" else "image/jpeg"
                    with evidence.open("rb") as image_file:
                        supabase.storage.from_(bucket).update(
                            path=storage_path,
                            file=image_file.read(),
                            file_options={"content-type": content_type},
                        )
                    uploaded += 1
                except Exception as retry_exc:
                    failed.append(f"{event_id}: storage upload failed: {retry_exc}")
                    storage_path = None
        else:
            missing_images += 1

        db_rows.append({
            "event_id": event_id,
            "processed_at": row.get("processed_at") or None,
            "source_image": row.get("source_image") or None,
            "violation_type": str(row.get("violation_type", "")).strip(),
            "confidence": clean_number(row.get("confidence")),
            "evidence_path": storage_path,
            "status": str(row.get("status") or "UNVERIFIED").strip().upper(),
            "source_type": row.get("source_type") or "legacy",
        })

        if len(db_rows) >= BATCH_SIZE:
            try:
                supabase.table("violation_events").upsert(
                    db_rows, on_conflict="event_id"
                ).execute()
                print(f"Database rows saved through event {event_id} ({index}/{len(rows)})")
            except Exception as exc:
                failed.append(f"Database batch ending {event_id}: {exc}")
            db_rows.clear()

        if index % 10 == 0 or index == len(rows):
            print(f"Processed {index}/{len(rows)} events...")

    if db_rows:
        try:
            supabase.table("violation_events").upsert(
                db_rows, on_conflict="event_id"
            ).execute()
        except Exception as exc:
            failed.append(f"Final database batch: {exc}")

    print("\n--- MIGRATION SUMMARY ---")
    print(f"CSV events: {len(rows)}")
    print(f"Evidence images uploaded/updated: {uploaded}")
    print(f"Evidence images missing locally: {missing_images}")
    if failed:
        print(f"Errors: {len(failed)}")
        for item in failed[:20]:
            print(f" - {item}")
        print("Migration needs attention; do not delete the local CSV or evidence folder.")
        return 2

    try:
        result = supabase.table("violation_events").select("event_id", count="exact").execute()
        print(f"Supabase event rows visible: {result.count}")
    except Exception as exc:
        print(f"Could not verify database count: {exc}")
        return 2

    print("Migration finished. Keep the local CSV and evidence folder as backup.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nStopped by user. Safe to rerun; records are upserted by event_id.")
        raise SystemExit(130)
    except Exception as exc:
        print(f"\nFATAL: {exc}")
        raise SystemExit(1)
