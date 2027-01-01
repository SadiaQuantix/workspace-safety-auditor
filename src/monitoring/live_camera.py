from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
import uuid
import time
from importlib.metadata import PackageNotFoundError

import av
import cv2
import numpy as np
try:
    from streamlit_webrtc import VideoProcessorBase
except PackageNotFoundError:
    # The standalone CCTV agent does not need Streamlit's browser component.
    # PyInstaller bundles streamlit-webrtc but may omit Streamlit distribution metadata.
    class VideoProcessorBase:
        pass
from ultralytics import YOLO

from .evidence_naming import build_evidence_filename
from .frame_freshness import FrameFreshness
from .person_tracking import PersonTracker
from .tracking_overlay import draw_tracks
from .incident_window import IncidentWindow, incident_observations, camera_incident_observations
if __package__.startswith("src."):
    from ..detection.threshold_profile import keep_prediction, prediction_floor
else:
    from detection.threshold_profile import keep_prediction, prediction_floor


VIOLATION_CLASSES = {"no_helmet", "no_goggle", "no_gloves", "no_boots", "no_vest"}
PPE_CLASSES = {
    "helmet", "gloves", "vest", "boots", "goggles",
    "Person", "no_helmet", "no_goggle", "no_gloves",
    "no_boots", "forklift", "no_vest",
}


class LivePPEProcessor(VideoProcessorBase):
    """Browser-camera PPE detector with one event per continuous violation incident."""

    def __init__(
        self,
        model_path: str,
        project_root: str,
        confidence: float = 0.35,
        evidence_dir: str | None = None,
        max_inference_fps: float = 2.0,
        image_size: int = 640,
        process_every_n_frames: int = 2,
        event_cooldown: float = 15.0,
        worker_id: str | None = None,
        violation_clear_frames: int = 30,
        violation_clear_seconds: float = 60.0,
        camera_name: str = "Browser Webcam",
        camera_id: str = "browser-webcam",
        class_thresholds=None,
    ):
        self.model = YOLO(model_path)
        self.project_root = Path(project_root)
        self.evidence_dir = Path(evidence_dir) if evidence_dir else self.project_root / "outputs" / "violations" / "evidence"
        self.evidence_dir.mkdir(parents=True, exist_ok=True)

        # Selected manually by the operator; this is not facial recognition.
        self.worker_id = str(worker_id).strip() if worker_id else None
        self.camera_name = str(camera_name)
        self.camera_id = str(camera_id)

        self.confidence = float(confidence)
        self.class_thresholds = dict(class_thresholds or {})
        self.image_size = int(image_size)
        self.process_every_n_frames = max(1, int(process_every_n_frames))
        self.max_inference_fps = max(0.5, float(max_inference_fps))
        self._last_inference_at = 0.0

        # event_cooldown is retained for compatibility with existing app.py calls.
        # Incident-based suppression below replaces the old timer-based behaviour.
        self.event_cooldown = max(0.0, float(event_cooldown))
        # Keep the legacy frame setting for compatibility, but use elapsed time
        # for incident clearing because inference FPS varies across machines.
        self.violation_clear_frames = max(1, int(violation_clear_frames))
        self.violation_clear_seconds = max(1.0, float(violation_clear_seconds))

        self.frame_count = 0
        self.processed_frames = 0
        self.detection_count = 0
        self.violation_count = 0
        self.events_saved = 0
        self.active_violations: list[str] = []
        self.active_classes: list[str] = []
        self.last_error = ""

        self._incidents = IncidentWindow(self.violation_clear_seconds)
        self._active_incident_keys = []

        self._queue = deque()
        self._lock = Lock()
        self._last_annotated = None
        self._freshness = FrameFreshness()
        self._person_tracker = PersonTracker()
        self._person_tracks = []

    def _make_display_frame(self, image, result=None):
        if result is not None:
            annotated = result.plot()
        else:
            annotated = image.copy()

        active = self.active_violations
        if active:
            message = "PPE ALERT: " + ", ".join(
                name.replace("_", " ").upper() for name in active
            )
            cv2.rectangle(
                annotated, (0, 0), (annotated.shape[1], 42), (0, 0, 180), -1
            )
            cv2.putText(
                annotated,
                message[:90],
                (12, 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
        else:
            cv2.rectangle(
                annotated, (0, 0), (annotated.shape[1], 36), (20, 100, 20), -1
            )
            cv2.putText(
                annotated,
                "LIVE PPE MONITORING - NO CURRENT VIOLATION",
                (10, 24),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.48,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
        return annotated

    def _queue_new_incident(self, violation_type: str, confidence: float, result, track_id=None, tracks=()):
        """Save and queue one event when a violation first becomes active."""
        event_id = f"LIVE-{uuid.uuid4().hex[:12].upper()}"
        filename = build_evidence_filename(
            self.worker_id, violation_type, "LIVE", event_id
        )
        evidence_file = self.evidence_dir / filename
        annotated_for_evidence = draw_tracks(result.plot(), tracks)

        if not cv2.imwrite(str(evidence_file), annotated_for_evidence):
            return False

        event = {
            "event_id": event_id,
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "source_image": (f"{self.camera_name} live stream [{self.camera_id}]"
                             + (f" | Track {track_id}" if track_id is not None else " | Camera-level incident; identity not assigned")),
            "violation_type": violation_type,
            "confidence": confidence,
            "evidence_path": str(
                evidence_file.relative_to(self.project_root)
            ).replace("\\", "/"),
            "status": "UNVERIFIED",
            "source_type": "live_camera",
        }

        with self._lock:
            self._queue.append((event, evidence_file))
        self.events_saved += 1
        return True

    def _update_incident_states(self, observations, result, tracks):
        """Save each track/class incident once until it has been absent long enough."""
        now = time.monotonic()
        # Track IDs can change when a person is briefly occluded or detections flicker.
        # Group by violation class so one continuous camera incident creates one event.
        observations = camera_incident_observations(observations)
        for key in self._incidents.candidates(observations, now):
            track_id, violation_type = key
            if self._queue_new_incident(violation_type, observations[key], result, track_id, tracks):
                self._incidents.mark_saved(key, now)
        self._active_incident_keys = [f"{track if track is not None else 'unknown'}:{label}"
                                      for track, label in observations]

    def recv(self, frame: av.VideoFrame) -> av.VideoFrame:
        image = frame.to_ndarray(format="bgr24")
        self._freshness.observe(image)
        self.frame_count += 1

        try:
            height, width = image.shape[:2]
            if width > 960:
                new_height = max(1, int(height * (960 / width)))
                image = cv2.resize(
                    image, (960, new_height), interpolation=cv2.INTER_AREA
                )

            now = time.monotonic()
            inference_interval = 1.0 / self.max_inference_fps
            if self._last_annotated is not None and (
                self.frame_count % self.process_every_n_frames != 0
                or now - self._last_inference_at < inference_interval
            ):
                return av.VideoFrame.from_ndarray(
                    self._last_annotated, format="bgr24"
                )

            self._last_inference_at = time.monotonic()
            result = self.model.predict(
                source=image,
                imgsz=self.image_size,
                conf=prediction_floor(self.confidence, self.class_thresholds),
                device="cpu",
                verbose=False,
            )[0]
            if self.class_thresholds:
                keep = [
                    keep_prediction(str(self.model.names[int(box.cls[0].item())]),
                                    float(box.conf[0].item()), self.confidence, self.class_thresholds)
                    for box in result.boxes
                ]
                result = result[np.asarray(keep, dtype=bool)]

            self.processed_frames += 1
            self.detection_count += len(result.boxes)

            current_scores: dict[str, float] = {}
            active_classes = set()
            people, ppe = [], []

            for box in result.boxes:
                class_id = int(box.cls[0].item())
                class_name = str(self.model.names[class_id])
                score = float(box.conf[0].item())
                active_classes.add(class_name)
                coordinates = tuple(float(v) for v in box.xyxy[0].tolist())
                if class_name.lower() == "person":
                    people.append(coordinates)
                elif class_name in PPE_CLASSES and class_name != "forklift":
                    ppe.append((class_name, coordinates, score))

                if class_name not in VIOLATION_CLASSES:
                    continue

                self.violation_count += 1
                current_scores[class_name] = max(
                    score, current_scores.get(class_name, 0.0)
                )

            self.active_violations = sorted(current_scores)
            self.active_classes = sorted(active_classes)
            tracks = self._person_tracker.update(people, ppe)
            with self._lock:
                self._person_tracks = tracks

            observations = incident_observations(tracks, self._person_tracker.unassigned_ppe, VIOLATION_CLASSES)
            self._update_incident_states(observations, result, tracks)

            annotated = draw_tracks(self._make_display_frame(image, result), tracks)
            self._last_annotated = annotated.copy()
            self.last_error = ""
            return av.VideoFrame.from_ndarray(annotated, format="bgr24")

        except Exception as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            return av.VideoFrame.from_ndarray(image, format="bgr24")

    def drain_events(self):
        with self._lock:
            items = list(self._queue)
            self._queue.clear()
        return items

    def snapshot(self):
        with self._lock:
            return {
                "frame_health": self._freshness.snapshot(),
                "person_tracks": [dict(track) for track in self._person_tracks],
                "frames": self.frame_count,
                "processed_frames": self.processed_frames,
                "detections": self.detection_count,
                "violations": self.violation_count,
                "events": self.events_saved,
                "active": list(self.active_violations),
                "active_incidents": list(self._active_incident_keys),
                "classes": list(self.active_classes),
                "error": self.last_error,
            }
