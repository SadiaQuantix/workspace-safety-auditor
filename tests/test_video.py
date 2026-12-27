
import csv

import pytest

from src.detection import process_video as video


def test_process_video_raises_when_input_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="Video not found"):
        video.process_video(str(tmp_path / "missing.mp4"))


def test_process_video_raises_when_model_missing(
    tmp_path, monkeypatch
):
    input_video = tmp_path / "sample.mp4"
    input_video.write_bytes(b"fake-video")

    monkeypatch.setattr(
        video, "MODEL_PATH", tmp_path / "missing.pt"
    )

    with pytest.raises(FileNotFoundError, match="Trained model"):
        video.process_video(str(input_video))


def test_process_video_rejects_invalid_video_properties(
    tmp_path, monkeypatch
):
    input_video = tmp_path / "sample.mp4"
    input_video.write_bytes(b"fake-video")

    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"fake-model")

    monkeypatch.setattr(video, "MODEL_PATH", model_path)
    monkeypatch.setattr(video, "YOLO", lambda path: None)
    monkeypatch.setattr(video, "OUTPUT_DIR", tmp_path / "output")

    class FakeCapture:
        def __init__(self, path):
            pass

        def isOpened(self):
            return True

        def get(self, prop):
            return 0

        def release(self):
            self.released = True

    monkeypatch.setattr(video.cv2, "VideoCapture", FakeCapture)

    with pytest.raises(ValueError, match="Invalid video properties"):
        video.process_video(str(input_video))


def test_process_video_releases_capture_when_writer_fails(
    tmp_path, monkeypatch
):
    input_video = tmp_path / "sample.mp4"
    input_video.write_bytes(b"fake-video")

    model_path = tmp_path / "best.pt"
    model_path.write_bytes(b"fake-model")

    monkeypatch.setattr(video, "MODEL_PATH", model_path)
    monkeypatch.setattr(video, "YOLO", lambda path: None)
    monkeypatch.setattr(video, "OUTPUT_DIR", tmp_path / "output")

    capture_state = {"released": False}

    class FakeCapture:
        def __init__(self, path):
            pass

        def isOpened(self):
            return True

        def get(self, prop):
            if prop == video.cv2.CAP_PROP_FPS:
                return 25
            if prop == video.cv2.CAP_PROP_FRAME_WIDTH:
                return 640
            if prop == video.cv2.CAP_PROP_FRAME_HEIGHT:
                return 480
            if prop == video.cv2.CAP_PROP_FRAME_COUNT:
                return 10
            return 0

        def release(self):
            capture_state["released"] = True

    class FakeWriter:
        def isOpened(self):
            return False

    monkeypatch.setattr(video.cv2, "VideoCapture", FakeCapture)
    monkeypatch.setattr(video.cv2, "VideoWriter", lambda *args: FakeWriter())
    monkeypatch.setattr(
        video.cv2, "VideoWriter_fourcc", lambda *args: 0
    )

    with pytest.raises(RuntimeError, match="Could not create output video"):
        video.process_video(str(input_video))

    assert capture_state["released"] is True


def test_violation_class_configuration():
    assert video.VIOLATION_CLASSES == {
        "no_helmet",
        "no_goggle",
        "no_gloves",
        "no_boots",
        "no_vest",
    }

    assert video.CONFIDENCE_THRESHOLD == 0.50
