import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reporting.analytics import event_day, summarize_events


class AnalyticsTests(unittest.TestCase):
    def test_utc_day(self):
        self.assertEqual(event_day("2026-12-25T23:30:00-02:00"), "2026-12-26")

    def test_invalid_date(self):
        self.assertIsNone(event_day(None))
        self.assertIsNone(event_day("not a date"))

    def test_summary_preserves_review_distinction(self):
        summary = summarize_events([
            {"violation_type": "no_helmet", "status": "confirmed", "processed_at": "2026-12-25"},
            {"violation_type": "no_helmet", "status": "UNVERIFIED", "processed_at": "2026-12-25"},
            {"violation_type": "no_vest", "status": "FALSE_POSITIVE"},
        ])
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["categories"]["no_helmet"], 2)
        self.assertEqual(summary["statuses"]["CONFIRMED"], 1)
        self.assertEqual(summary["days"], {"2026-12-25": 2})

    def test_empty(self):
        self.assertEqual(summarize_events([])["total"], 0)

    def test_review_coverage_and_sources(self):
        summary = summarize_events([
            {"status": "CONFIRMED", "source_type": "live_camera"},
            {"status": "FALSE_POSITIVE", "source_type": "video"},
            {"status": "UNVERIFIED", "source_type": "video"},
        ])
        self.assertEqual(summary["reviewed"], 2)
        self.assertAlmostEqual(summary["review_coverage"], 2 / 3)
        self.assertEqual(summary["sources"], {"live_camera": 1, "video": 2})


if __name__ == "__main__":
    unittest.main()
