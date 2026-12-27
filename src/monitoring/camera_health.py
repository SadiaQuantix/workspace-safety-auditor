from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
import uuid


@dataclass(frozen=True)
class CameraTransition:
    camera_id: str
    camera_name: str
    previous_state: str
    current_state: str
    transition: str
    occurred_at: str
    alert: Optional[dict]
    related_alert_id: Optional[str] = None


def recovery_record(transition: CameraTransition) -> dict:
    """Build a resolved system record for a completed recovery."""
    if transition.transition != "RECONNECTED":
        raise ValueError("A reconnection transition is required")
    related = f" Previous alert: {transition.related_alert_id}." if transition.related_alert_id else ""
    return {
        "event_id": f"SYS-RECOVERY-{uuid.uuid4().hex[:12].upper()}",
        "created_at": transition.occurred_at,
        "severity": "LOW",
        "title": f"Camera recovered: {transition.camera_name}",
        "message": f"Camera {transition.camera_id} resumed sending video.{related}",
        "status": "RESOLVED",
        "acknowledged_at": None,
        "acknowledged_by": None,
        "resolved_at": transition.occurred_at,
        "resolved_by": "System",
        "resolution_note": "Camera stream resumed.",
    }


class CameraHealthTracker:
    """Detect camera ONLINE/DISCONNECTED transitions without duplicate alerts."""

    ONLINE = "ONLINE"
    DISCONNECTED = "DISCONNECTED"

    def __init__(self):
        self._states: dict[str, str] = {}
        self._disconnect_alert_ids: dict[str, str] = {}

    @staticmethod
    def _timestamp(now: Optional[datetime] = None) -> str:
        value = now or datetime.now(timezone.utc)
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()

    def update(
        self,
        camera_id: str,
        camera_name: str,
        is_playing: bool,
        now: Optional[datetime] = None,
    ) -> Optional[CameraTransition]:
        camera_id = str(camera_id).strip()
        camera_name = str(camera_name).strip() or camera_id
        if not camera_id:
            raise ValueError("camera_id must not be empty")

        current = self.ONLINE if bool(is_playing) else self.DISCONNECTED
        previous = self._states.get(camera_id)
        occurred_at = self._timestamp(now)

        # First observation establishes the baseline; it is not a disconnect event.
        if previous is None:
            self._states[camera_id] = current
            return None
        if previous == current:
            return None

        self._states[camera_id] = current
        if current == self.DISCONNECTED:
            alert_id = f"SYS-CAMERA-{uuid.uuid4().hex[:12].upper()}"
            self._disconnect_alert_ids[camera_id] = alert_id
            alert = {
                "event_id": alert_id,
                "created_at": occurred_at,
                "severity": "HIGH",
                "title": f"Camera disconnected: {camera_name}",
                "message": (
                    f"Camera '{camera_name}' ({camera_id}) stopped sending live video. "
                    "Check camera power, browser permission, network, and stream connectivity."
                ),
                "status": "ACTIVE",
                "acknowledged_at": None,
                "acknowledged_by": None,
                "resolved_at": None,
                "resolved_by": None,
                "resolution_note": None,
            }
            return CameraTransition(
                camera_id, camera_name, previous, current, "DISCONNECTED",
                occurred_at, alert, alert_id
            )

        related_alert_id = self._disconnect_alert_ids.pop(camera_id, None)
        return CameraTransition(
            camera_id, camera_name, previous, current, "RECONNECTED",
            occurred_at, None, related_alert_id
        )

    def state(self, camera_id: str) -> str:
        return self._states.get(str(camera_id), "UNKNOWN")

    def snapshot(self) -> dict[str, str]:
        return dict(self._states)
