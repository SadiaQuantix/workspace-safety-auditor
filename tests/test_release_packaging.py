from __future__ import annotations

from pathlib import Path

import pytest

from scripts.package_release import _model_path


def test_release_model_prefers_canonical_training_output(tmp_path: Path):
    canonical = tmp_path / "outputs/runs/ppe_yolo11n_full/weights/best.pt"
    fallback = tmp_path / "models/best.pt"
    canonical.parent.mkdir(parents=True)
    fallback.parent.mkdir(parents=True)
    canonical.write_bytes(b"x" * 1_000_001)
    fallback.write_bytes(b"y" * 1_000_001)

    assert _model_path(tmp_path) == canonical


def test_release_model_uses_models_fallback(tmp_path: Path):
    fallback = tmp_path / "models/best.pt"
    fallback.parent.mkdir(parents=True)
    fallback.write_bytes(b"x" * 1_000_001)

    assert _model_path(tmp_path) == fallback


def test_release_model_rejects_missing_or_small_model(tmp_path: Path):
    fallback = tmp_path / "models/best.pt"
    fallback.parent.mkdir(parents=True)
    fallback.write_bytes(b"small")

    with pytest.raises(FileNotFoundError, match="Trained PPE model"):
        _model_path(tmp_path)
