import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.person_tracking import PersonTracker, iou


class PersonTrackingTests(unittest.TestCase):
    def test_tracks_survive_small_movement(self):
        tracker = PersonTracker()
        first = tracker.update([(0, 0, 100, 200)], [])
        second = tracker.update([(3, 2, 103, 202)], [])
        self.assertEqual(first[0]["track_id"], second[0]["track_id"])

    def test_associates_ppe_to_containing_person(self):
        tracker = PersonTracker()
        result = tracker.update([(0, 0, 100, 200), (110, 0, 210, 200)],
                                [("helmet", (10, 5, 40, 30)), ("vest", (120, 50, 180, 100))])
        self.assertEqual(result[0]["ppe"], ["helmet"])
        self.assertEqual(result[1]["ppe"], ["vest"])

    def test_ambiguous_ppe_is_not_assigned(self):
        tracker = PersonTracker()
        result = tracker.update([(0, 0, 100, 200), (0, 0, 100, 200)],
                                [("helmet", (10, 5, 40, 30))])
        self.assertTrue(all(not item["ppe"] for item in result))
        self.assertEqual(tracker.unassigned_ppe, [("helmet", 1.0)])

    def test_association_preserves_confidence_and_rejects_near_ties(self):
        tracker = PersonTracker(association_margin=0.15)
        result = tracker.update([(0, 0, 100, 200), (10, 0, 110, 200)],
                                [("no_helmet", (5, 0, 55, 30), 0.7)])
        self.assertTrue(all(not item["ppe_scores"] for item in result))
        self.assertEqual(tracker.unassigned_ppe, [("no_helmet", 0.7)])
        result = tracker.update([(0, 0, 100, 200)], [("no_helmet", (5, 0, 55, 30), 0.7)])
        self.assertEqual(result[0]["ppe_scores"], {"no_helmet": 0.7})

    def test_expired_track_gets_new_id(self):
        tracker = PersonTracker(max_missed=1)
        first = tracker.update([(0, 0, 10, 20)], [])[0]["track_id"]
        tracker.update([], [])
        tracker.update([], [])
        self.assertNotEqual(first, tracker.update([(0, 0, 10, 20)], [])[0]["track_id"])

    def test_degenerate_boxes(self):
        self.assertEqual(iou((0, 0, 0, 0), (0, 0, 0, 0)), 0)
        self.assertEqual(PersonTracker().update([(0, 0, 0, 0)], []), [])

    def test_motion_prediction_bridges_short_occlusion(self):
        tracker = PersonTracker(max_missed=3)
        first = tracker.update([(0, 0, 20, 60)], [])[0]
        tracker.update([(12, 0, 32, 60)], [])
        tracker.update([], [])
        resumed = tracker.update([(36, 0, 56, 60)], [])[0]
        self.assertEqual(first["track_id"], resumed["track_id"])
        self.assertEqual(resumed["observations"], 3)

    def test_motion_separates_crossing_tracks(self):
        tracker = PersonTracker()
        initial = tracker.update([(0, 0, 20, 60), (60, 0, 80, 60)], [])
        tracker.update([(20, 0, 40, 60), (40, 0, 60, 60)], [])
        crossed = tracker.update([(40, 0, 60, 60), (20, 0, 40, 60)], [])
        by_id = {item["track_id"]: item["box"] for item in crossed}
        self.assertEqual(by_id[initial[0]["track_id"]][0], 40)
        self.assertEqual(by_id[initial[1]["track_id"]][0], 20)

    def test_far_detection_starts_new_track(self):
        tracker = PersonTracker()
        first = tracker.update([(0, 0, 20, 60)], [])[0]
        other = tracker.update([(500, 0, 520, 60)], [])[0]
        self.assertNotEqual(first["track_id"], other["track_id"])

    def test_large_scale_change_starts_new_track(self):
        tracker = PersonTracker()
        first = tracker.update([(0, 0, 20, 60)], [])[0]
        other = tracker.update([(0, 0, 100, 200)], [])[0]
        self.assertNotEqual(first["track_id"], other["track_id"])


if __name__ == "__main__":
    unittest.main()
