"""Site-local RTSP frame reader for the free Windows relay prototype.

The RTSP URL (including credentials) must be supplied only to this local
process, for example from a user-scoped environment variable. Never pass it
to Streamlit, logs, telemetry, or a hosted service.
"""
from __future__ import annotations

import time
from threading import RLock

import cv2

from .rtsp_config import RTSPSource, parse_rtsp_source


class RTSPFrameSource:
    """Read frames from one RTSP camera with bounded reconnect backoff.

    This class is a local capture primitive, not a network server or remote
    gateway. It binds no ports and exposes frames only to its caller.
    """

    def __init__(
        self,
        source: str | RTSPSource,
        *,
        open_timeout_ms: int = 5000,
        read_timeout_ms: int = 5000,
        retry_initial_seconds: float = 1.0,
        retry_max_seconds: float = 15.0,
        clock=time.monotonic,
        capture_factory=None,
    ):
        self.source = parse_rtsp_source(source) if isinstance(source, str) else source
        if not isinstance(self.source, RTSPSource):
            raise TypeError("source must be an RTSP URL or RTSPSource")
        if open_timeout_ms < 1 or read_timeout_ms < 1:
            raise ValueError("Camera timeouts must be positive")
        if retry_initial_seconds <= 0 or retry_max_seconds < retry_initial_seconds:
            raise ValueError("Invalid reconnect backoff settings")
        self.open_timeout_ms = int(open_timeout_ms)
        self.read_timeout_ms = int(read_timeout_ms)
        self.retry_initial_seconds = float(retry_initial_seconds)
        self.retry_max_seconds = float(retry_max_seconds)
        self._clock = clock
        self._capture_factory = capture_factory or cv2.VideoCapture
        self._capture = None
        self._next_retry_at = 0.0
        self._retry_delay = self.retry_initial_seconds
        self._lock = RLock()
        self.frames_read = 0
        self.reconnect_attempts = 0
        self.last_frame_at = None
        self.last_error = ""

    @property
    def camera_label(self) -> str:
        return self.source.redacted_url

    def _release(self):
        capture, self._capture = self._capture, None
        if capture is not None:
            try:
                capture.release()
            except Exception:
                pass

    def _connect(self, now: float) -> bool:
        if now < self._next_retry_at:
            return False
        self._release()
        self.reconnect_attempts += 1
        try:
            params = []
            if hasattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC"):
                params.extend([cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, self.open_timeout_ms])
            if hasattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC"):
                params.extend([cv2.CAP_PROP_READ_TIMEOUT_MSEC, self.read_timeout_ms])
            if params:
                capture = self._capture_factory(self.source.url, cv2.CAP_FFMPEG, params)
            else:
                capture = self._capture_factory(self.source.url, cv2.CAP_FFMPEG)
            if not capture or not capture.isOpened():
                if capture:
                    capture.release()
                raise OSError("Camera stream could not be opened")
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            self._capture = capture
            self._retry_delay = self.retry_initial_seconds
            self._next_retry_at = 0.0
            self.last_error = ""
            return True
        except Exception as exc:
            self._capture = None
            self.last_error = type(exc).__name__
            self._next_retry_at = now + self._retry_delay
            self._retry_delay = min(self.retry_max_seconds, self._retry_delay * 2)
            return False

    def read(self):
        """Return a fresh BGR frame, or None while disconnected/retrying."""
        with self._lock:
            now = self._clock()
            if self._capture is None and not self._connect(now):
                return None
            try:
                ok, frame = self._capture.read()
                if not ok or frame is None:
                    self._release()
                    self.last_error = "FrameReadFailed"
                    self._next_retry_at = now + self._retry_delay
                    self._retry_delay = min(self.retry_max_seconds, self._retry_delay * 2)
                    return None
                self.frames_read += 1
                self.last_frame_at = now
                self.last_error = ""
                return frame
            except Exception as exc:
                self._release()
                self.last_error = type(exc).__name__
                self._next_retry_at = now + self._retry_delay
                self._retry_delay = min(self.retry_max_seconds, self._retry_delay * 2)
                return None

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "connected": self._capture is not None,
                "frames_read": self.frames_read,
                "reconnect_attempts": self.reconnect_attempts,
                "last_frame_at": self.last_frame_at,
                "next_retry_at": self._next_retry_at,
                "camera": self.camera_label,
                "error": self.last_error,
            }

    def close(self):
        with self._lock:
            self._release()
            self._next_retry_at = 0.0
