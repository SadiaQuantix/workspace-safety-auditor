
from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import streamlit as st
from supabase import create_client


def _setting(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name)
    if value:
        return value

    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass

    return default


@st.cache_resource(show_spinner=False)
def get_client():
    """Create and cache the Supabase client."""
    url = _setting("SUPABASE_URL")
    key = _setting("SUPABASE_KEY")

    if not url or not key:
        return None

    return create_client(url, key)


def clear_client_cache() -> None:
    """Clear cached credentials/client after configuration changes."""
    get_client.clear()


def is_configured() -> bool:
    return get_client() is not None


def get_bucket() -> str:
    return _setting("SUPABASE_BUCKET", "safety-evidence") or "safety-evidence"


def get_connection_diagnostics() -> dict[str, Any]:
    """Return safe configuration details without exposing credentials."""
    url = _setting("SUPABASE_URL")
    key = _setting("SUPABASE_KEY")

    host = None
    if url:
        host = urlparse(url).hostname

    return {
        "url_configured": bool(url),
        "key_configured": bool(key),
        "project_host": host or "Unavailable",
        "bucket": get_bucket(),
        "client_created": False,
        "connection_ok": False,
        "event_count": 0,
        "error": None,
    }


def test_connection() -> dict[str, Any]:
    """Test database access and obtain the exact visible event count."""
    result = get_connection_diagnostics()

    try:
        client = get_client()

        if client is None:
            result["error"] = (
                "SUPABASE_URL or SUPABASE_KEY is missing."
            )
            return result

        result["client_created"] = True

        response = (
            client.table("violation_events")
            .select("event_id", count="exact")
            .limit(1)
            .execute()
        )

        result["connection_ok"] = True
        result["event_count"] = response.count or 0

    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"

    return result


def fetch_events() -> list[dict[str, Any]]:
    """Fetch all visible events using explicit pagination."""
    client = get_client()

    if client is None:
        raise RuntimeError(
            "Supabase is not configured. Check SUPABASE_URL and SUPABASE_KEY."
        )

    all_events: list[dict[str, Any]] = []
    page_size = 500
    start = 0

    while True:
        response = (
            client.table("violation_events")
            .select("*")
            .order("processed_at", desc=True)
            .range(start, start + page_size - 1)
            .execute()
        )

        batch = response.data or []
        all_events.extend(batch)

        if len(batch) < page_size:
            break

        start += page_size

    return all_events


def upload_evidence(local_path: str, storage_path: str) -> str:
    """Upload or replace an evidence file in the private bucket."""
    client = get_client()

    if client is None:
        raise RuntimeError("Supabase is not configured.")

    path = Path(local_path)

    if not path.is_file():
        raise FileNotFoundError(f"Evidence file not found: {path}")

    content_type = (
        "image/png"
        if path.suffix.lower() == ".png"
        else "image/jpeg"
    )

    payload = path.read_bytes()
    bucket = client.storage.from_(get_bucket())

    try:
        bucket.upload(
            path=storage_path,
            file=payload,
            file_options={
                "content-type": content_type,
                "upsert": "true",
            },
        )
    except Exception:
        bucket.update(
            path=storage_path,
            file=payload,
            file_options={"content-type": content_type},
        )

    return storage_path


def save_event(
    event: dict[str, Any],
    local_evidence_path: str | None = None,
    ignore_duplicates: bool = False,
) -> None:
    """Upload evidence and upsert the event using its stable ID."""
    client = get_client()

    if client is None:
        raise RuntimeError("Supabase is not configured.")

    record = dict(event)

    if local_evidence_path:
        storage_path = str(
            record.get("evidence_path")
            or (
                f"events/{record['event_id']}/"
                f"{Path(local_evidence_path).name}"
            )
        )

        record["evidence_path"] = upload_evidence(
            local_evidence_path,
            storage_path,
        )

    client.table("violation_events").upsert(
        record,
        on_conflict="event_id",
        ignore_duplicates=ignore_duplicates,
    ).execute()


def update_event_status(event_id: str, status: str) -> None:
    client = get_client()

    if client is None:
        raise RuntimeError("Supabase is not configured.")

    response = (
        client.table("violation_events")
        .update({"status": status})
        .eq("event_id", event_id)
        .execute()
    )

    if not response.data:
        raise RuntimeError(
            f"No database event was updated for ID: {event_id}"
        )


def create_signed_evidence_url(
    storage_path: str,
    expires_in: int = 3600,
) -> str | None:
    if not storage_path:
        return None

    client = get_client()

    if client is None:
        return None

    result = (
        client.storage.from_(get_bucket())
        .create_signed_url(storage_path, expires_in)
    )

    if isinstance(result, dict):
        return (
            result.get("signedURL")
            or result.get("signedUrl")
        )

    return None
