from __future__ import annotations

import re


def _clean(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]+", "_", str(value).upper())
    return cleaned.strip("_") or fallback


def build_evidence_filename(
    worker_id: str | None,
    violation_type: str,
    source_type: str,
    event_id: str,
) -> str:
    """Build a safe, short evidence filename; identity is UNKNOWN until verified."""
    worker = _clean(worker_id or "UNKNOWN", "UNKNOWN")
    violation = _clean(violation_type, "UNKNOWN")
    source = _clean(source_type, "UNKNOWN")
    unique_id = _clean(event_id.rsplit("-", 1)[-1][:8], "EVENT")
    return f"{worker}_{violation}_{source}_{unique_id}.jpg"
