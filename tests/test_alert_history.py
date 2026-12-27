import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from alerts.alert_history import action_history, append_action
from monitoring.incident_window import incident_observations


class AlertHistoryTests(unittest.TestCase):
    def test_actions_are_scoped_and_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "actions.csv"
            self.assertEqual(action_history(path, "A"), [])
            append_action(path, "A", "t1", "ACKNOWLEDGED", "Operator")
            append_action(path, "B", "t2", "RESOLVED", "Operator", "Done")
            append_action(path, "A", "t3", "RESOLVED", "Operator", "Reviewed")
            rows = action_history(path, "A")
            self.assertEqual([r["action"] for r in rows], ["ACKNOWLEDGED", "RESOLVED"])
            self.assertEqual(rows[-1]["note"], "Reviewed")

    def test_incidents_use_explicit_detections_only(self):
        tracks = [{"track_id": 1, "ppe_scores": {"helmet": 0.9, "no_vest": 0.7}}]
        observations = incident_observations(tracks, [("no_helmet", 0.6)], {"no_helmet", "no_vest"})
        self.assertEqual(observations, {(1, "no_vest"): 0.7, (None, "no_helmet"): 0.6})


if __name__ == "__main__":
    unittest.main()
