"""Authenticated, per-account metadata registry for IP cameras and NVR channels.

RTSP credentials and complete stream URLs are deliberately never persisted.
"""
from __future__ import annotations

import re
from storage import user_auth

_HOST_RE = re.compile(r"^[A-Za-z0-9._:\-\[\]]{1,255}$")


def _client():
    return user_auth.get_client()


def list_cameras() -> list[dict]:
    response = (
        _client().table("camera_devices").select(
            "id,name,site_label,source_kind,protocol,endpoint_host,channel_label,enabled,created_at,updated_at"
        ).order("updated_at", desc=True).execute()
    )
    return response.data or []


def save_camera(*, name: str, site_label: str = "", source_kind: str = "ip_camera",
                protocol: str = "rtsp", endpoint_host: str = "", channel_label: str = "") -> dict:
    name = str(name).strip()
    site_label = str(site_label).strip()
    endpoint_host = str(endpoint_host).strip()
    channel_label = str(channel_label).strip()
    if not name or len(name) > 100:
        raise ValueError("Camera name must contain 1–100 characters.")
    if len(site_label) > 120 or len(channel_label) > 100:
        raise ValueError("Site or channel label is too long.")
    if source_kind not in {"ip_camera", "nvr_dvr"} or protocol not in {"rtsp", "rtsps"}:
        raise ValueError("Invalid camera type or protocol.")
    if endpoint_host and not _HOST_RE.fullmatch(endpoint_host):
        raise ValueError("Enter only a host/IP address here, without username, password, or URL path.")
    record = {
        "owner_id": user_auth.current_user_id(),
        "name": name,
        "site_label": site_label,
        "source_kind": source_kind,
        "protocol": protocol,
        "endpoint_host": endpoint_host,
        "channel_label": channel_label,
        "enabled": True,
    }
    response = _client().table("camera_devices").insert(record).execute()
    if not response.data:
        raise RuntimeError("Camera profile was not saved.")
    return response.data[0]


def set_camera_enabled(camera_id: str, enabled: bool) -> None:
    response = (
        _client().table("camera_devices").update({"enabled": bool(enabled)})
        .eq("id", str(camera_id)).eq("owner_id", user_auth.current_user_id()).execute()
    )
    if not response.data:
        raise RuntimeError("Camera profile not found in this account.")


def delete_camera(camera_id: str) -> None:
    response = (
        _client().table("camera_devices").delete()
        .eq("id", str(camera_id)).eq("owner_id", user_auth.current_user_id()).execute()
    )
    if not response.data:
        raise RuntimeError("Camera profile not found in this account.")
