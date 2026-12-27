import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from detection.field_dataset import inspect_field_dataset


class FieldDatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.images = Path(self.temp.name) / "images"
        self.labels = Path(self.temp.name) / "labels"
        self.images.mkdir()
        self.labels.mkdir()

    def inspect(self):
        return inspect_field_dataset(self.images, self.labels, {0: "helmet"})

    def test_paired_labels_and_empty_negative(self):
        for stem, label in (("a", "0 0.5 0.5 0.2 0.3"), ("b", "")):
            (self.images / f"{stem}.jpg").touch()
            (self.labels / f"{stem}.txt").write_text(label)
        result = self.inspect()
        self.assertTrue(result["ready"])
        self.assertEqual(result["paired"], 2)
        self.assertEqual(result["class_boxes"], {"helmet": 1})

    def test_missing_and_invalid_labels(self):
        (self.images / "a.jpg").touch()
        (self.images / "b.jpg").touch()
        (self.labels / "b.txt").write_text("9 0.5 0.5 0.1 0.1")
        result = self.inspect()
        self.assertFalse(result["ready"])
        self.assertEqual(len(result["errors"]), 2)

    def test_duplicate_stem(self):
        (self.images / "a.jpg").touch()
        (self.images / "a.png").touch()
        (self.labels / "a.txt").write_text("0 0.5 0.5 0.2 0.2")
        self.assertFalse(self.inspect()["ready"])
