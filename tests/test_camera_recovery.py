import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.camera_health import CameraHealthTracker, recovery_record
from monitoring.camera_recovery import BrowserRecovery, RecoveringCapture


class Capture:
    def __init__(self, frames):
        self.frames = list(frames)
        self.released = False

    def isOpened(self):
        return True

    def read(self):
        return self.frames.pop(0) if self.frames else (False, None)

    def release(self):
        self.released = True


class CaptureRecoveryTests(unittest.TestCase):
    def test_temporary_failure_recovers_once(self):
        first = Capture([(True, "a"), (False, None)])
        failed = Capture([])
        recovered = Capture([(True, "b"), (True, "c")])
        captures = iter([first, failed, recovered])
        events, waits = [], []
        camera = RecoveringCapture(lambda: next(captures), retry_interval=2, max_attempts=3,
                                   wait=waits.append, on_event=events.append)
        self.assertEqual(camera.read(), (True, "a"))
        self.assertEqual(camera.read(), (True, "b"))
        self.assertEqual(camera.read(), (True, "c"))
        self.assertEqual([e["transition"] for e in events],
                         ["CONNECTED", "DISCONNECTED", "RETRY_FAILED", "RECONNECTED"])
        self.assertEqual(waits, [2, 2])
        self.assertTrue(first.released and failed.released)
        camera.release()
        self.assertTrue(recovered.released)

    def test_permanent_failure_is_bounded(self):
        events, captures = [], []

        def factory():
            capture = Capture([])
            captures.append(capture)
            return capture

        camera = RecoveringCapture(factory, max_attempts=2, wait=lambda _: None, on_event=events.append)
        self.assertEqual(camera.read(), (False, None))
        self.assertEqual(camera.read(), (False, None))
        self.assertEqual(len(captures), 2)
        self.assertTrue(all(c.released for c in captures))
        self.assertEqual(sum(e["transition"] == "DISCONNECTED" for e in events), 1)
        self.assertEqual(events[-1]["transition"], "RETRY_EXHAUSTED")

    def test_factory_exception_is_retried(self):
        def factory():
            raise OSError("camera unavailable")

        camera = RecoveringCapture(factory, max_attempts=2, wait=lambda _: None)
        self.assertEqual(camera.read(), (False, None))


class BrowserRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.recovery = BrowserRecovery(2, 2, 5, clock=lambda: self.now)

    def test_auto_recovery_waits_for_manual_camera_start(self):
        self.assertIsNone(self.recovery.tick(True, False, started=False))
        self.assertEqual(self.recovery.phase, "IDLE")
        self.assertIsNone(self.recovery.desired)
        self.assertTrue(self.recovery.tick(True, False, started=True))
        self.assertEqual(self.recovery.phase, "STARTING")

    def test_loss_restart_and_recovery(self):
        self.assertTrue(self.recovery.tick(True, False))
        self.assertTrue(self.recovery.tick(True, True))
        self.assertFalse(self.recovery.tick(True, False))
        self.now = 2
        self.assertTrue(self.recovery.tick(True, False))
        self.assertTrue(self.recovery.tick(True, True))
        self.assertEqual(self.recovery.phase, "RUNNING")

    def test_failed_starts_exhaust_and_can_be_reset(self):
        self.recovery.tick(True, False)
        self.now = 5
        self.assertFalse(self.recovery.tick(True, False))
        self.now = 7
        self.assertTrue(self.recovery.tick(True, False))
        self.now = 12
        self.assertFalse(self.recovery.tick(True, False))
        self.assertEqual(self.recovery.phase, "EXHAUSTED")
        self.assertIsNone(self.recovery.tick(False, False))
        self.assertTrue(self.recovery.tick(True, False))

    def test_recovery_record_links_disconnect(self):
        tracker = CameraHealthTracker()
        tracker.update("cam", "Camera", True)
        lost = tracker.update("cam", "Camera", False)
        resumed = tracker.update("cam", "Camera", True)
        record = recovery_record(resumed)
        self.assertEqual(record["status"], "RESOLVED")
        self.assertIn(lost.alert["event_id"], record["message"])
        self.assertEqual(record["created_at"], record["resolved_at"])


if __name__ == "__main__":
    unittest.main()
