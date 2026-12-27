"""Summarize event records without changing their review status."""

from collections import Counter
from datetime import datetime, timezone


def event_day(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).date().isoformat()


def summarize_events(rows):
    """Count records by category, review status and UTC day."""
    categories, statuses, days, sources = Counter(), Counter(), Counter(), Counter()
    total = 0
    for row in rows:
        total += 1
        categories[str(row.get("violation_type") or "unknown")] += 1
        statuses[str(row.get("status") or "UNVERIFIED").upper()] += 1
        sources[str(row.get("source_type") or "unknown")] += 1
        day = event_day(row.get("processed_at"))
        if day:
            days[day] += 1
    reviewed = statuses["CONFIRMED"] + statuses["FALSE_POSITIVE"]
    return {"total": total, "categories": dict(categories), "sources": dict(sources),
            "statuses": dict(statuses), "days": dict(sorted(days.items())),
            "reviewed": reviewed, "review_coverage": reviewed / total if total else 0.0}
