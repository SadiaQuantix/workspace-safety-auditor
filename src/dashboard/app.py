from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
import csv
import json
import uuid
import sys
import shutil
import os

import cv2
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from PIL import Image
from ultralytics import YOLO

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from workers.worker_registry import list_workers, save_worker, set_worker_active
from reporting.analytics import event_day, summarize_events
from detection.threshold_profile import load_candidate_thresholds
from monitoring.alert_audio import alert_tone
from monitoring.camera_registry import list_cameras, save_camera
from monitoring.camera_fleet import CameraFleet
from monitoring.person_tracking import PersonTracker
from monitoring.tracking_overlay import TRACK_COLUMNS, draw_tracks, person_boxes, ppe_boxes, track_rows
from monitoring.incident_window import IncidentWindow, incident_observations
from monitoring.evidence_inventory import evidence_inventory
from monitoring.operations_log import recent_errors, record_error
from alerts.alert_history import action_history, append_action
from monitoring.camera_recovery import BrowserRecovery
from monitoring.evidence_naming import build_evidence_filename
from storage import supabase_store, user_auth
from storage import camera_registry_store
from storage import camera_live_store
from storage.sync_queue import SyncQueue
from monitoring.live_camera import LivePPEProcessor
from monitoring.local_rtsp_monitor import LocalRTSPMonitor
from monitoring.camera_health import CameraHealthTracker, recovery_record

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "outputs" / "runs" / "ppe_yolo11n_full" / "weights" / "best.pt"
if not MODEL_PATH.is_file():
    MODEL_PATH = ROOT / "models" / "best.pt"

# Authentication runs before any user data is read or written.
st.set_page_config(page_title="Workspace Safety Auditor", page_icon="🦺", layout="wide")

# WORKSPACE_SAFETY_THEME_V1
st.markdown(
    """
    <style>
    :root {
        --safety-ink: #172b4d;
        --safety-muted: #66758a;
        --safety-blue: #2563eb;
        --safety-teal: #0f766e;
        --safety-surface: #ffffff;
        --safety-canvas: #f4f7fb;
        --safety-border: #e3eaf2;
    }
    .stApp { background: var(--safety-canvas); color: var(--safety-ink); }
    [data-testid="stHeader"] { background: rgba(244,247,251,.92); }
    [data-testid="stMainBlockContainer"] { padding-top: 1.6rem; padding-bottom: 2.5rem; }
    h1, h2, h3 { color: var(--safety-ink); letter-spacing: -0.025em; }
    h1 { font-weight: 750; }
    [data-testid="stCaptionContainer"] p { color: var(--safety-muted); }
    [data-testid="stSidebar"] {
        background: #14243a;
        border-right: 1px solid #263b56;
    }
    [data-testid="stSidebar"] * { color: #e8eef7; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #c4d0df; }
    [data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: .35rem; border-bottom: 1px solid var(--safety-border);
    }
    [data-testid="stTabs"] button[role="tab"] {
        color: #52647b; font-weight: 650; border-radius: 10px 10px 0 0;
        padding: .72rem .9rem; transition: background .15s ease, color .15s ease;
    }
    [data-testid="stTabs"] button[role="tab"]:hover { color: var(--safety-blue); background: #eaf1fb; }
    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        color: var(--safety-blue); background: #eaf1fb;
        border-bottom: 3px solid var(--safety-blue);
    }
    [data-testid="stMetric"] {
        background: var(--safety-surface); border: 1px solid var(--safety-border);
        border-radius: 14px; padding: 1rem 1.1rem;
        box-shadow: 0 2px 8px rgba(25,45,75,.045);
    }
    [data-testid="stMetricLabel"] { color: var(--safety-muted); font-weight: 600; }
    [data-testid="stMetricValue"] { color: var(--safety-ink); font-weight: 750; }
    [data-testid="stButton"] button, [data-testid="stDownloadButton"] button {
        border-radius: 9px; font-weight: 650; transition: all .15s ease;
    }
    [data-testid="stButton"] button[kind="primary"] {
        background: var(--safety-blue); border-color: var(--safety-blue);
    }
    [data-testid="stButton"] button[kind="primary"]:hover {
        background: #1d4ed8; border-color: #1d4ed8;
    }
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div {
        border-radius: 9px;
    }
    [data-testid="stAlert"] { border-radius: 11px; border-width: 1px; }
    [data-testid="stAlert"][kind="error"] { border-left: 4px solid #dc2626; }
    [data-testid="stAlert"][kind="warning"] { border-left: 4px solid #d97706; }
    [data-testid="stAlert"][kind="success"] { border-left: 4px solid #16a34a; }
    [data-testid="stAlert"][kind="info"] { border-left: 4px solid var(--safety-blue); }
    [data-testid="stDataFrame"], [data-testid="stTable"] {
        border: 1px solid var(--safety-border); border-radius: 12px; overflow: hidden;
    }
    hr { border-color: var(--safety-border); }
    /* Theme-aware readable controls; colours come from the selected palette below. */
    .stApp, .stApp p, .stApp li, .stApp label, .stApp span,
    .stApp [data-testid="stMarkdownContainer"] { color: var(--safety-ink); }
    .stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p,
    .stApp small { color: var(--safety-muted) !important; }
    .stApp [data-testid="stTextInput"] input,
    .stApp [data-testid="stTextArea"] textarea,
    .stApp [data-testid="stNumberInput"] input,
    .stApp [data-baseweb="select"] > div,
    .stApp [data-baseweb="input"] > div {
        background: var(--safety-surface) !important; color: var(--safety-ink) !important;
        border-color: var(--safety-border) !important;
    }
    .stApp input::placeholder, .stApp textarea::placeholder { color: var(--safety-muted) !important; opacity: 1; }
    .stApp [data-testid="stExpander"] {
        background: var(--safety-surface); border: 1px solid var(--safety-border); border-radius: 12px;
    }
    .stApp [data-testid="stAlert"] p, .stApp [data-testid="stAlert"] div { color: var(--safety-ink) !important; }
    .stApp [data-testid="stDataFrame"] *, .stApp [data-testid="stTable"] * { color: var(--safety-ink); }
    .stApp [data-testid="stTabs"] button[role="tab"] { color: var(--safety-muted) !important; }
    .stApp [data-testid="stTabs"] button[role="tab"][aria-selected="true"] { color: var(--safety-blue) !important; }
    .stApp [data-testid="stSidebar"] { background: #14243a; }
    .stApp [data-testid="stSidebar"] * { color: #f3f6fb !important; }
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
        [data-testid="stTabs"] [data-baseweb="tab-list"] { gap: .1rem; }
        [data-testid="stTabs"] button[role="tab"] { padding: .55rem .5rem; font-size: .82rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

USER_ID = user_auth.auth_gate()
USER_DATA_DIR = ROOT / "outputs" / "user_data" / USER_ID
USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Per-account UI theme preference; stored locally without containing credentials.
_THEME_OPTIONS = {
    "Professional Blue": {"ink": "#172b4d", "muted": "#52647b", "blue": "#2563eb", "teal": "#0f766e", "canvas": "#f4f7fb", "surface": "#ffffff", "border": "#dce5ef"},
    "Emerald": {"ink": "#173b35", "muted": "#526d66", "blue": "#087f5b", "teal": "#0f766e", "canvas": "#f2f8f5", "surface": "#ffffff", "border": "#d8e8df"},
    "Violet": {"ink": "#30264b", "muted": "#625a78", "blue": "#6d4aff", "teal": "#0f766e", "canvas": "#f6f4fb", "surface": "#ffffff", "border": "#e4def2"},
}
_THEME_FILE = USER_DATA_DIR / "settings" / "ui_preferences.json"
try:
    _saved_theme = json.loads(_THEME_FILE.read_text(encoding="utf-8")).get("theme", "Professional Blue")
except (OSError, ValueError, AttributeError):
    _saved_theme = "Professional Blue"
if _saved_theme not in _THEME_OPTIONS:
    _saved_theme = "Professional Blue"
_selected_theme = st.sidebar.selectbox(
    "Interface theme", list(_THEME_OPTIONS), index=list(_THEME_OPTIONS).index(_saved_theme),
    key="workspace_theme_choice",
)
if _selected_theme != _saved_theme:
    _THEME_FILE.parent.mkdir(parents=True, exist_ok=True)
    _tmp_theme = _THEME_FILE.with_suffix(".tmp")
    _tmp_theme.write_text(json.dumps({"theme": _selected_theme}), encoding="utf-8")
    _tmp_theme.replace(_THEME_FILE)
_theme = _THEME_OPTIONS[_selected_theme]
st.markdown(
    f"""<style>
    :root {{
      --safety-ink: {_theme["ink"]}; --safety-muted: {_theme["muted"]};
      --safety-blue: {_theme["blue"]}; --safety-teal: {_theme["teal"]};
      --safety-canvas: {_theme["canvas"]}; --safety-surface: {_theme["surface"]};
      --safety-border: {_theme["border"]};
    }}
    .stApp, [data-testid="stMain"] {{ background: var(--safety-canvas) !important; color: var(--safety-ink) !important; }}
    .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp li,
    .stApp label, .stApp [data-testid="stMarkdownContainer"] {{ color: var(--safety-ink) !important; }}
    .stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] *,
    .stApp small {{ color: var(--safety-muted) !important; }}
    .stApp [data-testid="stMetric"], .stApp [data-testid="stExpander"],
    .stApp [data-testid="stDataFrame"], .stApp [data-testid="stTable"] {{
      background: var(--safety-surface) !important; border-color: var(--safety-border) !important;
    }}
    .stApp [data-testid="stMetricLabel"], .stApp [data-testid="stMetricValue"] {{
      color: var(--safety-ink) !important;
    }}
    .stApp [data-testid="stButton"] button,
    .stApp [data-testid="stButton"] button *,
    .stApp [data-testid="stDownloadButton"] button,
    .stApp [data-testid="stDownloadButton"] button *,
    .stApp [data-testid="stFormSubmitButton"] button,
    .stApp [data-testid="stFormSubmitButton"] button * {{
      color: var(--safety-ink) !important; background: var(--safety-surface) !important;
      border: 1px solid var(--safety-border) !important; font-weight: 700 !important;
      opacity: 1 !important; text-shadow: none !important;
    }}
    .stApp [data-testid="stButton"] button[kind="primary"],
    .stApp [data-testid="stButton"] button[kind="primary"] *,
    .stApp [data-testid="stFormSubmitButton"] button[kind="primary"],
    .stApp [data-testid="stFormSubmitButton"] button[kind="primary"] * {{
      color: #ffffff !important; background: var(--safety-blue) !important;
      border-color: var(--safety-blue) !important;
    }}
    .stApp [data-testid="stButton"] button:disabled,
    .stApp [data-testid="stButton"] button:disabled * {{ color: #788493 !important; }}
    .stApp input, .stApp textarea, .stApp [data-baseweb="select"] > div,
    .stApp [data-baseweb="input"] > div {{
      color: var(--safety-ink) !important; background: var(--safety-surface) !important;
      border-color: var(--safety-border) !important;
    }}
    .stApp input::placeholder, .stApp textarea::placeholder {{
      color: var(--safety-muted) !important; opacity: 1 !important;
    }}
    .stApp [data-baseweb="select"] *, .stApp [role="listbox"] *,
    .stApp [role="option"], .stApp [data-testid="stRadio"] label,
    .stApp [data-testid="stCheckbox"] label {{
      color: var(--safety-ink) !important;
    }}
    .stApp [data-testid="stTabs"] button[role="tab"] {{ color: var(--safety-muted) !important; }}
    .stApp [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
      color: var(--safety-blue) !important; background: var(--safety-surface) !important;
    }}
    [data-testid="stSidebar"] {{ background: #14243a !important; }}
    [data-testid="stSidebar"] * {{ color: #f3f6fb !important; }}
    </style>""",
    unsafe_allow_html=True,
)
EVENTS_FILE = USER_DATA_DIR / "violations" / "violation_events.csv"
EVIDENCE_DIR = USER_DATA_DIR / "violations" / "evidence"
IMAGE_OUTPUT = USER_DATA_DIR / "streamlit_images"
VIDEO_OUTPUT = USER_DATA_DIR / "streamlit_videos"
ALERTS_FILE = USER_DATA_DIR / "alerts" / "safety_alerts.csv"
ALERT_HISTORY_FILE = USER_DATA_DIR / "alerts" / "alert_actions.csv"
REVIEW_HISTORY_FILE = USER_DATA_DIR / "violations" / "review_actions.csv"
SYNC_QUEUE = SyncQueue(USER_DATA_DIR / "sync" / "pending.sqlite3")
OPERATIONS_LOG = USER_DATA_DIR / "operations" / "errors.csv"

STATUSES = ["UNVERIFIED", "CONFIRMED", "FALSE_POSITIVE"]
VIOLATION_CLASSES = {"no_helmet", "no_goggle", "no_gloves", "no_boots", "no_vest"}
EVENT_COLUMNS = [
    "event_id", "processed_at", "source_image", "violation_type",
    "confidence", "evidence_path", "status", "source_type"
]
ALERT_COLUMNS = [
    "event_id", "created_at", "severity", "title", "message", "status",
    "acknowledged_at", "acknowledged_by", "resolved_at", "resolved_by",
    "resolution_note"
]
ALERT_STATUSES = ["ACTIVE", "ACKNOWLEDGED", "RESOLVED"]

# --------------------------------------------------
# MODEL, DATA AND PERSISTENCE
# --------------------------------------------------

@st.cache_resource
def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Trained model not found: {MODEL_PATH}")
    return YOLO(str(MODEL_PATH))


def _normalise_events(rows) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=EVENT_COLUMNS)
    for column in EVENT_COLUMNS:
        if column not in df.columns:
            df[column] = "unknown" if column == "source_type" else None
    df["status"] = df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    df["confidence"] = pd.to_numeric(df["confidence"], errors="coerce")
    df["source_type"] = df["source_type"].fillna("unknown").astype(str)
    return df[EVENT_COLUMNS + [c for c in df.columns if c not in EVENT_COLUMNS]]


def _read_local_csv_safely() -> pd.DataFrame:
    """Read mixed legacy/current CSV rows and normalize the 8-column schema."""
    if not EVENTS_FILE.exists() or EVENTS_FILE.stat().st_size == 0:
        return _normalise_events([])

    try:
        # csv module handles quoted commas and rows with legacy 7-column records.
        with EVENTS_FILE.open("r", newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            raw_rows = list(reader)
            fieldnames = reader.fieldnames or []

        normalized = []
        for row in raw_rows:
            if not row:
                continue
            record = {column: row.get(column) for column in EVENT_COLUMNS}
            # Legacy records predate source_type.
            if not record.get("source_type"):
                record["source_type"] = "unknown"
            normalized.append(record)
        return _normalise_events(normalized)
    except Exception as exc:
        st.error(f"Could not read local event CSV: {exc}")
        return _normalise_events([])


def _rewrite_local_csv(df: pd.DataFrame):
    """Atomically rewrite the local backup using the canonical 8-column header."""
    EVENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = EVENTS_FILE.with_suffix(".csv.tmp")
    export = _normalise_events(df).reindex(columns=EVENT_COLUMNS)
    export.to_csv(temp_file, index=False, encoding="utf-8-sig")
    temp_file.replace(EVENTS_FILE)


def load_events():
    if supabase_store.is_configured():
        try:
            cloud_rows = supabase_store.fetch_events()
            if cloud_rows:
                cloud = _normalise_events(cloud_rows)
                local = _read_local_csv_safely()
                pending = SYNC_QUEUE.pending()
                pending_ids = {j["item_id"] for j in pending if j["kind"] in {"event", "event_status"}}
                if not local.empty:
                    local_ids = local["event_id"].astype(str)
                    cloud = cloud[~cloud["event_id"].astype(str).isin(pending_ids & set(local_ids))]
                    local = local[local_ids.isin(pending_ids) | ~local_ids.isin(cloud["event_id"].astype(str))]
                    cloud = pd.concat([cloud, local], ignore_index=True).drop_duplicates("event_id", keep="last")
                return cloud
        except Exception as exc:
            st.warning(
                "Supabase could not be read; showing local backup data instead. "
                f"Details: {exc}"
            )
    return _read_local_csv_safely()


def _append_local_event(event: dict):
    current = _read_local_csv_safely()
    new_row = _normalise_events([event])
    combined = pd.concat([current, new_row], ignore_index=True)
    # Avoid duplicate event IDs if a rerun/retry attempts the same event.
    combined = combined.drop_duplicates(subset=["event_id"], keep="last")
    _rewrite_local_csv(combined)


def _save_event(event: dict, local_evidence_path: Path):
    _append_local_event(event)
    sync_version = SYNC_QUEUE.enqueue("event", event["event_id"], {"evidence_path": str(local_evidence_path)})
    alert_error = _ensure_alert_for_event(event)
    if supabase_store.is_configured():
        try:
            supabase_store.save_event(
                event, local_evidence_path=str(local_evidence_path), ignore_duplicates=True
            )
            SYNC_QUEUE.discard("event", event["event_id"], sync_version)
            return True, alert_error
        except Exception as exc:
            combined = "; ".join(x for x in [str(exc), alert_error] if x)
            return False, combined
    return False, "Supabase is not configured; event and alert were saved locally."


def save_status(event_id, new_status, reviewer="Reviewer", note=""):
    if new_status not in STATUSES:
        raise ValueError(f"Invalid review status: {new_status}")

    # Update the CSV using the tolerant reader, preserving legacy events.
    local_df = _read_local_csv_safely()
    local_updated = False
    if not local_df.empty and "event_id" in local_df.columns:
        mask = local_df["event_id"].astype(str) == str(event_id)
        if mask.any():
            local_df.loc[mask, "status"] = new_status
            _rewrite_local_csv(local_df)
            local_updated = True

    warning = None
    sync_version = SYNC_QUEUE.enqueue("event_status", event_id, {"status": new_status}) if local_updated else None
    if supabase_store.is_configured():
        try:
            supabase_store.update_event_status(str(event_id), new_status)
            if sync_version is not None:
                SYNC_QUEUE.discard("event_status", event_id, sync_version)
        except Exception as exc:
            if not local_updated:
                raise
            warning = f"Review saved locally; cloud update failed: {exc}"
    elif not local_updated:
        raise ValueError("Event was not found in the local review store.")

    try:
        append_action(REVIEW_HISTORY_FILE, str(event_id), datetime.now(timezone.utc).isoformat(),
                      new_status, str(reviewer).strip() or "Reviewer", str(note).strip())
    except OSError as exc:
        warning = f"{warning or ''} Review saved, but history could not be written: {exc}".strip()

    st.cache_data.clear()
    return warning



def _normalise_alerts(rows) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=ALERT_COLUMNS)
    for column in ALERT_COLUMNS:
        if column not in df.columns:
            df[column] = None
    df["status"] = df["status"].fillna("ACTIVE").astype(str).str.upper()
    df["severity"] = df["severity"].fillna("MEDIUM").astype(str).str.upper()
    return df[ALERT_COLUMNS]


def _read_local_alerts() -> pd.DataFrame:
    if not ALERTS_FILE.exists() or ALERTS_FILE.stat().st_size == 0:
        return _normalise_alerts([])
    try:
        with ALERTS_FILE.open("r", newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
        return _normalise_alerts(rows)
    except Exception as exc:
        st.warning(f"Could not read local alert backup: {exc}")
        return _normalise_alerts([])


def _write_local_alerts(df: pd.DataFrame) -> None:
    ALERTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_file = ALERTS_FILE.with_suffix(".csv.tmp")
    _normalise_alerts(df).to_csv(temp_file, index=False, encoding="utf-8-sig")
    temp_file.replace(ALERTS_FILE)


def _save_system_alert(alert: dict):
    """Persist a camera/system alert without creating a fake PPE event."""
    event_id = str(alert.get("event_id") or "").strip()
    if not event_id:
        return "System alert was not saved: event ID is missing."

    local = _read_local_alerts()
    exists = not local.empty and (local["event_id"].astype(str) == event_id).any()
    if not exists:
        local = pd.concat([local, _normalise_alerts([alert])], ignore_index=True)
        local = local.drop_duplicates(subset=["event_id"], keep="first")
        _write_local_alerts(local)

    alert["owner_id"] = USER_ID
    sync_version = SYNC_QUEUE.enqueue("alert", event_id, {})
    if supabase_store.is_configured():
        try:
            if exists:
                row = local.loc[local["event_id"].astype(str) == event_id].iloc[0]
                alert = row.astype(object).where(pd.notna(row), None).to_dict()
            alert["owner_id"] = supabase_store.user_auth.current_user_id()
            supabase_store.get_client().table("safety_alerts").insert(alert).execute()
            SYNC_QUEUE.discard("alert", event_id, sync_version)
        except Exception as exc:
            message = str(exc).lower()
            if "duplicate key" not in message and "unique constraint" not in message:
                return f"Camera alert saved locally; cloud sync failed: {str(exc)[:220]}"
            SYNC_QUEUE.discard("alert", event_id, sync_version)
    return None


def _alert_for_event(event: dict) -> dict:
    violation = str(event.get("violation_type") or "unknown").lower()
    severity = "HIGH" if violation == "no_helmet" else "MEDIUM"
    readable = violation.replace("no_", "Missing ").replace("_", " ").title()
    confidence = pd.to_numeric(event.get("confidence"), errors="coerce")
    confidence_text = f"{confidence:.0%}" if pd.notna(confidence) else "unknown confidence"
    source = str(event.get("source_type") or "unknown").replace("_", " ")
    return {
        "event_id": str(event.get("event_id") or ""),
        "owner_id": supabase_store.user_auth.current_user_id(),
        "created_at": str(event.get("processed_at") or datetime.now(timezone.utc).isoformat()),
        "severity": severity,
        "title": f"{readable} detected",
        "message": f"Potential {violation.replace('_', ' ')} violation from {source}; model confidence {confidence_text}. Human review is required.",
        "status": "ACTIVE",
        "acknowledged_at": None,
        "acknowledged_by": None,
        "resolved_at": None,
        "resolved_by": None,
        "resolution_note": None,
    }


def _ensure_alert_for_event(event: dict):
    """Create one alert per new event; never backfill or modify historical events."""
    alert = _alert_for_event(event)
    if not alert["event_id"]:
        return "Alert not created: event ID is missing."

    return _save_system_alert(alert)


def load_alerts() -> pd.DataFrame:
    if supabase_store.is_configured():
        try:
            client = supabase_store.get_client()
            response = (
                client.table("safety_alerts")
                .select("*")
                .order("created_at", desc=True)
                .limit(2000)
                .execute()
            )
            cloud = _normalise_alerts(response.data or [])
            if not cloud.empty:
                local = _read_local_alerts()
                pending_ids = {j["item_id"] for j in SYNC_QUEUE.pending()
                               if j["kind"] in {"alert", "alert_status"}}
                if not local.empty:
                    local_ids = local["event_id"].astype(str)
                    cloud = cloud[~cloud["event_id"].astype(str).isin(pending_ids & set(local_ids))]
                    local = local[local_ids.isin(pending_ids) | ~local_ids.isin(cloud["event_id"].astype(str))]
                    cloud = pd.concat([cloud, local], ignore_index=True).drop_duplicates("event_id", keep="last")
                return cloud
        except Exception as exc:
            st.warning(
                "Cloud Alert Center is unavailable; showing the local alert backup. "
                f"Details: {str(exc)[:240]}"
            )
    local = _read_local_alerts()
    if not local.empty:
        return local.sort_values("created_at", ascending=False, na_position="last")
    return local


def update_alert_status(
    event_id: str, new_status: str, operator: str, resolution_note: str = ""
):
    if new_status not in {"ACKNOWLEDGED", "RESOLVED"}:
        raise ValueError("Alert action must be ACKNOWLEDGED or RESOLVED.")
    if not str(operator).strip():
        raise ValueError("Enter an operator label before changing an alert.")

    now = datetime.now(timezone.utc).isoformat()
    local = _read_local_alerts()
    if local.empty:
        raise ValueError("Alert was not found in the local alert store.")
    mask = local["event_id"].astype(str) == str(event_id)
    if not mask.any():
        raise ValueError("Alert was not found. Refresh the Alert Center and try again.")

    current = str(local.loc[mask, "status"].iloc[0]).upper()
    if current == "RESOLVED":
        raise ValueError("Resolved alerts cannot be changed.")
    if new_status == "ACKNOWLEDGED" and current != "ACTIVE":
        raise ValueError("Only active alerts can be acknowledged.")

    payload = {"status": new_status}
    if new_status == "ACKNOWLEDGED":
        payload.update({"acknowledged_at": now, "acknowledged_by": str(operator).strip()})
    else:
        payload.update({
            "resolved_at": now,
            "resolved_by": str(operator).strip(),
            "resolution_note": str(resolution_note).strip() or None,
        })
    for key, value in payload.items():
        local.loc[mask, key] = value
    _write_local_alerts(local)
    sync_version = SYNC_QUEUE.enqueue("alert_status", event_id, payload)

    cloud_error = None
    try:
        append_action(ALERT_HISTORY_FILE, event_id, now, new_status, str(operator).strip(), resolution_note)
    except OSError as exc:
        cloud_error = f"Alert updated, but action history could not be saved: {exc}"
    if supabase_store.is_configured():
        try:
            client = supabase_store.get_client()
            response = client.table("safety_alerts").update(payload).eq("event_id", str(event_id)).eq("owner_id", supabase_store.user_auth.current_user_id()).execute()
            if not response.data:
                raise RuntimeError("Cloud alert was not found.")
            SYNC_QUEUE.discard("alert_status", event_id, sync_version)
        except Exception as exc:
            cloud_error = f"{cloud_error + ' ' if cloud_error else ''}Local alert updated; cloud update failed: {str(exc)[:240]}"
    return cloud_error


def _execute_sync_job(kind, item_id, payload):
    if not supabase_store.is_configured():
        raise RuntimeError("Cloud sync is not configured")
    if kind == "event":
        local = _read_local_csv_safely()
        matches = local[local["event_id"].astype(str) == item_id]
        if matches.empty:
            raise ValueError("Local event is missing")
        row = matches.iloc[0].astype(object)
        event = row.where(pd.notna(row), None).to_dict()
        supabase_store.save_event(event, local_evidence_path=payload["evidence_path"], ignore_duplicates=True)
    elif kind == "event_status":
        supabase_store.update_event_status(item_id, payload["status"])
    elif kind == "alert":
        local = _read_local_alerts()
        matches = local[local["event_id"].astype(str) == item_id]
        if matches.empty:
            raise ValueError("Local alert is missing")
        row = matches.iloc[0].astype(object)
        alert = row.where(pd.notna(row), None).to_dict()
        alert["owner_id"] = USER_ID
        supabase_store.get_client().table("safety_alerts").upsert(
            alert, on_conflict="event_id", ignore_duplicates=True
        ).execute()
    elif kind == "alert_status":
        response = supabase_store.get_client().table("safety_alerts").update(payload).eq("event_id", item_id).execute()
        if not response.data:
            raise RuntimeError("Cloud alert was not found")
    else:
        raise ValueError("Unknown sync job")


def _sync_job(kind, item_id, payload):
    try:
        _execute_sync_job(kind, item_id, payload)
    except Exception as exc:
        try:
            record_error(OPERATIONS_LOG, f"sync:{kind}", type(exc).__name__)
        except OSError:
            pass
        raise


def sync_queue_panel():
    @st.fragment(run_every="30s")
    def panel():
        jobs = SYNC_QUEUE.pending()
        if not jobs:
            return
        with st.expander("Pending local sync", expanded=False):
            st.caption(f"{len(jobs)} local changes are waiting for cloud sync.")
            st.dataframe(jobs, hide_index=True)
            if not supabase_store.is_configured():
                st.info("Changes remain queued locally until cloud sync is available.")
                return
            force = st.button("Retry pending sync now", key="retry_sync_queue")
            result = SYNC_QUEUE.process(_sync_job, limit=5, force=force)
            if result["completed"] or result["failed"]:
                st.caption(f"Last attempt: {result['completed']} synced, {result['failed']} waiting to retry.")
                st.cache_data.clear()
    panel()


def alert_center_page():
    st.header("Alert Center")
    st.caption(
        "Operational alert lifecycle is separate from Evidence Review. "
        "Acknowledging or resolving an alert does not confirm or reject the underlying detection."
    )
    st.caption("Automatic sound alerts are enabled for new alerts; browser autoplay permission may be required.")

    @st.fragment(run_every="3s")
    def local_alert_sound():
        local = _read_local_alerts()
        active = local[local["status"].astype(str).str.upper() == "ACTIVE"]
        ids = set(active["event_id"].astype(str))
        previous = st.session_state.get("center_audio_seen")
        if previous is not None and ids - previous:
            new = active[active["event_id"].astype(str).isin(ids - previous)]
            severity = "HIGH" if (new["severity"].astype(str).str.upper() == "HIGH").any() else "MEDIUM"
            st.audio(alert_tone(severity), format="audio/wav", autoplay=True)
        st.session_state["center_audio_seen"] = ids

    local_alert_sound()
    alerts = load_alerts()
    if alerts.empty:
        st.info("No alerts yet. New PPE events will automatically create alerts.")
        st.caption("Existing historical events are not backfilled into this new alert workflow.")
        return

    alerts["status"] = alerts["status"].fillna("ACTIVE").astype(str).str.upper()
    alerts["severity"] = alerts["severity"].fillna("MEDIUM").astype(str).str.upper()
    active_count = int((alerts["status"] == "ACTIVE").sum())
    acknowledged_count = int((alerts["status"] == "ACKNOWLEDGED").sum())
    resolved_count = int((alerts["status"] == "RESOLVED").sum())
    high_count = int(((alerts["severity"] == "HIGH") & (alerts["status"] != "RESOLVED")).sum())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Active", active_count)
    c2.metric("Acknowledged", acknowledged_count)
    c3.metric("Resolved", resolved_count)
    c4.metric("Open High Severity", high_count)

    st.divider()
    f1, f2 = st.columns(2)
    with f1:
        status_filter = st.multiselect(
            "Alert status", ALERT_STATUSES, default=["ACTIVE", "ACKNOWLEDGED"], key="alert_status_filter"
        )
    with f2:
        severity_filter = st.multiselect(
            "Severity", ["HIGH", "MEDIUM", "LOW"], default=["HIGH", "MEDIUM", "LOW"], key="alert_severity_filter"
        )
    search = st.text_input("Search alert title or message", key="alert_search").strip()
    filtered = alerts[
        alerts["status"].isin(status_filter) & alerts["severity"].isin(severity_filter)
    ].copy()
    if search:
        filtered = filtered[
            filtered["title"].fillna("").astype(str).str.contains(search, case=False, regex=False)
            | filtered["message"].fillna("").astype(str).str.contains(search, case=False, regex=False)
        ]
    if filtered.empty:
        st.info("No alerts match the selected filters.")
        return

    display_cols = ["created_at", "severity", "title", "event_id", "status", "acknowledged_by", "resolved_by"]
    st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)
    event_id = st.selectbox(
        "Select alert", filtered["event_id"].astype(str).tolist(), key="alert_event_select"
    )
    alert = filtered[filtered["event_id"].astype(str) == str(event_id)].iloc[0]
    st.subheader(str(alert["title"]))
    st.write(str(alert["message"]))
    st.write(f"**Severity:** {alert['severity']}  |  **Status:** {alert['status']}")
    try:
        history = action_history(ALERT_HISTORY_FILE, event_id)
        if history:
            with st.expander("Alert action history"):
                st.dataframe(history, hide_index=True)
    except OSError as exc:
        st.warning(f"Could not read alert action history: {exc}")

    event_df = load_events()
    matching = event_df[event_df["event_id"].astype(str) == str(event_id)] if not event_df.empty else pd.DataFrame()
    if not matching.empty:
        event = matching.iloc[0]
        left, right = st.columns([1, 1])
        with left:
            st.write(f"**Detection review status:** {event.get('status', 'UNVERIFIED')}")
            st.write(f"**Violation:** {event.get('violation_type', 'unknown')}")
            confidence = pd.to_numeric(event.get("confidence"), errors="coerce")
            st.write(f"**Confidence:** {confidence:.1%}" if pd.notna(confidence) else "**Confidence:** unavailable")
        with right:
            _show_event_evidence(event)

    st.divider()
    operator = st.text_input(
        "Operator label (not authenticated identity)", value="Operator", key="alert_operator_label"
    )
    current_status = str(alert["status"]).upper()
    if current_status == "ACTIVE":
        if st.button("Acknowledge Alert", type="primary", key="acknowledge_alert"):
            try:
                cloud_error = update_alert_status(event_id, "ACKNOWLEDGED", operator)
                st.success("Alert acknowledged.")
                if cloud_error:
                    st.warning(cloud_error)
                st.rerun()
            except Exception as exc:
                st.error(f"Could not acknowledge alert: {exc}")
    if current_status in {"ACTIVE", "ACKNOWLEDGED"}:
        note = st.text_area("Resolution note (optional)", key="alert_resolution_note")
        if st.button("Resolve Alert", key="resolve_alert"):
            try:
                cloud_error = update_alert_status(event_id, "RESOLVED", operator, note)
                st.success("Alert resolved. Evidence review status was not changed.")
                st.audio(alert_tone("LOW"), format="audio/wav", autoplay=True)
                if cloud_error:
                    st.warning(cloud_error)
                st.rerun()
            except Exception as exc:
                st.error(f"Could not resolve alert: {exc}")
    if current_status == "RESOLVED":
        st.info(
            f"Resolved by {alert.get('resolved_by') or 'unknown'} at "
            f"{alert.get('resolved_at') or 'unknown time'}. "
            f"Note: {alert.get('resolution_note') or 'None'}"
        )

    st.caption("Alert actions are scoped to your signed-in account. Operator labels are not role verification.")

def get_violation_counts(results, model):
    counts = {}
    for box in results.boxes:
        class_id = int(box.cls[0].item())
        class_name = model.names[class_id]
        if class_name in VIOLATION_CLASSES:
            counts[class_name] = counts.get(class_name, 0) + 1
    return counts


def _record_detection_events(
    results, model, annotated_bgr, source_type: str, source_label: str,
    timestamp_seconds: float | None = None, incident_items=None
):
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    created = 0
    sync_errors = []
    if incident_items is None:
        entries = [(None, str(model.names[int(box.cls[0].item())]), float(box.conf[0].item()))
                   for box in results.boxes]
    else:
        entries = [(track_id, label, score) for (track_id, label), score in incident_items.items()]
    for track_id, class_name, score in entries:
        if class_name not in VIOLATION_CLASSES:
            continue

        event_id = f"{source_type.upper()}-{uuid.uuid4().hex[:12].upper()}"
        filename = build_evidence_filename(None, class_name, source_type, event_id)
        evidence_file = EVIDENCE_DIR / filename
        if not cv2.imwrite(str(evidence_file), annotated_bgr):
            continue
        source = source_label
        if timestamp_seconds is not None:
            source = f"{source_label} @ {timestamp_seconds:.2f}s"
        if incident_items is not None:
            source += f" | Track {track_id}" if track_id is not None else " | Unassigned track"

        event = {
            "event_id": event_id,
            "owner_id": USER_ID,
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "source_image": source,
            "violation_type": class_name,
            "confidence": score,
            "evidence_path": str(evidence_file.relative_to(ROOT)).replace("\\", "/"),
            "status": "UNVERIFIED",
            "source_type": source_type,
        }
        _, error = _save_event(event, evidence_file)
        if error:
            sync_errors.append(error)
        created += 1
    return created, sync_errors


def _show_sync_result(created: int, errors: list[str]):
    if not created:
        return
    if not supabase_store.is_configured():
        st.info(f"{created} event(s) saved to the local CSV/evidence backup.")
    elif errors:
        st.warning(
            f"{created} event(s) saved locally; some Supabase syncs failed. "
            f"First error: {errors[0]}"
        )
    else:
        st.success(f"{created} event(s) and evidence synced to Supabase.")


def _show_event_evidence(event):
    evidence_value = event.get("evidence_path")
    if not evidence_value:
        st.error("No evidence path is stored for this event.")
        return
    evidence_text = str(evidence_value)

    if not Path(evidence_text).is_absolute():
        local_candidate = ROOT / evidence_text
        if local_candidate.is_file():
            st.image(str(local_candidate), caption="Detection evidence", use_container_width=True)
            return

    if supabase_store.is_configured():
        try:
            signed_url = supabase_store.create_signed_evidence_url(evidence_text)
            if signed_url:
                st.image(signed_url, caption="Private Supabase evidence", use_container_width=True)
                return
        except Exception as exc:
            st.warning(f"Could not retrieve private cloud evidence: {exc}")

    candidate = Path(evidence_text)
    if not candidate.is_absolute():
        candidate = ROOT / candidate
    if candidate.is_file():
        st.image(str(candidate), caption="Detection evidence", use_container_width=True)
    else:
        st.error("Evidence image not found locally or in Supabase Storage.")



# --------------------------------------------------
# SUPABASE DIAGNOSTICS
# --------------------------------------------------

def supabase_diagnostics():
    """Show an explicit health check for the configured Supabase project."""
    st.subheader("Cloud Database Connection")

    if st.button("Refresh Database Diagnostics", key="refresh_supabase"):
        st.cache_data.clear()
        try:
            supabase_store.clear_client_cache()
        except Exception:
            pass
        st.rerun()

    with st.spinner("Checking Supabase connection and event count..."):
        result = supabase_store.test_connection()

    col1, col2, col3 = st.columns(3)
    col1.metric(
        "Credentials",
        "Available" if result.get("url_configured") and result.get("key_configured") else "Missing",
    )
    col2.metric(
        "Database Connection",
        "Connected" if result.get("connection_ok") else "Failed",
    )
    col3.metric("Database Records", result.get("event_count", 0))

    st.caption(
        f"Supabase project: {result.get('project_host', 'unknown')} | "
        f"Storage bucket: {result.get('bucket', 'unknown')}"
    )
    if result.get("error"):
        st.error(f"Database diagnostic error: {result['error']}")
    elif result.get("connection_ok"):
        st.success(
            "Supabase database query succeeded. "
            f"Exact visible record count: {result.get('event_count', 0)}."
        )
        if result.get("event_count", 0) == 0:
            st.warning(
                "The connected database returned zero visible records. "
                "Check that the configured project is the project containing "
                "your existing violation_events records."
            )
    else:
        st.warning("Supabase is not connected. The app will use its local CSV backup where available.")


# --------------------------------------------------
# IMAGE DETECTION
# --------------------------------------------------

def image_detection_page():
    st.header("Image PPE Detection")
    st.write("Upload a construction-site image to detect workers and potential missing PPE.")
    uploaded_image = st.file_uploader("Upload image", type=["jpg", "jpeg", "png"], key="image_upload")
    confidence = st.slider("Detection confidence", 0.10, 0.90, 0.50, 0.05, key="image_confidence")
    if uploaded_image is None:
        return

    image = Image.open(uploaded_image).convert("RGB")
    st.image(image, caption="Uploaded image", use_container_width=True)
    if st.button("Run PPE Detection", key="run_image"):
        with st.spinner("Analyzing image..."):
            model = load_model()
            results = model.predict(
                source=np.array(image), imgsz=640, conf=confidence,
                device="cpu", verbose=False
            )[0]
            annotated = results.plot()
            IMAGE_OUTPUT.mkdir(parents=True, exist_ok=True)
            output_path = IMAGE_OUTPUT / f"image_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
            cv2.imwrite(str(output_path), annotated)
            counts = get_violation_counts(results, model)
            created, errors = _record_detection_events(
                results, model, annotated, "image", uploaded_image.name
            )

        st.success("Image analysis completed!")
        st.subheader("Detection Results")
        st.image(cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB), caption="Annotated PPE detection", use_container_width=True)
        col1, col2, col3 = st.columns(3)
        col1.metric("Potential Violations", sum(counts.values()))
        col2.metric("Total Detections", len(results.boxes))
        col3.metric("Events Logged", created)
        if counts:
            st.write("**Potential violation categories:**")
            st.json(counts)
        else:
            st.info("No potential PPE violations detected.")
        _show_sync_result(created, errors)
        with output_path.open("rb") as file:
            st.download_button("Download Annotated Image", data=file, file_name=output_path.name, mime="image/jpeg")


# --------------------------------------------------
# VIDEO ANALYSIS
# --------------------------------------------------

def video_analysis_page():
    import hashlib
    import subprocess

    st.header("Video PPE Analysis")
    st.write("Upload a recorded video to analyze PPE detections frame by frame.")
    uploaded_video = st.file_uploader("Upload video", type=["mp4", "avi", "mov"], key="video_upload")
    confidence = st.slider("Detection confidence", 0.10, 0.90, 0.50, 0.05, key="video_confidence")
    if uploaded_video is None:
        st.session_state.pop("video_analysis_result", None)
        st.info("Upload a video to begin analysis.")
        return

    upload_id = hashlib.sha256(uploaded_video.getbuffer()).hexdigest()[:16]
    if st.session_state.get("video_analysis_result", {}).get("upload_id") != upload_id:
        st.session_state.pop("video_analysis_result", None)

    st.video(uploaded_video)
    if st.button("Analyze Video", key="run_video"):
        VIDEO_OUTPUT.mkdir(parents=True, exist_ok=True)
        extension = Path(uploaded_video.name).suffix.lower()
        if extension not in {".mp4", ".avi", ".mov"}:
            st.error("Unsupported video format. Please upload an MP4, AVI, or MOV file.")
            return
        run_id = uuid.uuid4().hex
        input_path = VIDEO_OUTPUT / f"input_{run_id}{extension}"
        raw_output_path = VIDEO_OUTPUT / f"annotated_raw_{run_id}.mp4"
        output_path = VIDEO_OUTPUT / f"annotated_{run_id}.mp4"
        csv_path = VIDEO_OUTPUT / f"video_violations_{run_id}.csv"
        tracks_path = VIDEO_OUTPUT / f"person_tracks_{run_id}.csv"
        input_path.write_bytes(uploaded_video.getbuffer())
        capture = cv2.VideoCapture(str(input_path))
        if not capture.isOpened():
            st.error("Could not open uploaded video.")
            return

        fps = capture.get(cv2.CAP_PROP_FPS)
        width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
        total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0 or width <= 0 or height <= 0:
            capture.release()
            st.error("Invalid video properties.")
            return

        tracker = PersonTracker()
        incidents = IncidentWindow(clear_seconds=60)
        writer = cv2.VideoWriter(
            str(raw_output_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
        )
        if not writer.isOpened():
            capture.release()
            st.error("Could not create output video.")
            return

        model = load_model()
        frame_count = detection_count = violation_count = total_events = 0
        category_counts = {}
        sync_errors = []
        progress = st.progress(0)
        status = st.empty()
        try:
            with csv_path.open("w", newline="", encoding="utf-8") as file, tracks_path.open(
                "x", newline="", encoding="utf-8"
            ) as track_file:
                csv_writer = csv.writer(file)
                track_writer = csv.writer(track_file)
                track_writer.writerow(TRACK_COLUMNS)
                csv_writer.writerow(["frame", "timestamp_seconds", "violation_type", "confidence", "review_status"])
                while True:
                    success, frame = capture.read()
                    if not success:
                        break
                    frame_count += 1
                    results = model.predict(
                        source=frame, imgsz=640, conf=confidence, device="cpu", verbose=False
                    )[0]
                    annotated = results.plot()
                    tracks = tracker.update(
                        person_boxes(results, model.names),
                        ppe_boxes(results, model.names, VIOLATION_CLASSES),
                    )
                    draw_tracks(annotated, tracks)
                    track_writer.writerows(track_rows(tracks, frame_count, (frame_count - 1) / fps))
                    detection_count += len(results.boxes)
                    for box in results.boxes:
                        class_id = int(box.cls[0].item())
                        class_name = model.names[class_id]
                        score = float(box.conf[0].item())
                        if class_name in VIOLATION_CLASSES:
                            violation_count += 1
                            category_counts[class_name] = category_counts.get(class_name, 0) + 1
                            csv_writer.writerow([
                                frame_count, round((frame_count - 1) / fps, 2),
                                class_name, round(score, 4), "UNVERIFIED"
                            ])
                    seconds = (frame_count - 1) / fps
                    observations = incident_observations(
                        tracks, tracker.unassigned_ppe, VIOLATION_CLASSES
                    )
                    for key in incidents.candidates(observations, seconds):
                        created, errors = _record_detection_events(
                            results, model, annotated, "video", uploaded_video.name, seconds,
                            incident_items={key: observations[key]},
                        )
                        if created:
                            incidents.mark_saved(key, seconds)
                        total_events += created
                        sync_errors.extend(errors)
                    writer.write(annotated)
                    if frame_count % 5 == 0 or frame_count == total_frames:
                        progress.progress(
                            min(frame_count / total_frames, 1.0) if total_frames > 0 else 0
                        )
                        status.write(f"Processed {frame_count} frames")
        finally:
            capture.release()
            writer.release()

        if frame_count == 0 or not raw_output_path.is_file() or raw_output_path.stat().st_size == 0:
            st.error("Video analysis ended without producing an annotated video.")
            return

        # Streamlit browsers reliably play H.264 MP4; OpenCV's mp4v output is not
        # consistently supported by browsers, so transcode before displaying it.
        playback_note = None
        try:
            import imageio_ffmpeg

            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            command = [
                ffmpeg, "-y", "-i", str(raw_output_path), "-an",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output_path),
            ]
            converted = subprocess.run(
                command, capture_output=True, text=True, timeout=240, check=False
            )
            if converted.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
                detail = (converted.stderr or "FFmpeg conversion failed")[-700:]
                raise RuntimeError(detail)
            raw_output_path.unlink(missing_ok=True)
        except Exception as exc:
            playback_note = (
                "Browser-compatible H.264 conversion was unavailable. "
                f"The original MP4 is available to download; playback may depend on browser codec support. {str(exc)[:240]}"
            )
            output_path = raw_output_path

        st.session_state["video_analysis_result"] = {
            "upload_id": upload_id,
            "output_path": str(output_path),
            "csv_path": str(csv_path),
            "tracks_path": str(tracks_path),
            "frame_count": frame_count,
            "detection_count": detection_count,
            "violation_count": violation_count,
            "total_events": total_events,
            "category_counts": category_counts,
            "sync_errors": sync_errors,
            "playback_note": playback_note,
            "source_name": uploaded_video.name,
        }

    result = st.session_state.get("video_analysis_result")
    if not result or result.get("upload_id") != upload_id:
        return

    output_path = Path(result["output_path"])
    csv_path = Path(result["csv_path"])
    tracks_path = Path(result["tracks_path"])
    st.success("Video analysis completed!")
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Frames Processed", result["frame_count"])
    col2.metric("Total Detections", result["detection_count"])
    col3.metric("Potential Violations", result["violation_count"])
    col4.metric("Events Logged", result["total_events"])
    if result["category_counts"]:
        st.write("**Violation categories:**")
        st.json(result["category_counts"])
    else:
        st.info("No potential PPE violations detected.")
    _show_sync_result(result["total_events"], result["sync_errors"])
    st.subheader("Annotated Output Video")
    if output_path.is_file() and output_path.stat().st_size > 0:
        st.video(output_path.read_bytes(), format="video/mp4")
        with output_path.open("rb") as file:
            st.download_button(
                "Download Annotated Output Video", data=file.read(),
                file_name="annotated_output.mp4", mime="video/mp4",
                key=f"download_annotated_{result['upload_id']}",
            )
    else:
        st.error("Annotated output video file is missing. Please run the analysis again.")
    if result["playback_note"]:
        st.warning(result["playback_note"])
    if csv_path.is_file():
        with csv_path.open("rb") as file:
            st.download_button(
                "Download Violation CSV", data=file.read(),
                file_name="video_violations.csv", mime="text/csv",
                key=f"download_video_csv_{result['upload_id']}",
            )
    if tracks_path.is_file():
        with tracks_path.open("rb") as file:
            st.download_button(
                "Download Anonymous Person Tracks", data=file.read(),
                file_name="person_tracks.csv", mime="text/csv",
                key=f"download_video_tracks_{result['upload_id']}",
            )
    st.caption(
        "This analyzed video is stored in your account's isolated temporary workspace. "
        "It is not published as a public link; other signed-in accounts cannot browse this file."
    )


# --------------------------------------------------
# LIVE CAMERA MONITORING
# --------------------------------------------------

@st.cache_data(ttl=3600, show_spinner=False)
def _cloudflare_turn_ice_servers(turn_key_id: str, turn_api_token: str):
    """Generate short-lived Cloudflare TURN credentials server-side."""
    import requests

    response = requests.post(
        f"https://rtc.live.cloudflare.com/v1/turn/keys/{turn_key_id}/credentials/generate-ice-servers",
        headers={
            "Authorization": f"Bearer {turn_api_token}",
            "Content-Type": "application/json",
        },
        json={"ttl": 86400},
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    servers = payload.get("iceServers")
    if not isinstance(servers, list) or not servers:
        raise RuntimeError("Cloudflare did not return ICE servers.")
    return servers


def _webrtc_rtc_configuration():
    """Prefer authenticated TURN relay; retain STUN as a fallback."""
    ice_servers = [{"urls": ["stun:stun.l.google.com:19302"]}]
    try:
        turn_key_id = str(st.secrets.get("TURN_KEY_ID", "")).strip()
        turn_api_token = str(st.secrets.get("TURN_KEY_API_TOKEN", "")).strip()
        if turn_key_id and turn_api_token:
            # Force the browser to use the authenticated TURN relay. Merely
            # listing TURN beside STUN does not guarantee the selected path
            # will use the relay; a direct ICE path can still be unstable on
            # restrictive client networks.
            return {
                "iceServers": _cloudflare_turn_ice_servers(turn_key_id, turn_api_token),
                "iceTransportPolicy": "relay",
            }
    except Exception as exc:
        st.warning(f"TURN relay credentials could not be loaded; using STUN fallback. {str(exc)[:180]}")

    # Optional static TURN credentials for other providers.
    try:
        turn_urls = st.secrets.get("TURN_URLS", [])
        turn_username = st.secrets.get("TURN_USERNAME", "")
        turn_credential = st.secrets.get("TURN_CREDENTIAL", "")
    except Exception:
        turn_urls, turn_username, turn_credential = [], "", ""
    if isinstance(turn_urls, str):
        turn_urls = [url.strip() for url in turn_urls.split(",") if url.strip()]
    if turn_urls and turn_username and turn_credential:
        ice_servers.append({
            "urls": list(turn_urls),
            "username": str(turn_username),
            "credential": str(turn_credential),
        })
        # Prefer relay-only transport when authenticated TURN is configured.
        # This prevents WebRTC from silently selecting a fragile direct path.
        return {"iceServers": ice_servers, "iceTransportPolicy": "relay"}
    return {"iceServers": ice_servers}


def _local_rtsp_panel():
    """Per-account CCTV registry plus optional same-site local RTSP viewer."""
    local_rtsp_enabled = os.environ.get("WORKSPACE_SAFETY_ENABLE_LOCAL_RTSP") == "1"
    st.subheader("My IP Cameras / NVR / DVR")
    st.caption(
        "Camera profiles are saved privately to your signed-in account. Each account "
        "can manage its own camera list. RTSP usernames/passwords and full stream URLs "
        "are never saved; they stay in this browser session only."
    )

    with st.expander("Register a camera or NVR channel", expanded=False):
        with st.form("account_camera_register_form"):
            new_name = st.text_input("Camera name", placeholder="Shop entrance")
            new_site = st.text_input("Site / location", placeholder="Main shop")
            new_kind = st.selectbox(
                "Device type", ["IP camera", "NVR / DVR"],
                format_func=lambda value: value,
            )
            new_protocol = st.selectbox("Stream protocol", ["rtsp", "rtsps"])
            new_host = st.text_input("Camera/NVR host or IP (no credentials or path)", placeholder="192.168.1.50")
            new_channel = st.text_input("NVR channel (optional)", placeholder="Channel 1")
            save_profile = st.form_submit_button("Save private camera profile")
        if save_profile:
            try:
                camera_registry_store.save_camera(
                    name=new_name,
                    site_label=new_site,
                    source_kind="nvr_dvr" if new_kind == "NVR / DVR" else "ip_camera",
                    protocol=new_protocol,
                    endpoint_host=new_host,
                    channel_label=new_channel,
                )
                st.success("Camera profile saved to your private account.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save camera profile: {str(exc)[:220]}")

    try:
        profiles = camera_registry_store.list_cameras()
    except Exception as exc:
        st.error(f"Could not load your private camera profiles: {str(exc)[:220]}")
        return

    if not profiles:
        st.info("No camera profiles registered yet. Add your IP camera or NVR channel above.")
        return

    st.dataframe(
        [{
            "Camera": item["name"],
            "Site": item.get("site_label") or "—",
            "Type": "NVR / DVR" if item["source_kind"] == "nvr_dvr" else "IP Camera",
            "Protocol": str(item["protocol"]).upper(),
            "Host": item.get("endpoint_host") or "Not set",
            "Channel": item.get("channel_label") or "—",
            "Enabled": bool(item["enabled"]),
        } for item in profiles],
        hide_index=True,
        use_container_width=True,
    )

    if not local_rtsp_enabled:
        st.info("The Windows connector must run on a PC at the camera site. The repository now includes a guided Windows installer recipe and a local ONVIF discovery helper; the installer must be built on Windows first. This hosted dashboard cannot install software or scan your private LAN.")
        with st.expander("Advanced: manual site connector setup (temporary)", expanded=False):
            agent_profile = st.selectbox(
                "Choose registered camera",
                [item["id"] for item in profiles],
                format_func=lambda value: next(item["name"] for item in profiles if item["id"] == value),
                key="remote_agent_profile",
            )
            st.code(
                f'python scripts/run_cctv_site_agent.py --camera-id "{agent_profile}" --fps 0.5',
                language="powershell",
            )
            st.caption("Run this from the project folder on the camera-site PC. It asks for your Workspace Safety Auditor login and RTSP URL in the terminal. Never share the camera password or full RTSP URL.")
            with st.expander("Test cloud connection without a physical camera"):
                st.code(f'python scripts/run_cctv_site_agent.py --camera-id "{agent_profile}" --fps 0.5 --test-pattern', language="powershell")
        with st.expander("Manage saved camera profiles"):
            profile_to_manage = st.selectbox(
                "Profile to manage",
                [item["id"] for item in profiles],
                format_func=lambda value: next(item["name"] for item in profiles if item["id"] == value),
                key="remote_camera_profile_manage",
            )
            managed = next(item for item in profiles if item["id"] == profile_to_manage)
            left, right = st.columns(2)
            if left.button("Disable profile" if managed["enabled"] else "Enable profile", key="remote_camera_profile_toggle"):
                try:
                    camera_registry_store.set_camera_enabled(profile_to_manage, not managed["enabled"])
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not update profile: {str(exc)[:160]}")
            if right.button("Delete profile", key="remote_camera_profile_delete"):
                try:
                    camera_registry_store.delete_camera(profile_to_manage)
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not delete profile: {str(exc)[:160]}")
        return

    active_profile = next(
        (item for item in profiles if item["id"] == st.session_state.get("local_rtsp_profile_id")),
        None,
    )
    with st.expander("Connect a registered camera", expanded=active_profile is None):
        enabled_profiles = [item for item in profiles if item["enabled"]]
        if not enabled_profiles:
            st.warning("All saved camera profiles are disabled. Enable one before connecting.")
        else:
            profile_ids = [item["id"] for item in enabled_profiles]
            selected_id = st.selectbox(
                "Select your camera",
                profile_ids,
                format_func=lambda value: next(
                    f"{item['name']} — {item.get('site_label') or item['source_kind']}"
                    for item in enabled_profiles if item["id"] == value
                ),
                key="local_rtsp_selected_profile",
            )
            selected_profile = next(item for item in enabled_profiles if item["id"] == selected_id)
            if st.session_state.pop("_clear_local_rtsp_url", False):
                st.session_state["local_rtsp_url_input"] = ""
            with st.form("local_rtsp_start_form"):
                rtsp_url = st.text_input(
                    "RTSP stream URL (credentials are not saved)",
                    type="password",
                    key="local_rtsp_url_input",
                    placeholder="rtsp://username:password@camera-ip:554/stream-path",
                )
                start_requested = st.form_submit_button("Connect and start PPE monitoring")
            if start_requested:
                if st.session_state.get("local_rtsp_monitor") is not None:
                    st.warning("Stop the current stream before connecting another camera in this browser session.")
                elif not rtsp_url.strip():
                    st.error("Enter the RTSP URL for the selected camera/NVR channel.")
                else:
                    try:
                        from monitoring.rtsp_config import parse_rtsp_source
                        parsed = parse_rtsp_source(rtsp_url)
                        expected_host = str(selected_profile.get("endpoint_host") or "").strip().strip("[]").casefold()
                        if expected_host and parsed.host.strip("[]").casefold() != expected_host:
                            raise ValueError("The RTSP URL host does not match the selected saved camera profile.")
                        if parsed.scheme != selected_profile["protocol"]:
                            raise ValueError("The RTSP URL protocol does not match the saved camera profile.")
                        monitor = LocalRTSPMonitor(
                            rtsp_url,
                            model_path=str(MODEL_PATH),
                            project_root=str(ROOT),
                            evidence_dir=str(EVIDENCE_DIR / "local_rtsp" / str(selected_profile["id"])),
                            camera_name=selected_profile["name"],
                            camera_id=str(selected_profile["id"]),
                        )
                        st.session_state["local_rtsp_monitor"] = monitor
                        st.session_state["local_rtsp_camera_name"] = selected_profile["name"]
                        st.session_state["local_rtsp_profile_id"] = selected_profile["id"]
                        st.session_state["_clear_local_rtsp_url"] = True
                        st.rerun()
                    except (ValueError, OSError, RuntimeError) as exc:
                        st.error(f"Could not start local CCTV: {str(exc)[:220]}")

    with st.expander("Manage saved camera profiles", expanded=False):
        profile_to_manage = st.selectbox(
            "Profile",
            [item["id"] for item in profiles],
            format_func=lambda value: next(item["name"] for item in profiles if item["id"] == value),
            key="camera_profile_manage",
        )
        managed = next(item for item in profiles if item["id"] == profile_to_manage)
        c1, c2 = st.columns(2)
        if c1.button("Disable profile" if managed["enabled"] else "Enable profile", key="camera_profile_toggle"):
            try:
                camera_registry_store.set_camera_enabled(profile_to_manage, not managed["enabled"])
                st.rerun()
            except Exception as exc:
                st.error(f"Could not update camera profile: {str(exc)[:180]}")
        if c2.button("Delete profile", key="camera_profile_delete", disabled=(
            st.session_state.get("local_rtsp_profile_id") == profile_to_manage
        )):
            try:
                camera_registry_store.delete_camera(profile_to_manage)
                st.success("Camera profile deleted from your account.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not delete camera profile: {str(exc)[:180]}")

    monitor = st.session_state.get("local_rtsp_monitor")
    if monitor is None:
        st.info(
            "No camera stream is active in this browser session. Saved camera profiles "
            "belong only to your account. The local app must run on a PC that can reach "
            "the selected camera's LAN."
        )
        return

    camera_name = st.session_state.get("local_rtsp_camera_name", "Site CCTV")
    st.write(f"Connected source: **{camera_name}**")
    if st.button("Stop local CCTV", key="stop_local_rtsp"):
        monitor.close()
        st.session_state.pop("local_rtsp_monitor", None)
        st.session_state.pop("local_rtsp_camera_name", None)
        st.session_state.pop("local_rtsp_profile_id", None)
        st.rerun()

    @st.fragment(run_every="1s")
    def local_rtsp_live_view():
        current = st.session_state.get("local_rtsp_monitor")
        if current is None:
            st.info("Local CCTV stopped.")
            return
        try:
            frame, pending_events, source_status, detector_status = current.next_frame()
            if frame is not None:
                st.image(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), caption=camera_name, use_container_width=True)
            else:
                st.warning(
                    "Waiting for camera frames / reconnecting. "
                    f"Attempts: {source_status.get('reconnect_attempts', 0)}; "
                    f"status: {source_status.get('error') or 'connecting'}"
                )
            for event, evidence_file in pending_events:
                try:
                    _, sync_error = _save_event(event, evidence_file)
                    if sync_error:
                        st.warning(f"Event saved locally; cloud sync issue: {sync_error}")
                except Exception as exc:
                    st.warning(f"Could not save a CCTV event: {type(exc).__name__}")
            a, b, c, d = st.columns(4)
            a.metric("Camera frames", source_status.get("frames_read", 0))
            b.metric("Inference frames", detector_status.get("processed_frames", 0))
            c.metric("Detections", detector_status.get("detections", 0))
            d.metric("Events", detector_status.get("events", 0))
            if detector_status.get("active"):
                st.error("PPE ALERT: " + ", ".join(detector_status["active"]))
            if detector_status.get("error"):
                st.error("Detector error: " + detector_status["error"])
        except Exception as exc:
            st.error(f"Local CCTV monitor error: {type(exc).__name__}")

    local_rtsp_live_view()

def _remote_cctv_feed_panel():
    """Show owner-private site-agent preview frames in the hosted dashboard."""
    st.subheader("Remote CCTV — My Connected Sites")
    st.caption(
        "Site agents publish owner-private annotated JPEG previews over outbound HTTPS. "
        "This is a low-rate near-live preview, not continuous video/audio."
    )

    @st.fragment(run_every="3s")
    def _refresh_remote_frames():
        try:
            items = camera_live_store.list_live_cameras()
        except Exception as exc:
            st.warning(f"Remote CCTV status is unavailable: {str(exc)[:180]}")
            return
        if not items:
            st.info("No remote site agent is publishing yet. Register a camera, then start its site agent.")
            return
        for item in items:
            camera = next(
                (p for p in camera_registry_store.list_cameras() if p["id"] == item["camera_id"]),
                None,
            )
            if camera is None:
                continue
            try:
                seen = datetime.fromisoformat(str(item["last_seen_at"]).replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - seen).total_seconds()
            except Exception:
                age = 999999
            online = item.get("status") == "online" and age <= 20
            with st.container(border=True):
                left, right = st.columns([3, 1])
                left.markdown(f"**{camera['name']}** · {camera.get('site_label') or 'Site not labelled'}")
                right.metric("Agent", "ONLINE" if online else "OFFLINE")
                if online:
                    try:
                        signed_url = camera_live_store.signed_frame_url(item["object_path"])
                        if signed_url:
                            st.image(signed_url, caption=f"Latest PPE frame · updated {int(age)} seconds ago", use_container_width=True)
                        else:
                            st.warning("No preview image is available yet.")
                    except Exception as exc:
                        st.warning(f"Preview could not be loaded: {str(exc)[:160]}")
                else:
                    st.caption("No recent frame received. Check that the site agent and camera PC are running.")
                violations = item.get("active_violations") or []
                if violations:
                    st.error("Active PPE alerts: " + ", ".join(str(v).replace("_", " ") for v in violations))
                else:
                    st.success("No active PPE violations reported in the latest frame.")
                st.caption(f"Published frames: {item.get('frames_published', 0)}")

    _refresh_remote_frames()


def live_monitoring_page():
    st.header("Laptop Webcam Monitoring")
    st.caption("This tab uses the camera connected to the device and browser permissions. IP CCTV/NVR setup is separate in the CCTV tab.")
    registry = USER_DATA_DIR / "cameras" / "browser_cameras.json"
    try:
        cameras = list_cameras(registry)
    except (ValueError, OSError) as exc:
        st.error(f"Could not read camera names: {exc}")
        return
    tracker = st.session_state.get("camera_health_tracker")
    st.dataframe(
        [{"Camera": c["name"], "Location": c.get("location") or "—",
          "Profile": "Active" if c.get("active", True) else "Inactive",
          "Last observed": tracker.state(c["id"]) if tracker else "UNKNOWN",
          "Device": "Configured" if c.get("device_id") else "Browser default"}
         for c in cameras],
        hide_index=True,
    )
    with st.expander("Manage browser cameras"):
        st.caption("Names are local. A device ID is optional and is specific to the browser that supplied it.")
        options = ["NEW"] + [c["id"] for c in cameras]
        names = {c["id"]: c["name"] for c in cameras}
        edit_id = st.selectbox("Camera to edit", options, format_func=lambda x: names.get(x, "Add camera"),
                               key="camera_edit_id")
        existing = next((c for c in cameras if c["id"] == edit_id), {})
        with st.form("camera_registry_form"):
            name = st.text_input("Camera name", value=existing.get("name", ""))
            device = st.text_input("Browser device ID (optional)", value=existing.get("device_id", ""))
            location = st.text_input("Location", value=existing.get("location", ""))
            profile_confidence = st.slider("Default detection confidence", 0.10, 0.90,
                                           float(existing.get("confidence", 0.35)), 0.05)
            sizes = [416, 512, 640]
            profile_size = st.select_slider("Default image size", options=sizes,
                                            value=existing.get("image_size", 640))
            profile_stride = st.select_slider("Default frame stride", options=[1, 2, 3],
                                              value=existing.get("frame_stride", 2))
            active = st.checkbox("Active", value=existing.get("active", True))
            submitted = st.form_submit_button("Save camera")
        if submitted:
            try:
                save_camera(registry, name, device, None if edit_id == "NEW" else edit_id, active,
                            location=location, confidence=profile_confidence, image_size=profile_size,
                            frame_stride=profile_stride)
                st.success("Camera saved.")
                st.rerun()
            except (ValueError, KeyError, OSError) as exc:
                st.error(str(exc))
    active_cameras = {c["id"]: c for c in cameras if c.get("active", True)}
    if not active_cameras:
        if "camera_fleet" in st.session_state:
            st.session_state.camera_fleet.select([])
        st.info("Add or activate a browser camera to begin.")
        return
    if "live_camera_selection" in st.session_state:
        st.session_state["live_camera_selection"] = [
            key for key in st.session_state["live_camera_selection"] if key in active_cameras
        ]
    selected = st.multiselect("Cameras to display", list(active_cameras),
                              default=[next(iter(active_cameras))],
                              format_func=lambda key: active_cameras[key]["name"], key="live_camera_selection")
    if "camera_fleet" not in st.session_state:
        st.session_state.camera_fleet = CameraFleet()
    fleet = st.session_state.camera_fleet
    fleet.select([active_cameras[key] for key in selected])
    for key in list(st.session_state):
        if key.startswith("camera_") and key.endswith("_keep_alive"):
            camera_id = key[len("camera_"):-len("_keep_alive")]
            if camera_id not in selected:
                del st.session_state[key]

    @st.fragment(run_every="2s")
    def fleet_summary():
        rows = fleet.snapshot()
        if not rows:
            st.info("Select at least one camera to monitor.")
            return
        live = [row for row in rows if row["state"] in {"FRESH", "REPEATED_FRAME"}]
        alerting = [row for row in live if row["alerts"]]
        a, b, c = st.columns(3)
        a.metric("Selected cameras", len(rows))
        b.metric("Receiving frames", len(live))
        c.metric("Cameras with PPE alerts", len(alerting))
        st.dataframe(
            [{"Camera": row["name"], "Frame state": row["state"], "Frames": row["frames"],
              "Potential alerts": ", ".join(row["alerts"]) or "—"} for row in rows],
            hide_index=True,
        )

    fleet_summary()
    st.caption("Each stream runs its own detector and consumes CPU. Separate devices require distinct browser device IDs.")
    for camera_id in selected:
        _live_camera_panel(active_cameras[camera_id])


def _build_live_processor(**kwargs):
    """Build the live processor across deployments with older constructor signatures.

    Some cached Streamlit deployments may still load a LivePPEProcessor version
    that predates the evidence_dir argument. Keep evidence in the authenticated
    user's directory even when that older constructor is loaded.
    """
    try:
        return LivePPEProcessor(**kwargs)
    except TypeError as exc:
        if "evidence_dir" not in str(exc) or "unexpected keyword" not in str(exc):
            raise
        legacy_kwargs = dict(kwargs)
        evidence_dir = Path(legacy_kwargs.pop("evidence_dir"))
        processor = LivePPEProcessor(**legacy_kwargs)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        processor.evidence_dir = evidence_dir
        return processor


def _live_camera_panel(camera):
    camera_id = camera["id"]
    camera_name = camera["name"]
    prefix = f"camera_{camera_id}"
    st.subheader(camera_name)
    st.write(
        "Continuously monitor the browser camera. The model draws boxes for every "
        "recognized class; missing-PPE classes trigger immediate on-screen warnings."
    )
    st.info(
        "Use a well-lit scene and keep the full person visible. Browser camera works "
        "on localhost and HTTPS. Direct RTSP/CCTV requires a separate relay."
    )

    confidence = st.slider(
        "Live detection confidence", 0.10, 0.90, float(camera.get("confidence", 0.35)), 0.05,
        key=f"{prefix}_confidence"
    )
    image_size = st.select_slider(
        "Inference image size (higher = more detail, slower on CPU)",
        options=[416, 512, 640],
        value=camera.get("image_size", 640),
        key=f"{prefix}_image_size"
    )
    process_rate = st.select_slider(
        "Process every Nth frame (lower = more frequent, higher CPU use)",
        options=[1, 2, 3],
        value=camera.get("frame_stride", 2),
        key=f"{prefix}_frame_rate"
    )
    class_thresholds = {}
    reports = sorted((ROOT / "outputs" / "evaluation").glob("step5_validation_*.json"), reverse=True)
    if reports:
        use_profile = st.checkbox("Use validation candidate thresholds", value=False,
                                  key=f"{prefix}_threshold_profile")
        if use_profile:
            report = st.selectbox("Validation report", reports, format_func=lambda p: p.name,
                                  key=f"{prefix}_threshold_report")
            try:
                class_thresholds = load_candidate_thresholds(report, MODEL_PATH)
                st.caption("Experimental thresholds from validation images. Human review is required.")
            except (ValueError, KeyError, OSError, TypeError) as exc:
                st.warning(f"Candidate thresholds could not be loaded: {exc}")
    st.caption("Automatic sound alerts are enabled for new PPE incidents; browser autoplay permission may be required.")
    st.info(
        "Browser camera startup requires the Start button and browser permission. "
        "Automatic browser restart is temporarily disabled because the browser may "
        "block programmatic camera starts; manual Start/Stop remains available."
    )
    # Employee identity is manually assigned from the verified local registry.
    # No face recognition or automatic identity matching is performed.
    registry_root = globals().get("USER_DATA_DIR", ROOT)
    registry_file = Path(registry_root) / "private_workers" / "worker_registry.csv"
    try:
        active_workers = [
            worker for worker in list_workers(registry_file)
            if worker.get("active", False)
        ]
    except Exception as exc:
        active_workers = []
        st.warning(f"Worker registry could not be loaded: {exc}")

    worker_options = ["UNKNOWN"] + [worker["employee_id"] for worker in active_workers]
    worker_lookup = {worker["employee_id"]: worker for worker in active_workers}
    selected_worker_id = st.selectbox(
        "Assign verified employee to this live camera session (optional)",
        worker_options,
        format_func=lambda employee_id: (
            "UNKNOWN — no verified identity assigned"
            if employee_id == "UNKNOWN"
            else f"{employee_id} — {worker_lookup[employee_id]['full_name']}"
        ),
        key=f"{prefix}_worker",
    )
    st.caption(
        "Only select an employee when their identity has been independently verified. "
        "Otherwise leave UNKNOWN. This selection labels new live evidence; it does not "
        "identify people automatically."
    )

    try:
        from streamlit_webrtc import webrtc_streamer
    except Exception as exc:
        st.error(f"Live camera component could not load: {exc}")
        return

    ctx = webrtc_streamer(
        key=f"{prefix}_stream",
        video_processor_factory=lambda: _build_live_processor(
            model_path=str(MODEL_PATH),
            project_root=str(ROOT),
            evidence_dir=str(EVIDENCE_DIR),
            max_inference_fps=2.0,
            confidence=confidence,
            image_size=image_size,
            process_every_n_frames=process_rate,
            event_cooldown=15.0,
            worker_id=None if selected_worker_id == "UNKNOWN" else selected_worker_id,
            camera_name=camera_name,
            camera_id=camera_id,
            class_thresholds=class_thresholds,
        ),
        rtc_configuration=_webrtc_rtc_configuration(),
        media_stream_constraints={
            "video": {"deviceId": {"exact": camera["device_id"]}} if camera.get("device_id") else True,
            "audio": False,
        },
        desired_playing_state=None,
        media_toggle_controls=True,
        async_processing=True,
    )

    if "camera_health_tracker" not in st.session_state:
        st.session_state.camera_health_tracker = CameraHealthTracker()

    @st.fragment(run_every="2s")
    def live_status_panel():
        # Streamlit reruns this fragment while the page is open. A state change
        # creates one system alert; repeated disconnected polls do not duplicate it.
        tracker = st.session_state.camera_health_tracker
        processor = ctx.video_processor
        stats = processor.snapshot() if processor is not None else {}
        st.session_state[f"{prefix}_keep_alive"] = bool(ctx.state.playing)
        frame_state = stats.get("frame_health", {}).get("state", "WAITING")
        st.session_state.camera_fleet.observe(camera_id, bool(ctx.state.playing), stats)
        is_playing = bool(ctx.state.playing) and frame_state in {"FRESH", "REPEATED_FRAME"}
        transition = tracker.update(camera_id, camera_name, is_playing)

        if transition and transition.transition == "DISCONNECTED":
            sync_error = _save_system_alert(transition.alert)
            st.error("Camera disconnected/stopped. A HIGH severity system alert was recorded.")
            if sync_error:
                st.warning(sync_error)
            st.cache_data.clear()
        elif transition and transition.transition == "RECONNECTED":
            if transition.related_alert_id:
                try:
                    sync_error = update_alert_status(
                        transition.related_alert_id,
                        "RESOLVED",
                        "System",
                        "Camera stream reconnected.",
                    )
                    if sync_error:
                        st.warning(sync_error)
                except Exception as exc:
                    st.warning(f"Camera reconnected, but its system alert could not be auto-resolved: {exc}")
            st.success("Camera reconnected. Live monitoring is running again.")
            if transition.related_alert_id:
                recovery_error = _save_system_alert(recovery_record(transition))
                if recovery_error:
                    st.warning(recovery_error)
            st.cache_data.clear()

        if processor is None:
            st.session_state[f"{prefix}_audio_previous"] = set()
            if tracker.state(camera_id) == "DISCONNECTED":
                st.warning("Camera is offline or stopped. Select Start and allow browser camera permission.")
            else:
                st.caption("Select Start and allow browser camera permission to begin.")
            return

        pending_events = processor.drain_events()
        sync_errors = []
        saved_now = 0
        for event, evidence_file in pending_events:
            try:
                _, error = _save_event(event, evidence_file)
                saved_now += 1
                if error:
                    sync_errors.append(error)
            except Exception as exc:
                sync_errors.append(str(exc))

        current_alerts = set(stats.get("active_incidents", stats.get("active", [])))
        previous_alerts = st.session_state.get(f"{prefix}_audio_previous", set())
        if current_alerts - previous_alerts:
            # no_helmet is treated as critical; other PPE violations are warnings.
            is_critical = any("no_helmet" in str(item).lower() for item in current_alerts - previous_alerts)
            st.audio(alert_tone("HIGH" if is_critical else "MEDIUM"), format="audio/wav", autoplay=True)
        st.session_state[f"{prefix}_audio_previous"] = current_alerts
        camera_state = tracker.state(camera_id)
        st.caption(f"Camera connection health: {camera_state}")
        frame_health = stats.get("frame_health", {})
        frame_state = frame_health.get("state", "WAITING")
        st.caption(f"Frame freshness: {frame_state}")
        if frame_state == "NO_FRAMES":
            st.warning("No recent camera frames are arriving. Check the live preview and restart the stream if needed.")
        elif frame_state == "REPEATED_FRAME":
            st.warning("The same image has repeated for an extended period. Check whether the feed is frozen or the scene is stationary.")
        a, b, c, d = st.columns(4)
        a.metric("Camera Frames", stats["frames"])
        b.metric("Inference Frames", stats.get("processed_frames", 0))
        c.metric("Model Detections", stats["detections"])
        d.metric("Events Logged", stats["events"])

        if stats["active"]:
            st.error("🚨 LIVE PPE ALERT: " + ", ".join(x.replace("_", " ").upper() for x in stats["active"]))
            st.caption("This warning updates on inference frames; event cooldown does not delay the warning.")
        elif ctx.state.playing and frame_state == "FRESH":
            st.success("Camera running — no missing-PPE class detected in the latest inference frame.")

        if stats.get("classes"):
            st.caption("Classes currently recognized: " + ", ".join(stats["classes"]))
        else:
            st.caption("No model classes detected in the latest inference frame.")
        tracks = stats.get("person_tracks", [])
        if tracks:
            st.caption("Anonymous tracks use box overlap and estimated motion. IDs can change after occlusion.")
            st.dataframe(
                [{"Track": t["track_id"], "Observations": t["observations"],
                  "Associated PPE": ", ".join(t["ppe"]) or "None observed"}
                 for t in tracks],
                hide_index=True,
            )

        if saved_now:
            if sync_errors:
                st.warning(f"{saved_now} event(s) saved locally; cloud sync issue: {sync_errors[0]}")
            elif supabase_store.is_configured():
                st.success(f"{saved_now} live event(s) and evidence synced to Supabase.")
            else:
                st.info(f"{saved_now} live event(s) saved to local backup.")
            st.cache_data.clear()

        if stats["error"]:
            st.error("Live detector error: " + stats["error"])
            try:
                record_error(OPERATIONS_LOG, f"camera:{camera_id}", stats["error"].split(":", 1)[0])
            except OSError:
                pass

    live_status_panel()
    st.caption(
        "Camera health is checked every 2 seconds while this page is open. "
        "A stopped stream or missing frames can create a camera alert. "
        "A resumed stream resolves its related alert. Optional automatic restart requests "
        "depend on browser permissions and the page remaining open."
    )
    st.caption(
        "A warning is shown whenever a missing-PPE class is detected. "
        "Live event logging creates one record per violation category per camera incident; "
        "a new record is allowed after that category has been absent for 60 seconds. "
        "Events remain UNVERIFIED until a human reviewer decides."
    )
    st.warning(
        "Important: this model detects the classes it was trained on. "
        "If hands/gloves are too small, hidden, blurred, or outside the frame, "
        "the model may miss them. A visible Person box does not guarantee glove detection."
    )


def cctv_page():
    st.header("Connect Your IP CCTV / NVR")
    st.caption("This section is separate from Laptop Webcam. Your camera feed and evidence remain private to your signed-in account.")
    with st.container(border=True):
        st.subheader("Before you connect")
        st.markdown("""
1. **Compatible camera:** IP camera or NVR/DVR that provides an RTSP/RTSPS stream. Analog cameras need a compatible DVR.
2. **Same local network:** The PC running the CCTV Connector must reach the camera/NVR on the same router/LAN. If the camera uses Wi-Fi, connect the PC to that same Wi-Fi. If the NVR is wired by Ethernet, the PC may use Wi-Fi on the same router; identical Wi-Fi is not mandatory when both are on the same LAN.
3. **Internet:** The PC needs outbound internet access so it can securely send AI preview frames to your private account. No router port-forwarding is required.
4. **Camera access:** Keep the camera/NVR IP address, RTSP port, channel number and camera login ready. Use a dedicated read-only camera account where supported.
5. **Keep the connector PC on:** The PC must remain powered on and connected while remote monitoring is required.
""")
        st.info("A normal browser tab cannot directly reach a private home/shop CCTV network. A small site connector must run on a PC inside that network. A guided Windows installer recipe and local ONVIF discovery helper are included in the repository; the installer must be built on the Windows site PC before installation.")
    with st.expander("How to find your RTSP stream", expanded=False):
        st.markdown("""
- Check the camera/NVR manufacturer app, web settings or manual for **RTSP** details.
- Common RTSP port is 554, but the manufacturer may use another port.
- For an NVR, choose the correct channel/stream profile (main stream or sub-stream).
- Example format only: rtsp://username:password@192.168.1.50:554/stream-path
- Do not share your camera password or complete RTSP URL in chat or screenshots.
- If RTSP is disabled, enable it in the camera/NVR settings first. Some consumer cameras do not support RTSP.
""")
    _remote_cctv_feed_panel()
    _local_rtsp_panel()
    with st.expander("Connection troubleshooting", expanded=False):
        st.markdown("""
- **Cannot connect:** Confirm camera and connector PC are on the same LAN, the IP address is correct, and RTSP is enabled.
- **Authentication failed:** Recheck the camera username/password; these are different from your Workspace Safety Auditor account.
- **No video / black preview:** Check the RTSP path, NVR channel and stream codec; try the sub-stream if the main stream is too demanding.
- **Agent offline:** Keep the connector running, check internet access, and confirm the PC has not slept or shut down.
- **Privacy:** Camera credentials are entered locally by the connector and are not saved in the cloud. Only AI preview images and detected incident evidence are uploaded to your private account.
""")



# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

def dashboard_page():
    st.header("Safety Overview")
    with st.expander("Recent application errors"):
        try:
            errors = recent_errors(OPERATIONS_LOG)
            if errors:
                st.dataframe(errors, hide_index=True)
            else:
                st.caption("No local application errors recorded.")
        except OSError as exc:
            st.warning(f"Could not read the local error log: {exc}")
    # Keep cloud diagnostics visible even when the event table is empty.
    supabase_diagnostics()
    st.divider()

    df = load_events()
    if df.empty:
        st.warning("No violation events available yet.")
        st.info("Run image/video analysis or live camera monitoring to generate events.")
        return

    df["confidence"] = pd.to_numeric(df["confidence"], errors="coerce")
    df["status"] = df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    if supabase_store.is_configured():
        st.caption("Data source: Supabase cloud database (local CSV retained as backup).")
    else:
        st.caption("Data source: local CSV backup. Add Supabase secrets to enable cloud sync.")

    st.sidebar.header("Dashboard Filters")
    violation_types = sorted(df["violation_type"].dropna().unique())
    selected_types = st.sidebar.multiselect("Violation categories", violation_types, default=violation_types)
    selected_statuses = st.sidebar.multiselect("Review status", STATUSES, default=STATUSES)
    sources = sorted(df["source_type"].dropna().unique())
    selected_sources = st.sidebar.multiselect("Source types", sources, default=sources)
    minimum_confidence = st.sidebar.slider("Minimum confidence", 0.0, 1.0, 0.0, 0.05)
    df["report_day"] = df["processed_at"].map(event_day)
    days = sorted(df["report_day"].dropna().unique())
    date_mask = pd.Series(True, index=df.index)
    if days:
        from datetime import date
        selected_days = st.sidebar.date_input("UTC date range", value=(date.fromisoformat(days[0]),
                                                                     date.fromisoformat(days[-1])),
                                             key="dashboard_date_range")
        if isinstance(selected_days, tuple) and len(selected_days) == 2:
            date_mask = df["report_day"].fillna("").between(selected_days[0].isoformat(), selected_days[1].isoformat())
    filtered = df[
        df["violation_type"].isin(selected_types)
        & df["status"].isin(selected_statuses)
        & df["source_type"].isin(selected_sources)
        & (df["confidence"] >= minimum_confidence)
        & date_mask
    ].copy()

    total, confirmed, pending, false_positive = st.columns(4)
    total.metric("Potential Violations", len(filtered))
    confirmed.metric("Confirmed", int((filtered["status"] == "CONFIRMED").sum()))
    pending.metric("Unverified", int((filtered["status"] == "UNVERIFIED").sum()))
    false_positive.metric("False Positives", int((filtered["status"] == "FALSE_POSITIVE").sum()))

    st.divider()
    st.subheader("Violation Categories")
    categories = [
        ("no_helmet", "Missing Helmet"), ("no_vest", "Missing Vest"),
        ("no_gloves", "Missing Gloves"), ("no_boots", "Missing Boots"),
        ("no_goggle", "Missing Goggles")
    ]
    metrics = st.columns(len(categories))
    for column, (category, label) in zip(metrics, categories):
        column.metric(label, int((filtered["violation_type"] == category).sum()))

    st.divider()
    left, right = st.columns(2)
    with left:
        counts = filtered["violation_type"].value_counts().rename_axis("Violation").reset_index(name="Detections")
        if not counts.empty:
            fig = px.bar(counts, x="Violation", y="Detections", text="Detections", title="Detections by Violation")
            st.plotly_chart(fig, use_container_width=True)
    with right:
        if not filtered.empty:
            fig = px.pie(filtered, names="status", title="Review Status Distribution", hole=0.4)
            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Detection Confidence")
    if not filtered.empty:
        fig = px.histogram(filtered, x="confidence", color="violation_type", nbins=15)
        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Potential Violation Event History")
    display_columns = [
        col for col in [
            "event_id", "processed_at", "source_image", "violation_type",
            "confidence", "status", "source_type"
        ] if col in filtered.columns
    ]
    display = filtered[display_columns].copy()
    if "confidence" in display.columns:
        display["confidence"] = (display["confidence"] * 100).round(2).astype(str) + "%"
    st.dataframe(display, use_container_width=True, hide_index=True)
    if not filtered.empty:
        csv_data = filtered.to_csv(index=False).encode("utf-8")
        st.download_button("Download Dashboard Report", csv_data, "safety_dashboard_report.csv", "text/csv")


# --------------------------------------------------
# EVIDENCE REVIEW
# --------------------------------------------------

def evidence_review_page():
    st.header("Human Verification")
    df = load_events()
    if df.empty:
        st.info("No violation events available for review.")
        return

    df["status"] = df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    inventory = evidence_inventory(df.to_dict("records"), ROOT)
    with st.expander("Evidence inventory"):
        inventory_df = pd.DataFrame(inventory)
        for column, (label, state) in zip(st.columns(3), [
            ("Available locally", "LOCAL_AVAILABLE"), ("Not local", "NOT_LOCAL"), ("No reference", "NO_REFERENCE")
        ]):
            column.metric(label, int((inventory_df["state"] == state).sum()))
        st.caption("Not local may include cloud references. Cloud availability is not checked here.")
        st.dataframe(inventory_df, hide_index=True)
        st.download_button("Download evidence inventory", inventory_df.to_csv(index=False).encode("utf-8"),
                           "evidence_inventory.csv", "text/csv", key="evidence_inventory_download")
    queue = st.selectbox("Review queue", ["Unverified", "All", "Confirmed", "False positive"], key="review_queue")
    wanted = {"Unverified": "UNVERIFIED", "Confirmed": "CONFIRMED", "False positive": "FALSE_POSITIVE"}
    if queue in wanted:
        df = df[df["status"] == wanted[queue]]
    if df.empty:
        st.info("No events in this queue. Select All to view other decisions.")
        return
    df = df.sort_values("processed_at", ascending=False, na_position="last")
    event_ids = df["event_id"].astype(str).tolist()
    event_id = st.selectbox("Select event", event_ids)
    event = df[df["event_id"].astype(str) == event_id].iloc[0]

    col1, col2 = st.columns(2)
    with col1:
        st.write(f"**Event:** {event['event_id']}")
        st.write(f"**Violation:** {event['violation_type']}")
        confidence_value = pd.to_numeric(event["confidence"], errors="coerce")
        st.write(f"**Confidence:** {confidence_value:.2%}" if pd.notna(confidence_value) else "**Confidence:** unavailable")
        st.write(f"**Source:** {event.get('source_type', 'unknown')}")
        st.write(f"**Current status:** {event['status']}")

        current_status = event["status"] if event["status"] in STATUSES else "UNVERIFIED"
        new_status = st.selectbox("Reviewer decision", STATUSES, index=STATUSES.index(current_status), key=f"review_{event_id}")
        reviewer = st.text_input("Reviewer label", value="Reviewer", key=f"reviewer_{event_id}")
        note = st.text_area("Review note (optional)", key=f"review_note_{event_id}")
        if st.button("Save Review Decision", key="save_review"):
            try:
                warning = save_status(event_id, new_status, reviewer, note)
                if warning:
                    st.warning(warning)
                else:
                    st.success("Review decision saved.")
                    st.rerun()
            except Exception as exc:
                st.error(f"Could not save review decision: {exc}")
        try:
            history = action_history(REVIEW_HISTORY_FILE, event_id)
            if history:
                with st.expander("Review history"):
                    st.dataframe(history, hide_index=True)
        except OSError as exc:
            st.warning(f"Could not read review history: {exc}")
    with col2:
        _show_event_evidence(event)




# --------------------------------------------------
# WORKER REGISTRY
# --------------------------------------------------

def worker_registry_page():
    st.header("Worker Registry")
    st.caption(
        "Local employee directory. Registration does not identify a person automatically "
        "in camera footage; employee IDs must only be assigned after a verified match."
    )
    registry_root = globals().get("USER_DATA_DIR", ROOT)
    registry_file = Path(registry_root) / "private_workers" / "worker_registry.csv"
    try:
        workers = list_workers(registry_file)
    except (OSError, csv.Error) as exc:
        st.error(f"Could not read worker registry: {exc}")
        return
    lookup = {w["employee_id"]: w for w in workers}
    mode = st.radio("Registry action", ["Register", "Update"], horizontal=True, key="worker_action")
    editing = None
    if mode == "Update":
        if lookup:
            editing = st.selectbox("Worker to update", list(lookup), key="worker_edit_id")
        else:
            st.info("Register a worker before updating a profile.")
            mode = "Register"
    profile = lookup.get(editing, {})

    with st.form(f"worker_registration_form_{editing or 'new'}"):
        st.subheader("Register or update worker")
        employee_id = st.text_input("Employee ID", value=editing or "", disabled=bool(editing),
                                    placeholder="EMP024").strip().upper()
        full_name = st.text_input("Full name", value=profile.get("full_name", ""))
        department = st.text_input("Department (optional)", value=profile.get("department", ""))
        submitted = st.form_submit_button("Save Worker")
        if submitted:
            try:
                if not editing and employee_id in lookup:
                    raise ValueError("This employee ID already exists. Select Update to edit it.")
                save_worker(registry_file, employee_id, full_name, department)
                st.success(f"Worker {employee_id} saved.")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not save worker: {exc}")

    if not workers:
        st.info("No workers registered yet.")
        return

    st.subheader("Registered workers")
    a, b, c = st.columns(3)
    a.metric("Registered", len(workers))
    b.metric("Active", sum(w["active"] for w in workers))
    c.metric("Inactive", sum(not w["active"] for w in workers))
    query = st.text_input("Search ID, name or department", key="worker_search").strip().casefold()
    status_filter = st.selectbox("Worker status filter", ["All", "Active", "Inactive"], key="worker_filter")
    shown = [w for w in workers if
             (not query or query in " ".join(str(w[k]) for k in ("employee_id", "full_name", "department")).casefold())
             and (status_filter == "All" or w["active"] == (status_filter == "Active"))]
    st.dataframe(
        [{
            "Employee ID": w["employee_id"],
            "Full Name": w["full_name"],
            "Department": w["department"],
            "Status": "Active" if w["active"] else "Inactive",
            "Created": w["created_at"],
        } for w in shown],
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Worker status")
    selected_id = st.selectbox(
        "Select employee",
        [w["employee_id"] for w in workers],
        format_func=lambda value: next(
            f"{value} — {next(w['full_name'] for w in workers if w['employee_id'] == value)}"
            for _ in [0]
        ),
        key="worker_status_select",
    )
    selected_worker = next(w for w in workers if w["employee_id"] == selected_id)
    action_label = "Deactivate worker" if selected_worker["active"] else "Reactivate worker"
    if st.button(action_label, key="toggle_worker_active"):
        try:
            set_worker_active(registry_file, selected_id, not selected_worker["active"])
            st.success(f"{selected_id} status updated.")
            st.rerun()
        except Exception as exc:
            st.error(f"Could not update worker status: {exc}")

    st.caption("Worker records are stored in this signed-in account’s isolated workspace.")


def reports_page():
    st.header("Reports and Analytics")
    df = load_events().copy()
    if df.empty:
        st.info("No observations are available for reporting.")
        return
    df["report_day"] = df["processed_at"].map(event_day)
    valid_days = sorted(df["report_day"].dropna().unique())
    if valid_days:
        from datetime import date
        start, end = st.columns(2)
        first = start.date_input("From (UTC)", value=date.fromisoformat(valid_days[0]), key="report_from")
        last = end.date_input("Through (UTC)", value=date.fromisoformat(valid_days[-1]), key="report_to")
        if first > last:
            st.error("The start date must be on or before the end date.")
            return
        df = df[df["report_day"].fillna("").between(first.isoformat(), last.isoformat())]
    statuses = sorted(df["status"].dropna().unique())
    selected = st.multiselect("Review statuses", statuses, default=statuses, key="report_status")
    df = df[df["status"].isin(selected)]
    source_options = sorted(df["source_type"].dropna().unique())
    selected_sources = st.multiselect("Report sources", source_options, default=source_options, key="report_sources")
    df = df[df["source_type"].isin(selected_sources)]
    summary = summarize_events(df.to_dict("records"))
    a, b, c, d = st.columns(4)
    a.metric("Observations", summary["total"])
    b.metric("Confirmed", summary["statuses"].get("CONFIRMED", 0))
    c.metric("Unverified", summary["statuses"].get("UNVERIFIED", 0))
    d.metric("Review coverage", f"{summary['review_coverage']:.1%}")
    if df.empty:
        st.info("No observations match these filters.")
        return
    if summary["days"]:
        st.subheader("Observations by UTC day")
        st.line_chart(pd.DataFrame.from_dict(summary["days"], orient="index", columns=["Observations"]))
    st.subheader("Observations by category")
    st.bar_chart(pd.DataFrame.from_dict(summary["categories"], orient="index", columns=["Observations"]))
    st.subheader("Observations by source")
    source_summary = pd.DataFrame.from_dict(summary["sources"], orient="index", columns=["Observations"])
    st.bar_chart(source_summary)
    st.download_button("Download source summary", source_summary.to_csv(index_label="source_type").encode("utf-8"),
                       "ppe_source_summary.csv", "text/csv", key="download_source_summary")
    st.caption("Counts represent recorded observations. Unverified detections require human review.")
    st.download_button("Download filtered report", df.to_csv(index=False).encode("utf-8"),
                       "ppe_observations.csv", "text/csv", key="download_report")


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

st.title("🦺 Workspace Safety Auditor")
st.caption("AI-powered PPE detection and safety monitoring")
sync_queue_panel()
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs([
    "📊 Dashboard", "🖼️ Image Detection", "🎥 Video Analysis",
    "📷 Laptop Webcam", "📡 CCTV", "🔍 Evidence Review", "👷 Worker Registry", "🚨 Alert Center", "📈 Reports"
], key="workspace_tabs", on_change="rerun")

if tab1.open:
    with tab1:
        dashboard_page()
if tab2.open:
    with tab2:
        image_detection_page()
if tab3.open:
    with tab3:
        video_analysis_page()
live_running = any(str(key).startswith("camera_") and str(key).endswith("_keep_alive") and value is True
                   for key, value in st.session_state.items())
if tab4.open or live_running:
    with tab4:
        live_monitoring_page()
if tab5.open:
    with tab5:
        cctv_page()
if tab6.open:
    with tab6:
        evidence_review_page()
if tab7.open:
    with tab7:
        worker_registry_page()
if tab8.open:
    with tab8:
        alert_center_page()
if tab9.open:
    with tab9:
        reports_page()

st.divider()
st.caption(
    "AI-generated potential detections require human verification. "
    "Laptop Webcam and IP CCTV/NVR are separate monitoring options. "
    "Remote CCTV currently uses a site-side connector and near-live image previews."
)
