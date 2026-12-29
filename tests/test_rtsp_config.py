import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.rtsp_config import parse_rtsp_source


class RTSPConfigTests(unittest.TestCase):
    def test_accepts_plain_rtsp_and_uses_default_port(self):
        source = parse_rtsp_source("rtsp://192.168.1.20/stream1")
        self.assertEqual(source.scheme, "rtsp")
        self.assertEqual(source.host, "192.168.1.20")
        self.assertEqual(source.port, 554)
        self.assertEqual(source.redacted_url, "rtsp://192.168.1.20/stream1")

    def test_accepts_rtsps_custom_port_and_credentials(self):
        source = parse_rtsp_source("rtsps://operator:secret@camera.local:8554/live/ch0")
        self.assertEqual(source.username, "operator")
        self.assertEqual(source.password, "secret")
        self.assertEqual(source.port, 8554)
        self.assertNotIn("operator", repr(source))
        self.assertNotIn("secret", repr(source))
        self.assertNotIn("secret", source.redacted_url)
        self.assertEqual(source.redacted_url, "rtsps://camera.local:8554/live/ch0")

    def test_query_credentials_are_not_in_display_url(self):
        source = parse_rtsp_source("rtsp://camera.local/live?token=private")
        self.assertNotIn("private", source.redacted_url)

    def test_rejects_non_rtsp_schemes(self):
        for value in ("http://camera.local/stream", "file:///tmp/video", "ftp://camera.local/a"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_rtsp_source(value)

    def test_rejects_malformed_or_unsafe_values(self):
        values = ("", "rtsp://", "rtsp:///stream", "rtsp://camera.local",
                  "rtsp://camera.local/stream#fragment", "rtsp://camera.local:99999/live",
                  "rtsp://camera.local/live" + chr(10))
        for value in values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_rtsp_source(value)

    def test_error_never_echoes_supplied_credentials(self):
        value = "rtsp://alice:supersecret@/broken"
        with self.assertRaises(ValueError) as caught:
            parse_rtsp_source(value)
        self.assertNotIn("alice", str(caught.exception))
        self.assertNotIn("supersecret", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
