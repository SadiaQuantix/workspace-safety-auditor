import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.frame_freshness import FrameFreshness


class Frame:
    def __init__(self, data):
        self.data = data

    def tobytes(self):
        return self.data


class FrameFreshnessTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.health = FrameFreshness(5, 10, clock=lambda: self.now)

    def test_waiting_before_first_frame(self):
        self.assertEqual(self.health.snapshot()["state"], "WAITING")

    def test_missing_frames_and_recovery(self):
        self.health.observe(Frame(b"a"))
        self.now = 5
        self.assertEqual(self.health.snapshot()["state"], "NO_FRAMES")
        self.health.observe(Frame(b"b"))
        self.assertEqual(self.health.snapshot()["state"], "FRESH")

    def test_repeated_frames_and_change(self):
        for second in range(11):
            self.now = second
            self.health.observe(Frame(b"a"))
        self.assertEqual(self.health.snapshot()["state"], "REPEATED_FRAME")
        self.health.observe(Frame(b"b"))
        self.assertEqual(self.health.snapshot()["state"], "FRESH")

    def test_missing_frames_take_priority(self):
        self.health.observe(Frame(b"a"))
        self.now = 20
        self.assertEqual(self.health.snapshot()["state"], "NO_FRAMES")

    def test_invalid_thresholds(self):
        with self.assertRaises(ValueError):
            FrameFreshness(0, 10)
        with self.assertRaises(ValueError):
            FrameFreshness(5, -1)


if __name__ == "__main__":
    unittest.main()
