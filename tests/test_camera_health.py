import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.camera_health import CameraHealthTracker


class CameraHealthTrackerTests(unittest.TestCase):
    def setUp(self):
        self.tracker = CameraHealthTracker()
        self.now = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)

    def test_initial_observation_is_baseline(self):
        self.assertIsNone(self.tracker.update("webcam", "Browser Webcam", True, self.now))
        self.assertEqual(self.tracker.state("webcam"), "ONLINE")

    def test_disconnect_creates_high_system_alert(self):
        self.tracker.update("webcam", "Browser Webcam", True, self.now)
        result = self.tracker.update("webcam", "Browser Webcam", False, self.now)
        self.assertEqual(result.transition, "DISCONNECTED")
        self.assertEqual(result.alert["severity"], "HIGH")
        self.assertEqual(result.alert["status"], "ACTIVE")

    def test_repeated_offline_poll_does_not_duplicate(self):
        self.tracker.update("webcam", "Browser Webcam", True, self.now)
        first = self.tracker.update("webcam", "Browser Webcam", False, self.now)
        second = self.tracker.update("webcam", "Browser Webcam", False, self.now)
        self.assertIsNotNone(first.alert)
        self.assertIsNone(second)

    def test_reconnect_links_to_original_disconnect_alert(self):
        self.tracker.update("webcam", "Browser Webcam", True, self.now)
        disconnected = self.tracker.update("webcam", "Browser Webcam", False, self.now)
        reconnected = self.tracker.update("webcam", "Browser Webcam", True, self.now)
        self.assertEqual(reconnected.transition, "RECONNECTED")
        self.assertEqual(reconnected.related_alert_id, disconnected.alert["event_id"])
        self.assertIsNone(reconnected.alert)

    def test_reconnect_transition_is_emitted_once(self):
        self.tracker.update("webcam", "Browser Webcam", True, self.now)
        self.tracker.update("webcam", "Browser Webcam", False, self.now)
        self.tracker.update("webcam", "Browser Webcam", True, self.now)
        self.assertIsNone(self.tracker.update("webcam", "Browser Webcam", True, self.now))

    def test_cameras_are_independent(self):
        self.tracker.update("cam-a", "Gate", True, self.now)
        self.tracker.update("cam-b", "Warehouse", True, self.now)
        self.tracker.update("cam-a", "Gate", False, self.now)
        self.assertEqual(self.tracker.state("cam-b"), "ONLINE")

    def test_empty_id_rejected(self):
        with self.assertRaises(ValueError):
            self.tracker.update("", "Unknown", True, self.now)


if __name__ == "__main__":
    unittest.main()
