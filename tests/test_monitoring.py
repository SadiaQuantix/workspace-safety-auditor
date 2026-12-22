
from pathlib import Path

import pandas as pd
import pytest

from src.monitoring import log_violations as monitor


def setup_monitoring_files(tmp_path, monkeypatch):
    results_dir = tmp_path / "batch_evaluation"
    annotated_dir = results_dir / "annotated"
    violations_dir = tmp_path / "violations"

    annotated_dir.mkdir(parents=True)
    violations_dir.mkdir(parents=True)

    results_file = results_dir / "detection_results.csv"

    df = pd.DataFrame([
        {"image": "image1.jpg", "class_name": "no_helmet", "confidence": 0.90},
        {"image": "image2.jpg", "class_name": "no_gloves", "confidence": 0.70},
        {"image": "image3.jpg", "class_name": "no_boots", "confidence": 0.40},
        {"image": "image4.jpg", "class_name": "person", "confidence": 0.95},
        {"image": "missing.jpg", "class_name": "no_vest", "confidence": 0.80},
    ])

    df.to_csv(results_file, index=False)

    (annotated_dir / "image1.jpg").write_bytes(b"test-image-1")
    (annotated_dir / "image2.jpg").write_bytes(b"test-image-2")

    monkeypatch.setattr(monitor, "RESULTS_FILE", results_file)
    monkeypatch.setattr(monitor, "ANNOTATED_DIR", annotated_dir)
    monkeypatch.setattr(monitor, "VIOLATIONS_DIR", violations_dir)
    monkeypatch.setattr(
        monitor, "EVIDENCE_DIR", violations_dir / "evidence"
    )
    monkeypatch.setattr(
        monitor, "EVENTS_FILE",
        violations_dir / "violation_events.csv"
    )

    return violations_dir


def test_main_creates_only_valid_violation_events(tmp_path, monkeypatch):
    violations_dir = setup_monitoring_files(tmp_path, monkeypatch)

    monitor.main()

    events_file = violations_dir / "violation_events.csv"
    evidence_dir = violations_dir / "evidence"

    assert events_file.exists()

    events = pd.read_csv(events_file)

    assert len(events) == 2
    assert set(events["violation_type"]) == {
        "no_helmet",
        "no_gloves",
    }
    assert set(events["status"]) == {"UNVERIFIED"}
    assert events["event_id"].tolist() == ["EVT-0001", "EVT-0002"]

    assert len(list(evidence_dir.iterdir())) == 2


def test_main_creates_empty_report_when_no_valid_violations(
    tmp_path, monkeypatch
):
    violations_dir = setup_monitoring_files(tmp_path, monkeypatch)

    results_file = monitor.RESULTS_FILE

    pd.DataFrame([
        {
            "image": "image1.jpg",
            "class_name": "no_helmet",
            "confidence": 0.30,
        }
    ]).to_csv(results_file, index=False)

    monitor.main()

    events = pd.read_csv(monitor.EVENTS_FILE)

    assert events.empty


def test_main_raises_when_results_file_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(
        monitor, "RESULTS_FILE", tmp_path / "missing.csv"
    )

    with pytest.raises(FileNotFoundError):
        monitor.main()


def test_main_raises_when_annotated_directory_missing(
    tmp_path, monkeypatch
):
    results_file = tmp_path / "results.csv"
    pd.DataFrame([
        {
            "image": "image.jpg",
            "class_name": "no_helmet",
            "confidence": 0.90,
        }
    ]).to_csv(results_file, index=False)

    monkeypatch.setattr(monitor, "RESULTS_FILE", results_file)
    monkeypatch.setattr(
        monitor, "ANNOTATED_DIR", tmp_path / "missing"
    )

    with pytest.raises(FileNotFoundError):
        monitor.main()
