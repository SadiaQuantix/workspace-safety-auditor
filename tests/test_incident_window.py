import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.incident_window import IncidentWindow, camera_incident_observations


class IncidentWindowTests(unittest.TestCase):
    def test_separate_people_and_repeat_suppression(self):
        window = IncidentWindow(10)
        observations = {(1, "no_helmet"): 0.6, (2, "no_helmet"): 0.8}
        self.assertEqual(set(window.candidates(observations, 0)), set(observations))
        for key in observations:
            window.mark_saved(key, 0)
        self.assertEqual(window.candidates(observations, 5), [])
        self.assertEqual(set(window.candidates(observations, 15)), set(observations))

    def test_failed_save_can_be_retried(self):
        window = IncidentWindow(10)
        observation = {(1, "no_vest"): 0.8}
        self.assertEqual(window.candidates(observation, 0), [(1, "no_vest")])
        self.assertEqual(window.candidates(observation, 1), [(1, "no_vest")])

    def test_unassigned_then_assigned_does_not_duplicate(self):
        window = IncidentWindow(10)
        window.mark_saved((None, "no_gloves"), 0)
        self.assertEqual(window.candidates({(3, "no_gloves"): 0.7}, 1), [])
        self.assertEqual(window.candidates({(None, "no_gloves"): 0.6}, 2), [])

    def test_distinct_classes_are_independent(self):
        window = IncidentWindow(10)
        window.mark_saved((1, "no_helmet"), 0)
        self.assertEqual(window.candidates({(1, "no_vest"): 0.8}, 1), [(1, "no_vest")])

    def test_camera_incident_grouping_suppresses_track_id_churn(self):
        observations = {
            (1, "no_helmet"): 0.72,
            (9, "no_helmet"): 0.88,
            (2, "no_vest"): 0.61,
        }
        grouped = camera_incident_observations(observations)
        self.assertEqual(grouped, {
            (None, "no_helmet"): 0.88,
            (None, "no_vest"): 0.61,
        })

    def test_continuous_camera_violation_creates_one_event_until_clear(self):
        window = IncidentWindow(10)
        first = camera_incident_observations({(1, "no_helmet"): 0.8})
        self.assertEqual(window.candidates(first, 0), [(None, "no_helmet")])
        window.mark_saved((None, "no_helmet"), 0)
        for timestamp, track_id in [(2, 3), (4, 8), (6, 11), (8, 20)]:
            current = camera_incident_observations({(track_id, "no_helmet"): 0.7})
            self.assertEqual(window.candidates(current, timestamp), [])
        self.assertEqual(
            window.candidates(camera_incident_observations({(21, "no_helmet"): 0.9}), 19),
            [(None, "no_helmet")],
        )


if __name__ == "__main__":
    unittest.main()
