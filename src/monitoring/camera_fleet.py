"""Aggregate browser camera observations for the current dashboard session."""

from threading import Lock
from time import monotonic


class CameraFleet:
    def __init__(self, stale_after=8.0, clock=monotonic):
        if stale_after <= 0:
            raise ValueError("Stale threshold must be positive")
        self.stale_after = stale_after
        self.clock = clock
        self._lock = Lock()
        self._selected = {}
        self._observations = {}

    def select(self, cameras):
        """Remove deselected cameras so old readings never count as live."""
        with self._lock:
            self._selected = {c["id"]: c["name"] for c in cameras}
            self._observations = {key: value for key, value in self._observations.items()
                                  if key in self._selected}

    def observe(self, camera_id, playing, stats=None):
        stats = stats or {}
        with self._lock:
            if camera_id not in self._selected:
                return
            self._observations[camera_id] = {
                "at": self.clock(),
                "playing": bool(playing),
                "frame_state": stats.get("frame_health", {}).get("state", "WAITING"),
                "alerts": tuple(stats.get("active", [])),
                "frames": int(stats.get("frames", 0)),
            }

    def snapshot(self):
        with self._lock:
            now = self.clock()
            rows = []
            for camera_id, name in self._selected.items():
                observation = self._observations.get(camera_id)
                state = "WAITING"
                if observation:
                    if now - observation["at"] >= self.stale_after:
                        state = "STALE"
                    elif not observation["playing"]:
                        state = "OFFLINE"
                    else:
                        state = observation["frame_state"]
                live = state in {"FRESH", "REPEATED_FRAME"}
                rows.append({"id": camera_id, "name": name, "state": state,
                             "alerts": list(observation["alerts"]) if live else [],
                             "frames": observation["frames"] if observation else 0})
            return rows
