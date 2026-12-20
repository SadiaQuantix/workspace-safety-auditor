from pathlib import Path
from datetime import datetime
import csv

import cv2
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from PIL import Image
from ultralytics import YOLO


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

# Load the trained model from the dedicated models folder.
MODEL_PATH = ROOT / "models" / "best.pt"

EVENTS_FILE = ROOT / "outputs" / "violations" / "violation_events.csv"

IMAGE_OUTPUT = ROOT / "outputs" / "streamlit_images"
VIDEO_OUTPUT = ROOT / "outputs" / "streamlit_videos"

STATUSES = ["UNVERIFIED", "CONFIRMED", "FALSE_POSITIVE"]

VIOLATION_CLASSES = {
    "no_helmet",
    "no_gloves",
    "no_boots",
    "no_vest",
}

CONFIDENCE_THRESHOLD = 0.50


st.set_page_config(
    page_title="Workspace Safety Auditor",
    page_icon="🦺",
    layout="wide"
)


# --------------------------------------------------
# MODEL AND DATA FUNCTIONS
# --------------------------------------------------

@st.cache_resource
def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Trained model not found: {MODEL_PATH}"
        )

    return YOLO(str(MODEL_PATH))


@st.cache_data
def load_events():
    if not EVENTS_FILE.exists():
        return pd.DataFrame()

    return pd.read_csv(EVENTS_FILE)


def save_status(event_id, new_status):
    df = pd.read_csv(EVENTS_FILE)

    df.loc[df["event_id"] == event_id, "status"] = new_status

    df.to_csv(EVENTS_FILE, index=False)

    st.cache_data.clear()


def get_violation_counts(results, model):
    counts = {}

    for box in results.boxes:
        class_id = int(box.cls[0].item())
        class_name = model.names[class_id]

        if class_name in VIOLATION_CLASSES:
            counts[class_name] = counts.get(class_name, 0) + 1

    return counts


# --------------------------------------------------
# IMAGE DETECTION
# --------------------------------------------------

def image_detection_page():

    st.header("Image PPE Detection")

    st.write(
        "Upload a construction-site image to detect "
        "workers and potential missing PPE."
    )

    uploaded_image = st.file_uploader(
        "Upload image",
        type=["jpg", "jpeg", "png"],
        key="image_upload"
    )

    confidence = st.slider(
        "Detection confidence",
        0.10,
        0.90,
        0.50,
        0.05,
        key="image_confidence"
    )

    if uploaded_image is not None:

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

                output_path = (
                    IMAGE_OUTPUT
                    / f"image_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                )

                cv2.imwrite(str(output_path), annotated)

                counts = get_violation_counts(results, model)

            st.success("Image analysis completed!")

            st.subheader("Detection Results")

            st.image(
                cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB),
                caption="Annotated PPE detection",
                use_container_width=True
            )

            total_violations = sum(counts.values())

            col1, col2 = st.columns(2)

            col1.metric("Potential Violations", total_violations)
            col2.metric("Total Detections", len(results.boxes))

            if counts:
                st.write("**Potential violation categories:**")
                st.json(counts)
            else:
                st.info("No potential PPE violations detected.")

            with open(output_path, "rb") as file:
                st.download_button(
                    "Download Annotated Image",
                    data=file,
                    file_name=output_path.name,
                    mime="image/jpeg"
                )


# --------------------------------------------------
# VIDEO ANALYSIS
# --------------------------------------------------

def video_analysis_page():

    st.header("Video PPE Analysis")

    st.write(
        "Upload a recorded video to analyze PPE detections "
        "frame by frame."
    )

    uploaded_video = st.file_uploader(
        "Upload video",
        type=["mp4", "avi", "mov"],
        key="video_upload"
    )

    confidence = st.slider(
        "Detection confidence",
        0.10,
        0.90,
        0.50,
        0.05,
        key="video_confidence"
    )

    if uploaded_video is None:
        st.info("Upload a video to begin analysis.")
        return

    st.video(uploaded_video)

    if st.button("Analyze Video", key="run_video"):

        VIDEO_OUTPUT.mkdir(parents=True, exist_ok=True)

        input_path = VIDEO_OUTPUT / "uploaded_input_video"

        extension = Path(uploaded_video.name).suffix.lower()

        if extension not in [".mp4", ".avi", ".mov"]:
            st.error("Unsupported video format.")
            return

        input_path = input_path.with_suffix(extension)

        with open(input_path, "wb") as file:
            file.write(uploaded_video.getbuffer())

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

                    writer.write(annotated)

                    if frame_count % 5 == 0 or frame_count == total_frames:

                        percentage = (
                            min(frame_count / total_frames, 1.0)
                            if total_frames > 0 else 0
                        )

                        progress.progress(percentage)

                        status.write(
                            f"Processed {frame_count} frames"
                        )

        finally:
            capture.release()
            writer.release()

        st.success("Video analysis completed!")

        st.subheader("Video Analysis Results")

        col1, col2, col3 = st.columns(3)

        col1.metric("Frames Processed", frame_count)
        col2.metric("Total Detections", detection_count)
        col3.metric("Potential Violations", violation_count)

        if category_counts:
            st.write("**Violation categories:**")
            st.json(category_counts)
        else:
            st.info("No potential violations detected.")

        st.subheader("Annotated Output Video")

        st.video(str(output_path))

        with open(csv_path, "rb") as file:
            st.download_button(
                "Download Violation CSV",
                data=file.read(),
                file_name="video_violations.csv",
                mime="text/csv"
            )


# --------------------------------------------------
# DASHBOARD
# --------------------------------------------------

def dashboard_page():

    st.header("Safety Overview")

    df = load_events()

    if df.empty:
        st.warning("No violation events available yet.")
        st.info(
            "Run image or video analysis, or use the existing "
            "detection pipeline to generate violation events."
        )
        return

    if "status" not in df.columns:
        df["status"] = "UNVERIFIED"

    df["confidence"] = pd.to_numeric(
        df["confidence"], errors="coerce"
    )

    df["status"] = df["status"].fillna("UNVERIFIED")

    st.sidebar.header("Dashboard Filters")

    violation_types = sorted(df["violation_type"].dropna().unique())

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
        0.50,
        1.00,
        0.50,
        0.05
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

        count = int(
            (filtered["violation_type"] == category).sum()
        )

        column.metric(label, count)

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
        column for column in [
            "event_id",
            "processed_at",
            "source_image",
            "violation_type",
            "confidence",
            "status"
        ]
        if column in filtered.columns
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

    if "status" not in df.columns:
        df["status"] = "UNVERIFIED"

    df["status"] = df["status"].fillna("UNVERIFIED")

    event_id = st.selectbox(
        "Select event",
        df["event_id"].tolist()
    )

    event = df[df["event_id"] == event_id].iloc[0]

    col1, col2 = st.columns(2)

    with col1:

        st.write(f"**Event:** {event['event_id']}")
        st.write(f"**Violation:** {event['violation_type']}")
        st.write(f"**Confidence:** {event['confidence']:.2%}")
        st.write(f"**Current status:** {event['status']}")

        new_status = st.selectbox(
            "Reviewer decision",
            STATUSES,
            index=STATUSES.index(event["status"]),
            key=f"review_{event_id}"
        )

        if st.button("Save Review Decision"):

            save_status(event_id, new_status)

            st.success("Review decision saved!")

            st.rerun()

    with col2:

        evidence_path = Path(str(event["evidence_path"]))

        if not evidence_path.is_absolute():
            evidence_path = ROOT / evidence_path

        if evidence_path.exists():

            st.image(
                str(evidence_path),
                caption="Annotated detection evidence",
                use_container_width=True
            )

        else:
            st.error("Evidence image not found.")


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

st.title("🦺 Workspace Safety Auditor")

st.caption(
    "AI-powered PPE detection and safety monitoring"
)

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
    "This application currently analyzes uploaded images and videos. "
    "Live webcam integration is a separate feature."
)
