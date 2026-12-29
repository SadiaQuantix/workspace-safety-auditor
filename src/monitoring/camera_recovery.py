"""Bounded recovery for a local camera capture, with one event per outage."""

from datetime import datetime, timezone
from time import sleep
from time import monotonic


class BrowserRecovery:
    """Control opt-in browser restart requests; the browser owns actual capture."""

    def __init__(self, retry_interval=3.0, max_attempts=5, start_timeout=10.0, clock=monotonic):
        if retry_interval < 0 or max_attempts < 1 or start_timeout <= 0:
            raise ValueError("Invalid recovery settings")
        self.retry_interval = retry_interval
        self.max_attempts = max_attempts
        self.start_timeout = start_timeout
        self.clock = clock
        self.phase = "IDLE"
        self.desired = None
        self.attempts = 0
        self.deadline = None

    def tick(self, enabled, healthy, started=None):
        if started is None:
            started = getattr(self, "camera_started", None)
        now = self.clock()
        if not enabled:
            self.phase, self.desired, self.attempts, self.deadline = "IDLE", None, 0, None
        elif self.phase == "IDLE" and started is False:
            # Browsers require a user gesture to acquire camera permission.
            # Keep streamlit-webrtc's manual START control available until the
            # operator starts the camera; recovery takes over only afterwards.
            self.desired = None
        elif self.phase == "IDLE":
            self.phase, self.desired = "STARTING", True
            self.attempts = 1
            self.deadline = now + self.start_timeout
        elif healthy and self.phase in {"STARTING", "RUNNING"}:
            self.phase, self.desired, self.attempts, self.deadline = "RUNNING", True, 0, None
        elif self.phase == "RUNNING":
            self.phase, self.desired = "STOPPING", False
            self.deadline = now + self.retry_interval
        elif self.phase == "STARTING" and now >= self.deadline:
            if self.attempts >= self.max_attempts:
                self.phase, self.desired, self.deadline = "EXHAUSTED", False, None
            else:
                self.phase, self.desired = "STOPPING", False
                self.deadline = now + self.retry_interval
        elif self.phase == "STOPPING" and now >= self.deadline:
            self.attempts += 1
            self.phase, self.desired = "STARTING", True
            self.deadline = now + self.start_timeout
        return self.desired


class RecoveringCapture:
    def __init__(self, factory, retry_interval=2.0, max_attempts=5, wait=sleep, on_event=None):
        if retry_interval < 0 or max_attempts < 1:
            raise ValueError("Retry interval must be nonnegative and attempts positive")
        self.factory = factory
        self.retry_interval = retry_interval
        self.max_attempts = max_attempts
        self.wait = wait
        self.on_event = on_event or (lambda event: None)
        self._capture = None
        self._online = False
        self._outage = False
        self._exhausted = False

    def _event(self, kind, **details):
        self.on_event({"transition": kind, "occurred_at": datetime.now(timezone.utc).isoformat(),
                       **details})

    def _close_capture(self):
        if self._capture is not None:
            self._capture.release()
            self._capture = None

    def _read_capture(self):
        try:
            if self._capture is not None and self._capture.isOpened():
                success, frame = self._capture.read()
                if success and frame is not None:
                    return True, frame
        except Exception:
            pass
        return False, None

    def read(self):
        if self._exhausted:
            return False, None
        if self._online:
            success, frame = self._read_capture()
            if success:
                return True, frame
            self._online = False
            self._outage = True
            self._close_capture()
            self._event("DISCONNECTED")
        for attempt in range(1, self.max_attempts + 1):
            if self._outage or attempt > 1:
                self.wait(self.retry_interval)
            try:
                self._capture = self.factory()
                success, frame = self._read_capture()
            except Exception:
                success, frame = False, None
            if success:
                self._online = True
                if self._outage:
                    self._event("RECONNECTED", attempt=attempt)
                else:
                    self._event("CONNECTED", attempt=attempt)
                self._outage = False
                return True, frame
            self._close_capture()
            if not self._outage:
                self._outage = True
                self._event("DISCONNECTED")
            self._event("RETRY_FAILED", attempt=attempt)
        self._exhausted = True
        self._event("RETRY_EXHAUSTED", attempts=self.max_attempts)
        return False, None

    def release(self):
        self._close_capture()
        self._online = False
        self._exhausted = True
