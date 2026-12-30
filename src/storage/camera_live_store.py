"""Owner-scoped remote CCTV preview metadata and signed image URLs."""
from __future__ import annotations

from datetime import datetime, timezone
from storage import user_auth

BUCKET = "camera-live-frames"


def list_live_cameras() -> list[dict]:
    response = (
        user_auth.get_client().table("camera_live_status")
        .select("camera_id,owner_id,object_path,status,active_violations,frames_published,last_seen_at,updated_at")
        .order("last_seen_at", desc=True).execute()
    )
    return response.data or []


def signed_frame_url(object_path: str, expires_in: int = 45) -> str:
    if not object_path or object_path.startswith("/") or ".." in object_path.split("/"):
        raise ValueError("Invalid camera frame path.")
    response = user_auth.get_client().storage.from_(BUCKET).create_signed_url(object_path, expires_in)
    return response.get("signedURL") or response.get("signedUrl") or ""
