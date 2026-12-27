"""Bounded local log of application errors, without exception messages."""

import csv
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

_LOCK = Lock()
COLUMNS = ("occurred_at", "component", "error_type")


def recent_errors(path, limit=50):
    if limit < 1:
        return []
    path = Path(path)
    if not path.exists():
        return []
    with _LOCK, path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))[-limit:][::-1]


def record_error(path, component, error_type, now=None, interval=60, max_rows=500):
    if max_rows < 1 or interval < 0:
        raise ValueError("Invalid log limits")
    path = Path(path)
    now = now or datetime.now(timezone.utc)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        rows = []
        if path.exists():
            with path.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        for row in reversed(rows):
            if row["component"] == component and row["error_type"] == error_type:
                previous = datetime.fromisoformat(row["occurred_at"])
                if (now - previous).total_seconds() < interval:
                    return False
                break
        rows.append(dict(zip(COLUMNS, (now.isoformat(), component, error_type))))
        temp = None
        try:
            with NamedTemporaryFile(mode="w", newline="", encoding="utf-8", dir=path.parent, delete=False) as handle:
                temp = Path(handle.name)
                writer = csv.DictWriter(handle, fieldnames=COLUMNS)
                writer.writeheader()
                writer.writerows(rows[-max_rows:])
            temp.replace(path)
        finally:
            if temp is not None and temp.exists():
                temp.unlink()
    return True
