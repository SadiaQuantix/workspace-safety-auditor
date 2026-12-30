import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.rtsp_relay import RTSPFrameSource


class FakeClock:
    def __init__(self):
        self.value = 100.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeCapture:
    def __init__(self, opened=True, frame_ok=True):
        self.opened = opened
        self.frame_ok = frame_ok
        self.released = False
        self.settings = []

    def isOpened(self):
        return self.opened

    def set(self, key, value):
        self.settings.append((key, value))
        return True

    def read(self):
        return self.frame_ok, "frame" if self.frame_ok else None

    def release(self):
        self.released = True


class RTSPFrameSourceTests(unittest.TestCase):
    def test_reads_frames_and_exposes_only_redacted_camera_label(self):
        clock = FakeClock()
        captures = []

        def factory(*args):
            capture = FakeCapture()
            captures.append(capture)
            return capture

        source = RTSPFrameSource(
            "rtsp://operator:secret@192.168.1.20/live",
            clock=clock,
            capture_factory=factory,
        )
        self.assertEqual(source.read(), "frame")
        self.assertEqual(source.snapshot()["frames_read"], 1)
        self.assertNotIn("secret", source.snapshot()["camera"])
        self.assertNotIn("operator", source.snapshot()["camera"])
        source.close()
        self.assertTrue(captures[0].released)
        self.assertFalse(source.snapshot()["connected"])

    def test_failed_open_uses_bounded_backoff(self):
        clock = FakeClock()
        attempts = []

        def factory(*args):
            attempts.append(args)
            return FakeCapture(opened=False)

        source = RTSPFrameSource(
            "rtsp://camera.local/live",
            clock=clock,
            capture_factory=factory,
            retry_initial_seconds=2,
            retry_max_seconds=4,
        )
        self.assertIsNone(source.read())
        self.assertEqual(len(attempts), 1)
        self.assertIsNone(source.read())
        self.assertEqual(len(attempts), 1)
        clock.advance(2)
        self.assertIsNone(source.read())
        self.assertEqual(len(attempts), 2)
        self.assertEqual(source.snapshot()["reconnect_attempts"], 2)

    def test_failed_frame_releases_capture_and_retries(self):
        clock = FakeClock()
        captures = []

        def factory(*args):
            capture = FakeCapture(frame_ok=False)
            captures.append(capture)
            return capture

        source = RTSPFrameSource(
            "rtsp://camera.local/live",
            clock=clock,
            capture_factory=factory,
            retry_initial_seconds=1,
            retry_max_seconds=2,
        )
        self.assertIsNone(source.read())
        self.assertTrue(captures[0].released)
        self.assertFalse(source.snapshot()["connected"])
        clock.advance(1)
        self.assertIsNone(source.read())
        self.assertEqual(len(captures), 2)

    def test_invalid_timeout_is_rejected(self):
        with self.assertRaises(ValueError):
            RTSPFrameSource("rtsp://camera.local/live", open_timeout_ms=0)


if __name__ == "__main__":
    unittest.main()
