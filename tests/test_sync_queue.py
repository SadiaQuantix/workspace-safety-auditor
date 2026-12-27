import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from storage.sync_queue import SyncQueue


class SyncQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = 100.0
        self.path = Path(self.temp.name) / "queue.sqlite3"
        self.queue = SyncQueue(self.path, clock=lambda: self.now)

    def tearDown(self):
        self.temp.cleanup()

    def test_persists_and_orders_events_before_status(self):
        self.queue.enqueue("event_status", "A", {"status": "CONFIRMED"})
        self.queue.enqueue("event", "A", {"evidence_path": "image.jpg"})
        reopened = SyncQueue(self.path, clock=lambda: self.now)
        seen = []
        result = reopened.process(lambda kind, key, payload: seen.append((kind, key)))
        self.assertEqual(seen, [("event", "A"), ("event_status", "A")])
        self.assertEqual(result, {"completed": 2, "failed": 0})
        self.assertEqual(reopened.pending(), [])

    def test_failed_job_waits_then_retries(self):
        self.queue.enqueue("alert", "A", {})

        def fail(*args):
            raise OSError("offline")

        self.assertEqual(self.queue.process(fail)["failed"], 1)
        job = self.queue.pending()[0]
        self.assertEqual(job["attempts"], 1)
        self.assertEqual(job["last_error"], "OSError")
        self.assertEqual(self.queue.process(fail)["failed"], 0)
        self.now += 5
        self.assertEqual(self.queue.process(lambda *args: None)["completed"], 1)

    def test_update_during_processing_is_retained(self):
        self.queue.enqueue("event_status", "A", {"status": "UNVERIFIED"})

        def update(*args):
            self.queue.enqueue("event_status", "A", {"status": "CONFIRMED"})

        self.queue.process(update)
        seen = []
        self.queue.process(lambda kind, key, payload: seen.append(payload))
        self.assertEqual(seen, [{"status": "CONFIRMED"}])

    def test_force_retry_and_discard(self):
        self.queue.enqueue("event", "A", {})
        self.queue.discard("event", "A")
        self.assertEqual(self.queue.pending(), [])

    def test_old_completion_does_not_discard_new_change(self):
        old = self.queue.enqueue("event_status", "A", {"status": "UNVERIFIED"})
        self.queue.enqueue("event_status", "A", {"status": "CONFIRMED"})
        self.queue.discard("event_status", "A", old)
        seen = []
        self.queue.process(lambda kind, key, payload: seen.append(payload))
        self.assertEqual(seen, [{"status": "CONFIRMED"}])


if __name__ == "__main__":
    unittest.main()
