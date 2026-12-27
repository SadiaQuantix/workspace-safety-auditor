import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.incident_window import IncidentWindow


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


if __name__ == "__main__":
    unittest.main()
