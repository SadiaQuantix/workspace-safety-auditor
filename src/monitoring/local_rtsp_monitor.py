"""Session-scoped RTSP/NVR capture feeding the existing PPE incident processor.

The raw RTSP URL is held only by this in-memory object. Callers must not persist
or log it. This is intended for a site-local Streamlit process, not Streamlit
Community Cloud, which cannot reach private camera LANs.
"""
from __future__ import annotations


class LocalRTSPMonitor:
    def __init__(
        self,
        source_url: str,
        *,
        model_path: str,
        project_root: str,
        evidence_dir: str,
        camera_name: str = "Site CCTV",
        camera_id: str = "local-rtsp-camera",
        confidence: float = 0.35,
        image_size: int = 512,
    ):
        from .rtsp_config import parse_rtsp_source
        from .rtsp_relay import RTSPFrameSource
        from .live_camera import LivePPEProcessor

        parsed = parse_rtsp_source(source_url)
        self._source = RTSPFrameSource(parsed)
        self._processor = LivePPEProcessor(
            model_path=model_path,
            project_root=project_root,
            evidence_dir=evidence_dir,
            confidence=confidence,
            image_size=image_size,
            process_every_n_frames=2,
            max_inference_fps=2.0,
            event_cooldown=15.0,
            worker_id=None,
            camera_name=camera_name,
            camera_id=camera_id,
        )
        self._closed = False

    def next_frame(self):
        """Return (annotated BGR frame or None, events, source status, detector status)."""
        if self._closed:
            return None, [], {"connected": False, "error": "Stopped"}, {}
        import av

        frame = self._source.read()
        if frame is None:
            return None, [], self._source.snapshot(), self._processor.snapshot()
        annotated = self._processor.recv(av.VideoFrame.from_ndarray(frame, format="bgr24"))
        return (
            annotated.to_ndarray(format="bgr24"),
            self._processor.drain_events(),
            self._source.snapshot(),
            self._processor.snapshot(),
        )

    def close(self):
        if self._closed:
            return
        self._closed = True
        self._source.close()

