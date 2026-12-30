"""Tests for the local RTSP-to-PPE dashboard adapter."""
import sys
import types
import unittest
from unittest.mock import patch

import numpy as np

from monitoring.local_rtsp_monitor import LocalRTSPMonitor


class _Frame:
    def __init__(self, array):
        self.array = array

    @classmethod
    def from_ndarray(cls, array, format):
        return cls(array)

    def to_ndarray(self, format):
        return self.array


class LocalRTSPMonitorTests(unittest.TestCase):
    @patch("monitoring.rtsp_relay.RTSPFrameSource")
    @patch("monitoring.live_camera.LivePPEProcessor")
    def test_frame_flows_through_existing_detector(self, processor_cls, source_cls):
        source = source_cls.return_value
        source.read.return_value = np.zeros((12, 16, 3), dtype=np.uint8)
        source.snapshot.return_value = {"connected": True, "frames_read": 1}
        processor = processor_cls.return_value
        processor.recv.side_effect = lambda frame: frame
        processor.drain_events.return_value = []
        processor.snapshot.return_value = {"processed_frames": 1}

        fake_av = types.SimpleNamespace(VideoFrame=_Frame)
        with patch.dict(sys.modules, {"av": fake_av}):
            monitor = LocalRTSPMonitor(
                "rtsp://camera.local:554/channel1",
                model_path="model.pt",
                project_root=".",
                evidence_dir="evidence",
            )
            frame, events, source_status, detector_status = monitor.next_frame()

        self.assertEqual(frame.shape, (12, 16, 3))
        self.assertEqual(events, [])
        self.assertTrue(source_status["connected"])
        self.assertEqual(detector_status["processed_frames"], 1)
        processor.recv.assert_called_once()
        monitor.close()
        source.close.assert_called_once()

    @patch("monitoring.rtsp_relay.RTSPFrameSource")
    @patch("monitoring.live_camera.LivePPEProcessor")
    def test_disconnected_source_reports_status_without_inference(self, processor_cls, source_cls):
        source = source_cls.return_value
        source.read.return_value = None
        source.snapshot.return_value = {"connected": False, "error": "FrameReadFailed"}
        processor_cls.return_value.snapshot.return_value = {"processed_frames": 0}
        monitor = LocalRTSPMonitor(
            "rtsp://camera.local:554/channel1",
            model_path="model.pt",
            project_root=".",
            evidence_dir="evidence",
        )
        frame, events, status, detector = monitor.next_frame()
        self.assertIsNone(frame)
        self.assertEqual(events, [])
        self.assertFalse(status["connected"])
        processor_cls.return_value.recv.assert_not_called()
        monitor.close()

    def test_invalid_url_is_rejected_before_opening_camera(self):
        with patch("monitoring.rtsp_relay.RTSPFrameSource") as source_cls:
            with self.assertRaises(ValueError):
                LocalRTSPMonitor(
                    "https://example.com/stream",
                    model_path="model.pt",
                    project_root=".",
                    evidence_dir="evidence",
                )
            source_cls.assert_not_called()


if __name__ == "__main__":
    unittest.main()
