"""Local history of operator actions on safety alerts."""

import csv
from pathlib import Path
from threading import Lock

_LOCK = Lock()
COLUMNS = ("event_id", "occurred_at", "action", "operator", "note")


def append_action(path, event_id, occurred_at, action, operator, note=""):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        new_file = not path.exists() or path.stat().st_size == 0
        with path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=COLUMNS)
            if new_file:
                writer.writeheader()
            writer.writerow(dict(zip(COLUMNS, (event_id, occurred_at, action, operator, note))))


def action_history(path, event_id):
    path = Path(path)
    if not path.exists():
        return []
    with _LOCK, path.open(newline="", encoding="utf-8-sig") as handle:
        return [row for row in csv.DictReader(handle) if row.get("event_id") == str(event_id)]
