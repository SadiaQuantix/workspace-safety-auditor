import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.operations_log import recent_errors, record_error


class OperationsLogTests(unittest.TestCase):
    def test_throttles_and_bounds_log(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "errors.csv"
            now = datetime(2026, 12, 27, tzinfo=timezone.utc)
            self.assertTrue(record_error(path, "camera:a", "ValueError", now, max_rows=2))
            self.assertFalse(record_error(path, "camera:a", "ValueError", now + timedelta(seconds=5), max_rows=2))
            record_error(path, "camera:b", "OSError", now, max_rows=2)
            record_error(path, "camera:c", "RuntimeError", now, max_rows=2)
            rows = recent_errors(path)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["component"], "camera:c")
            self.assertEqual(set(rows[0]), {"occurred_at", "component", "error_type"})


if __name__ == "__main__":
    unittest.main()
