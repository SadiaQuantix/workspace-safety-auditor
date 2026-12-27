import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.camera_fleet import CameraFleet


class CameraFleetTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.fleet = CameraFleet(stale_after=8, clock=lambda: self.now)
        self.a = {"id": "a", "name": "Workshop"}
        self.b = {"id": "b", "name": "Entrance"}
        self.fleet.select([self.a, self.b])

    def test_independent_states_and_alerts(self):
        self.fleet.observe("a", True, {"frame_health": {"state": "FRESH"},
                                       "active": ["no_helmet"], "frames": 20})
        self.fleet.observe("b", False)
        a, b = self.fleet.snapshot()
        self.assertEqual(a["state"], "FRESH")
        self.assertEqual(a["alerts"], ["no_helmet"])
        self.assertEqual(b["state"], "OFFLINE")
        self.assertEqual(b["alerts"], [])

    def test_stale_readings_do_not_count_as_live(self):
        self.fleet.observe("a", True, {"frame_health": {"state": "FRESH"}, "active": ["no_vest"]})
        self.now = 8
        a = self.fleet.snapshot()[0]
        self.assertEqual(a["state"], "STALE")
        self.assertEqual(a["alerts"], [])
        self.fleet.observe("a", True, {"frame_health": {"state": "FRESH"}})
        self.assertEqual(self.fleet.snapshot()[0]["state"], "FRESH")

    def test_deselection_discards_old_observations(self):
        self.fleet.observe("a", True, {"frame_health": {"state": "FRESH"}})
        self.fleet.select([self.b])
        self.fleet.observe("a", True, {"frame_health": {"state": "FRESH"}})
        self.fleet.select([self.a, self.b])
        self.assertEqual(self.fleet.snapshot()[0]["state"], "WAITING")

    def test_missing_and_repeated_frames_are_distinct(self):
        self.fleet.observe("a", True, {"frame_health": {"state": "NO_FRAMES"}})
        self.fleet.observe("b", True, {"frame_health": {"state": "REPEATED_FRAME"}})
        a, b = self.fleet.snapshot()
        self.assertEqual(a["state"], "NO_FRAMES")
        self.assertEqual(b["state"], "REPEATED_FRAME")


if __name__ == "__main__":
    unittest.main()
