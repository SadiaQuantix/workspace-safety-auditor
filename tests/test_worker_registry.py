import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from workers.worker_registry import list_workers, save_worker, set_worker_active


class WorkerRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "workers.csv"

    def tearDown(self):
        self.temp.cleanup()

    def test_create_update_and_deactivate(self):
        self.assertEqual(list_workers(self.path), [])
        save_worker(self.path, "ab12", "Example Worker", "Site")
        save_worker(self.path, "AB12", "Updated Worker", "Operations")
        set_worker_active(self.path, "AB12", False)
        workers = list_workers(self.path)
        self.assertEqual(len(workers), 1)
        self.assertEqual(workers[0]["full_name"], "Updated Worker")
        self.assertFalse(workers[0]["active"])

    def test_invalid_id_does_not_create_file(self):
        with self.assertRaises(ValueError):
            save_worker(self.path, "../", "Example")
        self.assertFalse(self.path.exists())

    def test_unknown_worker(self):
        with self.assertRaises(KeyError):
            set_worker_active(self.path, "AB12", True)

    def test_parallel_registrations_keep_all_workers(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda i: save_worker(self.path, f"EMP{i:03}", f"Worker {i}"), range(12)))
        self.assertEqual(len(list_workers(self.path)), 12)


if __name__ == "__main__":
    unittest.main()
