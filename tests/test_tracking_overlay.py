import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.tracking_overlay import TRACK_COLUMNS, person_boxes, track_rows


class Scalar:
    def __init__(self, value):
        self.value = value

    def item(self):
        return self.value


class Box:
    def __init__(self, label, coordinates):
        self.cls = [Scalar(label)]
        self.xyxy = [Coordinates(coordinates)]


class Coordinates(list):
    def tolist(self):
        return list(self)


class Result:
    boxes = [Box(0, (1, 2, 10, 20)), Box(1, (3, 4, 8, 9))]


class TrackingOverlayTests(unittest.TestCase):
    def test_extracts_only_people(self):
        self.assertEqual(person_boxes(Result(), {0: "Person", 1: "helmet"}), [(1., 2., 10., 20.)])

    def test_empty_result(self):
        result = Result()
        result.boxes = None
        self.assertEqual(person_boxes(result, {}), [])

    def test_csv_row_matches_header(self):
        rows = list(track_rows([{"track_id": 4, "box": (1, 2, 10, 20), "observations": 3}], 8, 1.25))
        self.assertEqual(len(rows[0]), len(TRACK_COLUMNS))
        self.assertEqual(rows[0], (8, 1.25, 4, 1, 2, 10, 20, 3))


if __name__ == "__main__":
    unittest.main()
