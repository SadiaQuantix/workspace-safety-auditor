"""Summarize evidence references without changing or deleting files."""

from pathlib import Path
from math import isnan


def evidence_inventory(rows, root):
    root = Path(root)
    entries = []
    references = {}
    for row in rows:
        value = row.get("evidence_path")
        reference = "" if value is None or isinstance(value, float) and isnan(value) else str(value).strip()
        if reference:
            candidate = Path(reference)
            if not candidate.is_absolute():
                candidate = root / candidate
            state = "LOCAL_AVAILABLE" if candidate.is_file() else "NOT_LOCAL"
            references[reference] = references.get(reference, 0) + 1
        else:
            state = "NO_REFERENCE"
        entries.append({"event_id": row.get("event_id"), "evidence_path": reference, "state": state})
    for entry in entries:
        entry["reference_count"] = references.get(entry["evidence_path"], 0)
    return entries
