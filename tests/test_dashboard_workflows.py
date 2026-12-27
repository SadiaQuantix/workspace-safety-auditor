"""Exercise dashboard pages with synthetic data and no cloud connection."""

import ast
import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


class DashboardWorkflowTests(unittest.TestCase):
    def test_navigation_defers_unselected_pages(self):
        source = (ROOT / "src/dashboard/app.py").read_text(encoding="utf-8-sig")
        main = source[source.index('st.title("🦺 Workspace Safety Auditor")'):]
        setup = """
import streamlit as st
sync_queue_panel = lambda: None
dashboard_page = lambda: st.write("Dashboard rendered")
image_detection_page = lambda: st.write("Image rendered")
video_analysis_page = lambda: st.write("Video rendered")
live_monitoring_page = lambda: st.write("Live rendered")
evidence_review_page = lambda: st.write("Review rendered")
worker_registry_page = lambda: st.write("Workers rendered")
alert_center_page = lambda: st.write("Alerts rendered")
reports_page = lambda: st.write("Reports rendered")
"""
        app = AppTest.from_string(setup + main).run(timeout=30)
        self.assertEqual(len(app.exception), 0, str(app.exception))
        values = [element.value for element in app.markdown]
        self.assertIn("Dashboard rendered", values)
        self.assertNotIn("Live rendered", values)
        app.session_state["camera_sample_keep_alive"] = True
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0, str(app.exception))
        self.assertIn("Live rendered", [element.value for element in app.markdown])

    def test_review_registry_dashboard_and_reports_render(self):
        source = (ROOT / "src/dashboard/app.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        names = {"dashboard_page", "evidence_review_page", "worker_registry_page", "reports_page"}
        pages = "\n\n".join(ast.get_source_segment(source, node) for node in tree.body
                              if isinstance(node, ast.FunctionDef) and node.name in names)
        with tempfile.TemporaryDirectory() as folder:
            setup = f"""
import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, {str(ROOT / 'src')!r})
import pandas as pd
import plotly.express as px
import streamlit as st
from reporting.analytics import event_day, summarize_events
from monitoring.evidence_inventory import evidence_inventory
from workers.worker_registry import list_workers, save_worker, set_worker_active
ROOT = Path({folder!r})
REVIEW_HISTORY_FILE = ROOT / "review.csv"
STATUSES = ["UNVERIFIED", "CONFIRMED", "FALSE_POSITIVE"]
supabase_store = SimpleNamespace(is_configured=lambda: False)
supabase_diagnostics = lambda: None
sync_queue_panel = lambda: None
recent_errors = lambda *args: []
OPERATIONS_LOG = ROOT / "errors.csv"
action_history = lambda *args: []
_show_event_evidence = lambda event: st.caption("Sample evidence")
def load_events():
    return pd.DataFrame([{{"event_id": "sample", "processed_at": "2026-12-25T10:00:00Z",
        "source_image": "sample", "violation_type": "no_helmet", "confidence": 0.6,
        "evidence_path": "", "status": "UNVERIFIED", "source_type": "image"}}])
"""
            app = AppTest.from_string(setup + "\n" + pages + """
dashboard_page()
evidence_review_page()
worker_registry_page()
reports_page()
""").run(timeout=30)
            self.assertEqual(len(app.exception), 0, str(app.exception))
            queue = next(widget for widget in app.selectbox if widget.label == "Review queue")
            queue.select("All").run(timeout=30)
            self.assertEqual(len(app.exception), 0, str(app.exception))


if __name__ == "__main__":
    unittest.main()
