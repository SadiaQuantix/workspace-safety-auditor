
import csv

from src.monitoring import webcam_monitor as webcam


def test_initialize_csv_creates_required_files(tmp_path, monkeypatch):
    output_dir = tmp_path / "webcam_monitoring"

    monkeypatch.setattr(webcam, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(
        webcam, "EVIDENCE_DIR", output_dir / "evidence"
    )
    monkeypatch.setattr(
        webcam, "CSV_PATH", output_dir / "webcam_violations.csv"
    )

    webcam.initialize_csv()

    assert output_dir.exists()
    assert (output_dir / "evidence").exists()
    assert webcam.CSV_PATH.exists()

    with webcam.CSV_PATH.open(
        newline="", encoding="utf-8"
    ) as file:
        rows = list(csv.reader(file))

    assert rows[0] == [
        "event_id",
        "timestamp",
        "violation_type",
        "confidence",
        "evidence_image",
        "review_status",
    ]


def test_initialize_csv_does_not_duplicate_header(
    tmp_path, monkeypatch
):
    output_dir = tmp_path / "webcam_monitoring"
    output_dir.mkdir()

    csv_path = output_dir / "webcam_violations.csv"
    csv_path.write_text("existing,data\n", encoding="utf-8")

    monkeypatch.setattr(webcam, "OUTPUT_DIR", output_dir)
    monkeypatch.setattr(
        webcam, "EVIDENCE_DIR", output_dir / "evidence"
    )
    monkeypatch.setattr(webcam, "CSV_PATH", csv_path)

    webcam.initialize_csv()

    assert csv_path.read_text(encoding="utf-8") == "existing,data\n"


def test_log_violation_saves_evidence_and_event(
    tmp_path, monkeypatch
):
    output_dir = tmp_path / "webcam_monitoring"
    evidence_dir = output_dir / "evidence"
    output_dir.mkdir()
    evidence_dir.mkdir()

    monkeypatch.setattr(webcam, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(webcam, "EVIDENCE_DIR", evidence_dir)

    saved_images = []

    def fake_imwrite(path, frame):
        saved_images.append(path)
        return True

    monkeypatch.setattr(webcam.cv2, "imwrite", fake_imwrite)

    rows = []

    class FakeWriter:
        def writerow(self, row):
            rows.append(row)

    result = webcam.log_violation(
        FakeWriter(),
        frame="fake-frame",
        class_name="no_helmet",
        confidence=0.87654,
        frame_number=10,
        event_number=1,
    )

    assert result is True
    assert len(saved_images) == 1
    assert len(rows) == 1

    assert rows[0][0] == "WEB-0001"
    assert rows[0][2] == "no_helmet"
    assert rows[0][3] == 0.8765
    assert rows[0][5] == "UNVERIFIED"


def test_log_violation_returns_false_when_image_save_fails(
    tmp_path, monkeypatch
):
    evidence_dir = tmp_path / "evidence"
    evidence_dir.mkdir()

    monkeypatch.setattr(webcam, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(webcam, "EVIDENCE_DIR", evidence_dir)
    monkeypatch.setattr(
        webcam.cv2, "imwrite", lambda path, frame: False
    )

    rows = []

    class FakeWriter:
        def writerow(self, row):
            rows.append(row)

    result = webcam.log_violation(
        FakeWriter(),
        frame="fake-frame",
        class_name="no_vest",
        confidence=0.90,
        frame_number=5,
        event_number=2,
    )

    assert result is False
    assert rows == []
