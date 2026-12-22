
from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
import csv
import uuid
import sys

import cv2
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from PIL import Image
from ultralytics import YOLO

# Resolve src/ as the import root.
SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from storage import supabase_store


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "models" / "best.pt"
EVENTS_FILE = ROOT / "outputs" / "violations" / "violation_events.csv"
EVIDENCE_DIR = ROOT / "outputs" / "violations" / "evidence"
IMAGE_OUTPUT = ROOT / "outputs" / "streamlit_images"
VIDEO_OUTPUT = ROOT / "outputs" / "streamlit_videos"

STATUSES = ["UNVERIFIED", "CONFIRMED", "FALSE_POSITIVE"]
VIOLATION_CLASSES = {"no_helmet", "no_gloves", "no_boots", "no_vest"}
CONFIDENCE_THRESHOLD = 0.50

EVENT_COLUMNS = [
    "event_id", "processed_at", "source_image", "violation_type",
    "confidence", "evidence_path", "status", "source_type"
]

st.set_page_config(
    page_title="Workspace Safety Auditor",
    page_icon="🦺",
    layout="wide"
)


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
            df[column] = None

    df["status"] = (
        df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    )
    df["confidence"] = pd.to_numeric(
        df["confidence"], errors="coerce"
    )
    return df


@st.cache_data(ttl=15, show_spinner=False)
def load_events():
    """Load cloud events first, then use the local CSV as fallback."""
    if supabase_store.is_configured():
        try:
            cloud_events = supabase_store.fetch_events()

            if cloud_events:
                return _normalise_events(cloud_events)

            # Do not silently hide local backup data when cloud is empty.
            if EVENTS_FILE.exists():
                local = pd.read_csv(EVENTS_FILE)
                if not local.empty:
                    return _normalise_events(
                        local.to_dict("records")
                    )

            return _normalise_events([])

        except Exception as exc:
            st.error(
                "Supabase event fetch failed. "
                f"Details: {type(exc).__name__}: {exc}"
            )

    if not EVENTS_FILE.exists():
        return _normalise_events([])

    try:
        return _normalise_events(
            pd.read_csv(EVENTS_FILE).to_dict("records")
        )
    except Exception as exc:
        st.error(f"Could not read local event CSV: {exc}")
        return _normalise_events([])


def _append_local_event(event: dict):
    EVENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    exists = EVENTS_FILE.exists()

    with EVENTS_FILE.open(
        "a", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=EVENT_COLUMNS
        )

        if not exists or EVENTS_FILE.stat().st_size == 0:
            writer.writeheader()

        writer.writerow({
            key: event.get(key) for key in EVENT_COLUMNS
        })


def _save_event(event: dict, local_evidence_path: Path):
    """Keep a local backup and sync to Supabase."""
    _append_local_event(event)

    if supabase_store.is_configured():
        try:
            supabase_store.save_event(
                event,
                local_evidence_path=str(local_evidence_path)
            )
            return True, None
        except Exception as exc:
            return False, str(exc)

    return False, "Supabase is not configured; event was saved locally."


def save_status(event_id, new_status):
    if new_status not in STATUSES:
        raise ValueError("Invalid review status.")

    if EVENTS_FILE.exists():
        df = pd.read_csv(EVENTS_FILE)

        if not df.empty and "event_id" in df.columns:
            df.loc[
                df["event_id"].astype(str) == str(event_id),
                "status"
            ] = new_status

            df.to_csv(EVENTS_FILE, index=False)

    if supabase_store.is_configured():
        supabase_store.update_event_status(
            str(event_id), new_status
        )

    st.cache_data.clear()


def get_violation_counts(results, model):
    counts = {}

    for box in results.boxes:
        class_id = int(box.cls[0].item())
        class_name = model.names[class_id]

        if class_name in VIOLATION_CLASSES:
            counts[class_name] = counts.get(class_name, 0) + 1

    return counts


def _record_detection_events(
    results,
    model,
    annotated_bgr,
    source_type: str,
    source_label: str,
    timestamp_seconds: float | None = None
):
    """Create one reviewable event per detected PPE violation."""
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    created = 0
    sync_errors = []

    for box in results.boxes:
        class_id = int(box.cls[0].item())
        class_name = model.names[class_id]
        score = float(box.conf[0].item())

        if class_name not in VIOLATION_CLASSES:
            continue

        event_id = (
            f"{source_type.upper()}-{uuid.uuid4().hex[:12].upper()}"
        )
        evidence_file = EVIDENCE_DIR / f"{event_id}.jpg"

        if not cv2.imwrite(str(evidence_file), annotated_bgr):
            continue

        now = datetime.now(timezone.utc).isoformat()

        event = {
            "event_id": event_id,
            "processed_at": now,
            "source_image": source_label,
            "violation_type": class_name,
            "confidence": score,
            "evidence_path": str(
                evidence_file.relative_to(ROOT)
            ).replace("\\", "/"),
            "status": "UNVERIFIED",
            "source_type": source_type,
        }

        if timestamp_seconds is not None:
            event["source_image"] = (
                f"{source_label} @ {timestamp_seconds:.2f}s"
            )

        _, error = _save_event(event, evidence_file)

        if error:
            sync_errors.append(error)

        created += 1

    return created, sync_errors


def _show_sync_result(created: int, errors: list[str]):
    if not created:
        return

    if not supabase_store.is_configured():
        st.info(
            f"{created} event(s) saved to local CSV/evidence backup."
        )
    elif errors:
        st.warning(
            f"{created} event(s) saved locally; some Supabase syncs "
            f"failed. First error: {errors[0]}"
        )
    else:
        st.success(
            f"{created} event(s) and evidence synced to Supabase."
        )


def _show_event_evidence(event):
    evidence_value = event.get("evidence_path")

    if not evidence_value:
        st.error("No evidence path is stored for this event.")
        return

    evidence_text = str(evidence_value)

    if not Path(evidence_text).is_absolute():
        local_candidate = ROOT / evidence_text

        if local_candidate.is_file():
            st.image(
                str(local_candidate),
                caption="Detection evidence",
                use_container_width=True
            )
            return

    if supabase_store.is_configured():
        try:
            signed_url = (
                supabase_store.create_signed_evidence_url(
                    evidence_text
                )
            )

            if signed_url:
                st.image(
                    signed_url,
                    caption="Private Supabase evidence",
                    use_container_width=True
                )
                return

        except Exception as exc:
            st.warning(
                f"Could not retrieve private cloud evidence: {exc}"
            )

    candidate = Path(evidence_text)

    if not candidate.is_absolute():
        candidate = ROOT / candidate

    if candidate.is_file():
        st.image(
            str(candidate),
            caption="Detection evidence",
            use_container_width=True
        )
    else:
        st.error(
            "Evidence image not found locally or in Supabase Storage."
        )


# --------------------------------------------------
# SUPABASE DIAGNOSTICS
# --------------------------------------------------

def supabase_diagnostics():
    st.subheader("Cloud Database Connection")

    if not st.button(
        "Refresh Database Diagnostics",
        key="refresh_supabase"
    ):
        pass
    else:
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
        "Available"
        if result["url_configured"] and result["key_configured"]
        else "Missing"
    )

    col2.metric(
        "Database Connection",
        "Connected" if result["connection_ok"] else "Failed"
    )

    col3.metric(
        "Database Records",
        result["event_count"]
    )

    st.caption(
        f"Supabase project: {result['project_host']} | "
        f"Storage bucket: {result['bucket']}"
    )

    if result["error"]:
        st.error(f"Database diagnostic error: {result['error']}")

    elif result["connection_ok"]:
        st.success(
            "Supabase database query succeeded. "
            f"Exact visible record count: {result['event_count']}."
        )

        if result["event_count"] == 0:
            st.warning(
                "The connected database returned zero visible records. "
                "Check that the configured project is the project "
                "containing your existing violation_events records."
            )


# --------------------------------------------------
# IMAGE DETECTION
# --------------------------------------------------

def image_detection_page():
    st.header("Image PPE Detection")
    st.write(
        "Upload a construction-site image to detect workers "
        "and potential missing PPE."
    )

    uploaded_image = st.file_uploader(
        "Upload image",
        type=["jpg", "jpeg", "png"],
        key="image_upload"
    )

    confidence = st.slider(
        "Detection confidence",
        0.10, 0.90, 0.50, 0.05,
        key="image_confidence"
    )

    if uploaded_image is None:
        return

    image = Image.open(uploaded_image).convert("RGB")
    st.image(
        image,
        caption="Uploaded image",
        use_container_width=True
    )

    if st.button("Run PPE Detection", key="run_image"):
        with st.spinner("Analyzing image..."):
            model = load_model()
            image_array = np.array(image)

            results = model.predict(
                source=image_array,
                imgsz=416,
                conf=confidence,
                device="cpu",
                verbose=False
            )[0]

            annotated = results.plot()

            IMAGE_OUTPUT.mkdir(parents=True, exist_ok=True)
            output_path = IMAGE_OUTPUT / (
                f"image_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.jpg"
            )

            cv2.imwrite(str(output_path), annotated)

            counts = get_violation_counts(results, model)

            created, errors = _record_detection_events(
                results,
                model,
                annotated,
                "image",
                uploaded_image.name
            )

        st.success("Image analysis completed!")

        st.subheader("Detection Results")

        st.image(
            cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB),
            caption="Annotated PPE detection",
            use_container_width=True
        )

        total_violations = sum(counts.values())

        col1, col2, col3 = st.columns(3)
        col1.metric("Potential Violations", total_violations)
        col2.metric("Total Detections", len(results.boxes))
        col3.metric("Events Logged", created)

        if counts:
            st.write("**Potential violation categories:**")
            st.json(counts)
        else:
            st.info("No potential PPE violations detected.")

        _show_sync_result(created, errors)

        with open(output_path, "rb") as file:
            st.download_button(
                "Download Annotated Image",
                data=file,
                file_name=output_path.name,
                mime="image/jpeg"
            )

        st.cache_data.clear()


# --------------------------------------------------
# VIDEO ANALYSIS
# --------------------------------------------------

def video_analysis_page():
    st.header("Video PPE Analysis")
    st.write(
        "Upload a recorded video to analyze PPE detections frame by frame."
    )

    uploaded_video = st.file_uploader(
        "Upload video",
        type=["mp4", "avi", "mov"],
        key="video_upload"
    )

    confidence = st.slider(
        "Detection confidence",
        0.10, 0.90, 0.50, 0.05,
        key="video_confidence"
    )

    if uploaded_video is None:
        st.info("Upload a video to begin analysis.")
        return

    st.video(uploaded_video)

    if not st.button("Analyze Video", key="run_video"):
        return

    VIDEO_OUTPUT.mkdir(parents=True, exist_ok=True)

    extension = Path(uploaded_video.name).suffix.lower()

    if extension not in [".mp4", ".avi", ".mov"]:
        st.error("Unsupported video format.")
        return

    input_path = VIDEO_OUTPUT / f"uploaded_input_video{extension}"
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

    output_path = VIDEO_OUTPUT / "annotated_output.mp4"
    csv_path = VIDEO_OUTPUT / "video_violations.csv"

    writer = cv2.VideoWriter(
        str(output_path),
        cv2.VideoWriter_fourcc(*"mp4v"),
        fps,
        (width, height)
    )

    if not writer.isOpened():
        capture.release()
        st.error("Could not create output video.")
        return

    model = load_model()

    frame_count = 0
    detection_count = 0
    violation_count = 0
    category_counts = {}
    total_events = 0
    sync_errors = []

    progress = st.progress(0)
    status = st.empty()

    try:
        with csv_path.open(
            "w", newline="", encoding="utf-8"
        ) as file:
            csv_writer = csv.writer(file)

            csv_writer.writerow([
                "frame",
                "timestamp_seconds",
                "violation_type",
                "confidence",
                "review_status"
            ])

            while True:
                success, frame = capture.read()

                if not success:
                    break

                frame_count += 1

                results = model.predict(
                    source=frame,
                    imgsz=416,
                    conf=confidence,
                    device="cpu",
                    verbose=False
                )[0]

                annotated = results.plot()
                detection_count += len(results.boxes)

                for box in results.boxes:
                    class_id = int(box.cls[0].item())
                    class_name = model.names[class_id]
                    score = float(box.conf[0].item())

                    if class_name in VIOLATION_CLASSES:
                        violation_count += 1

                        category_counts[class_name] = (
                            category_counts.get(class_name, 0) + 1
                        )

                        csv_writer.writerow([
                            frame_count,
                            round((frame_count - 1) / fps, 2),
                            class_name,
                            round(score, 4),
                            "UNVERIFIED"
                        ])

                if len(results.boxes):
                    created, errors = _record_detection_events(
                        results,
                        model,
                        annotated,
                        "video",
                        uploaded_video.name,
                        (frame_count - 1) / fps
                    )

                    total_events += created
                    sync_errors.extend(errors)

                writer.write(annotated)

                if frame_count % 5 == 0 or frame_count == total_frames:
                    percentage = (
                        min(frame_count / total_frames, 1.0)
                        if total_frames > 0 else 0
                    )

                    progress.progress(percentage)
                    status.write(f"Processed {frame_count} frames")

    finally:
        capture.release()
        writer.release()

    st.success("Video analysis completed!")

    st.subheader("Video Analysis Results")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Frames Processed", frame_count)
    col2.metric("Total Detections", detection_count)
    col3.metric("Potential Violations", violation_count)
    col4.metric("Events Logged", total_events)

    if category_counts:
        st.write("**Violation categories:**")
        st.json(category_counts)
    else:
        st.info("No potential PPE violations detected.")

    _show_sync_result(total_events, sync_errors)

    st.subheader("Annotated Output Video")
    st.video(str(output_path))

    with csv_path.open("rb") as file:
        st.download_button(
            "Download Violation CSV",
            data=file.read(),
            file_name="video_violations.csv",
            mime="text/csv"
        )

    st.cache_data.clear()


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

def dashboard_page():
    st.header("Safety Overview")

    # Show diagnostics before loading the dashboard records.
    supabase_diagnostics()

    st.divider()

    df = load_events()

    if df.empty:
        st.warning("No violation events available in the dashboard.")

        st.info(
            "Check the database diagnostics above. "
            "If Supabase reports records but the dashboard is empty, "
            "the event fetch needs investigation."
        )

        if EVENTS_FILE.exists():
            st.caption(
                "A local CSV backup exists, but it may also be empty."
            )

        return

    df["confidence"] = pd.to_numeric(
        df["confidence"], errors="coerce"
    )

    df["status"] = (
        df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    )

    if supabase_store.is_configured():
        st.caption(
            "Data source: Supabase cloud database "
            "(local CSV retained as backup)."
        )
    else:
        st.caption("Data source: local CSV backup.")

    st.sidebar.header("Dashboard Filters")

    violation_types = sorted(
        df["violation_type"].dropna().unique()
    )

    selected_types = st.sidebar.multiselect(
        "Violation categories",
        violation_types,
        default=violation_types
    )

    selected_statuses = st.sidebar.multiselect(
        "Review status",
        STATUSES,
        default=STATUSES
    )

    minimum_confidence = st.sidebar.slider(
        "Minimum confidence",
        0.50, 1.00, 0.50, 0.05
    )

    filtered = df[
        df["violation_type"].isin(selected_types)
        & df["status"].isin(selected_statuses)
        & (df["confidence"] >= minimum_confidence)
    ].copy()

    total, confirmed, pending, false_positive = st.columns(4)

    total.metric("Potential Violations", len(filtered))

    confirmed.metric(
        "Confirmed",
        int((filtered["status"] == "CONFIRMED").sum())
    )

    pending.metric(
        "Unverified",
        int((filtered["status"] == "UNVERIFIED").sum())
    )

    false_positive.metric(
        "False Positives",
        int((filtered["status"] == "FALSE_POSITIVE").sum())
    )

    st.divider()
    st.subheader("Violation Categories")

    categories = [
        ("no_helmet", "Missing Helmet"),
        ("no_vest", "Missing Vest"),
        ("no_gloves", "Missing Gloves"),
        ("no_boots", "Missing Boots")
    ]

    metrics = st.columns(4)

    for column, (category, label) in zip(metrics, categories):
        column.metric(
            label,
            int((filtered["violation_type"] == category).sum())
        )

    st.divider()

    left, right = st.columns(2)

    with left:
        counts = (
            filtered["violation_type"]
            .value_counts()
            .rename_axis("Violation")
            .reset_index(name="Detections")
        )

        if not counts.empty:
            fig = px.bar(
                counts,
                x="Violation",
                y="Detections",
                text="Detections",
                title="Detections by Violation"
            )

            st.plotly_chart(fig, use_container_width=True)

    with right:
        if not filtered.empty:
            fig = px.pie(
                filtered,
                names="status",
                title="Review Status Distribution",
                hole=0.4
            )

            st.plotly_chart(fig, use_container_width=True)

    st.subheader("Detection Confidence")

    if not filtered.empty:
        fig = px.histogram(
            filtered,
            x="confidence",
            color="violation_type",
            nbins=15
        )

        st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("Potential Violation Event History")

    display_columns = [
        col for col in [
            "event_id",
            "processed_at",
            "source_image",
            "violation_type",
            "confidence",
            "status",
            "source_type"
        ] if col in filtered.columns
    ]

    display = filtered[display_columns].copy()

    if "confidence" in display.columns:
        display["confidence"] = (
            display["confidence"] * 100
        ).round(2).astype(str) + "%"

    st.dataframe(
        display,
        use_container_width=True,
        hide_index=True
    )

    if not filtered.empty:
        csv_data = filtered.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Dashboard Report",
            csv_data,
            "safety_dashboard_report.csv",
            "text/csv"
        )


# --------------------------------------------------
# EVIDENCE REVIEW
# --------------------------------------------------

def evidence_review_page():
    st.header("Human Verification")

    df = load_events()

    if df.empty:
        st.info("No violation events available for review.")
        return

    df["status"] = (
        df["status"].fillna("UNVERIFIED").astype(str).str.upper()
    )

    df = df.sort_values(
        "processed_at",
        ascending=False,
        na_position="last"
    )

    event_ids = df["event_id"].astype(str).tolist()

    event_id = st.selectbox("Select event", event_ids)

    event = df[
        df["event_id"].astype(str) == event_id
    ].iloc[0]

    col1, col2 = st.columns(2)

    with col1:
        st.write(f"**Event:** {event['event_id']}")
        st.write(f"**Violation:** {event['violation_type']}")

        confidence_value = pd.to_numeric(
            event["confidence"], errors="coerce"
        )

        st.write(
            f"**Confidence:** {confidence_value:.2%}"
            if pd.notna(confidence_value)
            else "**Confidence:** unavailable"
        )

        st.write(
            f"**Source:** {event.get('source_type', 'unknown')}"
        )

        st.write(f"**Current status:** {event['status']}")

        current_status = (
            event["status"]
            if event["status"] in STATUSES
            else "UNVERIFIED"
        )

        new_status = st.selectbox(
            "Reviewer decision",
            STATUSES,
            index=STATUSES.index(current_status),
            key=f"review_{event_id}"
        )

        if st.button(
            "Save Review Decision",
            key="save_review"
        ):
            try:
                save_status(event_id, new_status)
                st.success("Review decision saved.")
                st.rerun()

            except Exception as exc:
                st.error(
                    f"Could not save review decision: {exc}"
                )

    with col2:
        _show_event_evidence(event)


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

st.title("🦺 Workspace Safety Auditor")
st.caption("AI-powered PPE detection and safety monitoring")

tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Dashboard",
    "🖼️ Image Detection",
    "🎥 Video Analysis",
    "🔍 Evidence Review"
])

with tab1:
    dashboard_page()

with tab2:
    image_detection_page()

with tab3:
    video_analysis_page()

with tab4:
    evidence_review_page()

st.divider()

st.caption(
    "AI-generated potential detections require human verification. "
    "Uploaded image and video analysis are supported. "
    "Continuous live webcam/CCTV integration is still pending."
)
