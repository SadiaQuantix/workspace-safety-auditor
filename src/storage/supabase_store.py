from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import streamlit as st
from storage import user_auth


def get_client():
    """Return only the current Streamlit user's authenticated Supabase client."""
    return user_auth.get_client()


def clear_client_cache() -> None:
    """No shared client cache exists; retained for diagnostics compatibility."""
    return None


def is_configured() -> bool:
    return user_auth.is_configured()


def get_bucket() -> str:
    try:
        value = st.secrets.get("SUPABASE_BUCKET")
        return str(value) if value else "safety-evidence"
    except Exception:
        return "safety-evidence"


def get_connection_diagnostics() -> dict[str, Any]:
    try:
        client = get_client()
        user_id = user_auth.current_user_id()
        response = client.table("violation_events").select("event_id", count="exact").limit(1).execute()
        return {
            "url_configured": True, "key_configured": True,
            "project_host": urlparse(user_auth._url()).hostname or "Unavailable",
            "bucket": get_bucket(), "client_created": True,
            "connection_ok": True, "event_count": response.count or 0,
            "user_scope": user_id, "error": None,
        }
    except Exception as exc:
        return {
            "url_configured": is_configured(), "key_configured": is_configured(),
            "project_host": "Unavailable", "bucket": get_bucket(),
            "client_created": False, "connection_ok": False,
            "event_count": 0, "error": f"{type(exc).__name__}: {exc}",
        }


def test_connection() -> dict[str, Any]:
    return get_connection_diagnostics()


def fetch_events() -> list[dict[str, Any]]:
    client = get_client()
    all_events: list[dict[str, Any]] = []
    page_size, start = 500, 0
    while True:
        response = (client.table("violation_events").select("*")
                    .order("processed_at", desc=True)
                    .range(start, start + page_size - 1).execute())
        batch = response.data or []
        all_events.extend(batch)
        if len(batch) < page_size:
            break
        start += page_size
    return all_events


def _owned_storage_path(storage_path: str) -> str:
    user_id = user_auth.current_user_id()
    clean = str(storage_path).replace("\\", "/").lstrip("/")
    if clean.startswith(user_id + "/"):
        return clean
    if clean.startswith("events/"):
        return f"{user_id}/{clean}"
    return f"{user_id}/events/{Path(clean).name}"


def upload_evidence(local_path: str, storage_path: str) -> str:
    path = Path(local_path)
    if not path.is_file():
        raise FileNotFoundError(f"Evidence file not found: {path}")
    content_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    owned_path = _owned_storage_path(storage_path)
    bucket = get_client().storage.from_(get_bucket())
    payload = path.read_bytes()
    try:
        bucket.upload(path=owned_path, file=payload,
                      file_options={"content-type": content_type, "upsert": "true"})
    except Exception:
        bucket.update(path=owned_path, file=payload,
                      file_options={"content-type": content_type})
    return owned_path


def save_event(event: dict[str, Any], local_evidence_path: str | None = None,
               ignore_duplicates: bool = False) -> None:
    record = dict(event)
    record["owner_id"] = user_auth.current_user_id()
    if local_evidence_path:
        original = str(record.get("evidence_path") or
                       f"events/{record['event_id']}/{Path(local_evidence_path).name}")
        record["evidence_path"] = upload_evidence(local_evidence_path, original)
    get_client().table("violation_events").upsert(
        record, on_conflict="event_id", ignore_duplicates=ignore_duplicates
    ).execute()


def update_event_status(event_id: str, status: str) -> None:
    response = (get_client().table("violation_events").update({"status": status})
                .eq("event_id", event_id)
                .eq("owner_id", user_auth.current_user_id()).execute())
    if not response.data:
        raise RuntimeError("No event belonging to this account was updated.")


def create_signed_evidence_url(storage_path: str, expires_in: int = 3600) -> str | None:
    if not storage_path:
        return None
    owned_path = _owned_storage_path(storage_path)
    result = get_client().storage.from_(get_bucket()).create_signed_url(owned_path, expires_in)
    if isinstance(result, dict):
        return result.get("signedURL") or result.get("signedUrl")
    return None
