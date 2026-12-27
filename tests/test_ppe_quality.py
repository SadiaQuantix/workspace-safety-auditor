import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from detection.quality_metrics import box_iou, evaluate_thresholds, yolo_box
from detection.threshold_profile import keep_prediction, load_candidate_thresholds, prediction_floor


class QualityTests(unittest.TestCase):
    def test_box_conversion_and_iou(self):
        box = yolo_box(0.5, 0.5, 0.4, 0.2)
        self.assertAlmostEqual(box_iou(box, box), 1)
        self.assertEqual(box_iou(box, (0, 0, 0.1, 0.1)), 0)

    def test_matching_is_one_to_one_and_class_aware(self):
        box = (0, 0, 1, 1)
        samples = [([("helmet", box)], [("helmet", 0.9, box), ("helmet", 0.8, box),
                                          ("vest", 0.7, box)])]
        scores = evaluate_thresholds(samples, thresholds=(0.5, 0.85))
        self.assertEqual(scores["0.5"]["helmet"]["tp"], 1)
        self.assertEqual(scores["0.5"]["helmet"]["fp"], 1)
        self.assertEqual(scores["0.5"]["vest"]["fp"], 1)
        self.assertEqual(scores["0.85"]["helmet"]["fp"], 0)

    def test_missing_prediction_counts_as_false_negative(self):
        scores = evaluate_thresholds([([("no_helmet", (0, 0, 1, 1))], [])], thresholds=(0.5,))
        self.assertEqual(scores["0.5"]["no_helmet"]["fn"], 1)
        self.assertEqual(scores["0.5"]["no_helmet"]["recall"], 0)

    def test_profile_model_match_and_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            model = Path(directory) / "model.pt"
            path.write_text(json.dumps({"model": str(model), "candidate_thresholds": {
                "no_helmet": 0.2, "helmet": 0.4}}), encoding="utf-8")
            profile = load_candidate_thresholds(path, model)
            self.assertEqual(profile, {"no_helmet": 0.2})
            self.assertEqual(prediction_floor(0.5, profile), 0.2)
            self.assertTrue(keep_prediction("no_helmet", 0.25, 0.5, profile))
            self.assertFalse(keep_prediction("helmet", 0.25, 0.5, profile))
            with self.assertRaises(ValueError):
                load_candidate_thresholds(path, model.with_name("other.pt"))

    def test_invalid_profile_threshold(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text(json.dumps({"model": directory, "candidate_thresholds": {"no_vest": 0}}))
            with self.assertRaises(ValueError):
                load_candidate_thresholds(path, directory)


if __name__ == "__main__":
    unittest.main()
