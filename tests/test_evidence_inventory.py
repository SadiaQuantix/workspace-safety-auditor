import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.evidence_inventory import evidence_inventory


class EvidenceInventoryTests(unittest.TestCase):
    def test_local_missing_and_shared_references(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "evidence.jpg").write_bytes(b"sample")
            rows = [{"event_id": "A", "evidence_path": "evidence.jpg"},
                    {"event_id": "B", "evidence_path": "evidence.jpg"},
                    {"event_id": "C", "evidence_path": "cloud/image.jpg"},
                    {"event_id": "D", "evidence_path": None},
                    {"event_id": "E", "evidence_path": float("nan")}]
            inventory = evidence_inventory(rows, root)
            self.assertEqual([r["state"] for r in inventory],
                             ["LOCAL_AVAILABLE", "LOCAL_AVAILABLE", "NOT_LOCAL", "NO_REFERENCE", "NO_REFERENCE"])
            self.assertEqual(inventory[0]["reference_count"], 2)
            self.assertTrue((root / "evidence.jpg").exists())


if __name__ == "__main__":
    unittest.main()
