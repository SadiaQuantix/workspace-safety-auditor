from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from typing import Any

COLUMNS = ["employee_id", "full_name", "department", "active", "created_at", "updated_at"]
_EMPLOYEE_ID = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
_WRITE_LOCK = RLock()


def list_workers(path: str | Path) -> list[dict[str, Any]]:
    """Read the local worker registry. Missing files are treated as an empty registry."""
    registry_path = Path(path)
    if not registry_path.is_file():
        return []
    with registry_path.open("r", newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    workers = []
    for row in rows:
        if not row:
            continue
        workers.append({
            "employee_id": str(row.get("employee_id") or "").strip().upper(),
            "full_name": str(row.get("full_name") or "").strip(),
            "department": str(row.get("department") or "").strip(),
            "active": str(row.get("active") or "true").strip().lower() in {"true", "1", "yes"},
            "created_at": str(row.get("created_at") or ""),
            "updated_at": str(row.get("updated_at") or ""),
        })
    return sorted(workers, key=lambda item: item["employee_id"])


def _write_workers(path: str | Path, workers: list[dict[str, Any]]) -> None:
    registry_path = Path(path)
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with NamedTemporaryFile(mode="w", newline="", encoding="utf-8-sig",
                                dir=registry_path.parent, delete=False) as handle:
            temp_path = Path(handle.name)
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(workers)
        temp_path.replace(registry_path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def save_worker(
    path: str | Path,
    employee_id: str,
    full_name: str,
    department: str = "",
) -> None:
    """Create or update a worker by employee ID; never deletes existing workers."""
    worker_id = str(employee_id).strip().upper()
    name = str(full_name).strip()
    dept = str(department).strip()
    if not _EMPLOYEE_ID.fullmatch(worker_id):
        raise ValueError("Employee ID must be 2-32 characters: letters, numbers, _ or -.")
    if not name:
        raise ValueError("Full name is required.")
    with _WRITE_LOCK:
        workers = list_workers(path)
        now = datetime.now(timezone.utc).isoformat()
        existing = next((w for w in workers if w["employee_id"] == worker_id), None)
        if existing:
            existing.update(full_name=name, department=dept, updated_at=now)
        else:
            workers.append({
                "employee_id": worker_id,
                "full_name": name,
                "department": dept,
                "active": True,
                "created_at": now,
                "updated_at": now,
            })
        _write_workers(path, workers)


def set_worker_active(path: str | Path, employee_id: str, active: bool) -> None:
    """Activate/deactivate a worker without deleting their registry history."""
    worker_id = str(employee_id).strip().upper()
    with _WRITE_LOCK:
        workers = list_workers(path)
        worker = next((w for w in workers if w["employee_id"] == worker_id), None)
        if worker is None:
            raise KeyError(f"Worker not found: {worker_id}")
        worker["active"] = bool(active)
        worker["updated_at"] = datetime.now(timezone.utc).isoformat()
        _write_workers(path, workers)
