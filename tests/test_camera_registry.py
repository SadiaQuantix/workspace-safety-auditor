import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.camera_registry import list_cameras, save_camera


class CameraRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "cameras.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_default_and_add(self):
        self.assertEqual(list_cameras(self.path)[0]["id"], "browser-webcam")
        camera_id = save_camera(self.path, "Workshop", "device-1")
        cameras = list_cameras(self.path)
        self.assertEqual(len(cameras), 2)
        self.assertEqual(cameras[1]["id"], camera_id)
        self.assertEqual(cameras[1]["device_id"], "device-1")

    def test_edit_without_deleting_other_cameras(self):
        save_camera(self.path, "Gate", camera_id="browser-webcam", active=False)
        self.assertEqual(list_cameras(self.path)[0]["name"], "Gate")
        self.assertFalse(list_cameras(self.path)[0]["active"])

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            save_camera(self.path, " ")
        with self.assertRaises(KeyError):
            save_camera(self.path, "Missing", camera_id="missing")
        self.assertFalse(self.path.exists())

    def test_profile_settings_persist_and_survive_rename(self):
        camera_id = save_camera(self.path, "Workshop", "device-1", location="Floor 2",
                                confidence=0.55, image_size=512, frame_stride=3)
        save_camera(self.path, "Workshop East", "device-1", camera_id=camera_id)
        profile = next(c for c in list_cameras(self.path) if c["id"] == camera_id)
        self.assertEqual(profile["location"], "Floor 2")
        self.assertEqual(profile["confidence"], 0.55)
        self.assertEqual(profile["image_size"], 512)
        self.assertEqual(profile["frame_stride"], 3)
        self.assertTrue(profile["created_at"] and profile["updated_at"])

    def test_duplicate_name_and_device_rejected(self):
        save_camera(self.path, "Workshop", "device-1")
        with self.assertRaises(ValueError):
            save_camera(self.path, " workshop ")
        with self.assertRaises(ValueError):
            save_camera(self.path, "Other", "device-1")
        self.assertEqual(len(list_cameras(self.path)), 2)

    def test_inactive_device_can_be_reassigned(self):
        camera_id = save_camera(self.path, "Workshop", "device-1")
        save_camera(self.path, "Workshop", "device-1", camera_id, active=False)
        save_camera(self.path, "New location", "device-1")
        with self.assertRaises(ValueError):
            save_camera(self.path, "Workshop", "device-1", camera_id, active=True)

    def test_invalid_settings_leave_registry_unchanged(self):
        save_camera(self.path, "Workshop")
        original = self.path.read_bytes()
        for settings in ({"confidence": 0}, {"image_size": 100}, {"frame_stride": 0}):
            with self.assertRaises(ValueError):
                save_camera(self.path, "Other", **settings)
        self.assertEqual(self.path.read_bytes(), original)

    def test_legacy_profiles_get_defaults(self):
        self.path.write_text('[{"id":"old","name":"Old camera","active":true}]', encoding="utf-8")
        profile = list_cameras(self.path)[0]
        self.assertEqual(profile["image_size"], 640)
        self.assertEqual(profile["frame_stride"], 2)
        self.assertEqual(profile["location"], "")

    def test_invalid_registry_is_not_overwritten(self):
        self.path.write_text('{"broken":true}', encoding="utf-8")
        with self.assertRaises(ValueError):
            save_camera(self.path, "Workshop")
        self.assertEqual(self.path.read_text(encoding="utf-8"), '{"broken":true}')


if __name__ == "__main__":
    unittest.main()
