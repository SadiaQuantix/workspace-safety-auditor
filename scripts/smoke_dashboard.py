"""Smoke-test all dashboard pages in an isolated, cloud-disabled AppTest session."""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TABS = (
    "📊 Dashboard", "🖼️ Image Detection", "🎥 Video Analysis",
    "📷 Laptop Webcam", "📡 CCTV", "🔍 Evidence Review",
    "👷 Worker Registry", "🚨 Alert Center", "📈 Reports",
)


def _make_smoke_model(root: Path) -> Path:
    """Create a marker file; the smoke test intentionally never runs inference."""
    target = root / "outputs/runs/ppe_yolo11n_full/weights/best.pt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"SMOKE TEST ONLY - YOLO inference must not run.")
    return target


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.parse_args()
    from streamlit.testing.v1 import AppTest
    import streamlit_webrtc

    with tempfile.TemporaryDirectory(prefix="wsa-dashboard-smoke-") as folder:
        root = Path(folder)
        shutil.copytree(
            ROOT / "src", root / "src",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        _make_smoke_model(root)
        sys.path.insert(0, str(root / "src"))
        try:
            from storage import supabase_store, user_auth
            from storage import camera_registry_store, camera_live_store
            import ultralytics
            diagnostic = {
                "url_configured": False, "key_configured": False,
                "connection_ok": False, "event_count": 0,
                "project_host": "local smoke test", "bucket": "none",
                "error": None,
            }
            stopped_stream = SimpleNamespace(
                video_processor=None,
                state=SimpleNamespace(playing=False),
            )
            with (
                patch.object(user_auth, "auth_gate", return_value="smoke-test-user"),
                patch.object(ultralytics, "YOLO", side_effect=AssertionError("Inference is outside the dashboard-render smoke test.")),
                patch.object(user_auth, "is_configured", return_value=False),
                patch.object(camera_registry_store, "list_cameras", return_value=[]),
                patch.object(camera_live_store, "list_live_cameras", return_value=[]),
                patch.object(supabase_store, "is_configured", return_value=False),
                patch.object(supabase_store, "test_connection", return_value=diagnostic),
                patch.object(streamlit_webrtc, "webrtc_streamer", return_value=stopped_stream),
            ):
                app = AppTest.from_file(
                    str(root / "src/dashboard/app.py"),
                    default_timeout=60,
                )
                for label in TABS:
                    app.session_state["workspace_tabs"] = label
                    app.run()
                    if app.exception:
                        raise RuntimeError(f"{label}: {app.exception}")
                    print(f"Rendered: {label}", flush=True)
        finally:
            if str(root / "src") in sys.path:
                sys.path.remove(str(root / "src"))


if __name__ == "__main__":
    main()
