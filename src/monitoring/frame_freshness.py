"""Track arrival and exact repetition of camera frames using a monotonic clock."""

from hashlib import blake2b
from threading import Lock
from time import monotonic


class FrameFreshness:
    def __init__(self, timeout_seconds=5.0, repeat_seconds=15.0, clock=monotonic):
        if timeout_seconds <= 0 or repeat_seconds <= 0:
            raise ValueError("Frame thresholds must be positive")
        self.timeout_seconds = float(timeout_seconds)
        self.repeat_seconds = float(repeat_seconds)
        self._clock = clock
        self._lock = Lock()
        self._last_arrival = None
        self._last_change = None
        self._digest = None

    def observe(self, image):
        """Record every incoming frame, including frames skipped by inference."""
        # Hash a small spatial sample rather than copying every full-resolution frame.
        # Frame arrival is still tracked for every frame; this keeps health checks cheap.
        if hasattr(image, "tobytes") and not hasattr(image, "shape"):
            payload = image.tobytes()
        else:
            sample = image[::8, ::8]
            payload = sample.tobytes()
        digest = blake2b(payload, digest_size=16).digest()
        with self._lock:
            now = self._clock()
            if digest != self._digest:
                self._last_change = now
                self._digest = digest
            self._last_arrival = now

    def snapshot(self):
        with self._lock:
            now = self._clock()
            if self._last_arrival is None:
                return {"state": "WAITING", "frame_age_seconds": None}
            age = max(0.0, now - self._last_arrival)
            if age >= self.timeout_seconds:
                state = "NO_FRAMES"
            elif now - self._last_change >= self.repeat_seconds:
                state = "REPEATED_FRAME"
            else:
                state = "FRESH"
            return {"state": state, "frame_age_seconds": age}
