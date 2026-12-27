"""Smoke-test dashboard pages in a temporary local copy with cloud calls disabled."""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TABS = ("📊 Dashboard", "🖼️ Image Detection", "🎥 Video Analysis", "📹 Live Monitoring",
        "🔍 Evidence Review", "👷 Worker Registry", "🚨 Alert Center", "📈 Reports")


def main():
    parser = argparse.ArgumentParser()
    parser.parse_args()
    from streamlit.testing.v1 import AppTest
    import streamlit_webrtc

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree(ROOT / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (root / "models").mkdir()
        shutil.copy2(ROOT / "models/best.pt", root / "models/best.pt")
        sys.path.insert(0, str(root / "src"))
        from storage import supabase_store
        diagnostic = {"url_configured": False, "key_configured": False, "connection_ok": False,
                      "event_count": 0, "project_host": "local smoke test", "bucket": "none", "error": None}
        # AppTest has no browser media session. Exercise the page with a stopped stream.
        stopped_stream = SimpleNamespace(video_processor=None, state=SimpleNamespace(playing=False))
        with patch.object(streamlit_webrtc, "webrtc_streamer", return_value=stopped_stream), patch.object(supabase_store, "is_configured", return_value=False), patch.object(
            supabase_store, "test_connection", return_value=diagnostic
        ):
            app = AppTest.from_file(str(root / "src/dashboard/app.py"), default_timeout=40)
            for label in TABS:
                app.session_state["workspace_tabs"] = label
                app.run()
                if app.exception:
                    raise RuntimeError(f"{label}: {app.exception}")
                print(f"Rendered: {label}", flush=True)


if __name__ == "__main__":
    main()
