"""Local browser camera profiles, including inactive camera history."""

import json
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from uuid import uuid4

_WRITE_LOCK = RLock()
DEFAULT_SETTINGS = {"confidence": 0.35, "image_size": 512, "frame_stride": 3}


def _default_camera():
    return {"id": "browser-webcam", "name": "Browser Webcam", "device_id": "",
            "active": True, "location": "", **DEFAULT_SETTINGS}


def list_cameras(path):
    path = Path(path)
    if not path.exists():
        return [_default_camera()]
    with path.open(encoding="utf-8") as handle:
        cameras = json.load(handle)
    if not isinstance(cameras, list):
        raise ValueError("Camera registry must contain a list")
    result, ids = [], set()
    for item in cameras:
        if (not isinstance(item, dict) or not isinstance(item.get("id"), str)
                or not item["id"].strip() or not isinstance(item.get("name"), str)
                or not item["name"].strip()):
            raise ValueError("Camera registry contains an invalid profile")
        if item["id"] in ids:
            raise ValueError("Camera registry contains duplicate IDs")
        ids.add(item["id"])
        profile = {**_default_camera(), **item}
        # Older saved profiles used 640px inference and a 2-frame stride.
        if "image_size" not in item:
            profile["image_size"] = 640
        if "frame_stride" not in item:
            profile["frame_stride"] = 2
        if (not isinstance(profile["active"], bool) or not isinstance(profile["device_id"], str)
                or not isinstance(profile["location"], str)):
            raise ValueError("Camera registry contains invalid profile fields")
        _validate_settings(profile)
        result.append(profile)
    return result


def _validate_settings(settings):
    try:
        confidence = float(settings["confidence"])
    except (TypeError, ValueError):
        raise ValueError("Confidence must be a number") from None
    if not 0.10 <= confidence <= 0.90:
        raise ValueError("Confidence must be between 0.10 and 0.90")
    if settings["image_size"] not in (416, 512, 640) or settings["frame_stride"] not in (1, 2, 3):
        raise ValueError("Invalid image size or frame stride")


def save_camera(path, name, device_id="", camera_id=None, active=True, *,
                location=None, confidence=None, image_size=None, frame_stride=None):
    name = str(name).strip()
    device_id = str(device_id).strip()
    if not name or len(name) > 100:
        raise ValueError("Camera name must contain 1–100 characters")
    with _WRITE_LOCK:
        cameras = list_cameras(path)
        if camera_id:
            camera = next((item for item in cameras if item["id"] == camera_id), None)
            if camera is None:
                raise KeyError("Camera not found")
        else:
            camera = {"id": uuid4().hex, **DEFAULT_SETTINGS, "location": ""}
            cameras.append(camera)
        for other in cameras:
            if other["id"] == camera["id"]:
                continue
            if other["name"].casefold() == name.casefold():
                raise ValueError("A camera with this name already exists")
            if active and other.get("active", True) and device_id and other.get("device_id") == device_id:
                raise ValueError("This browser device is already assigned to an active camera")
        settings = {key: camera.get(key, value) for key, value in DEFAULT_SETTINGS.items()}
        for key, value in (("confidence", confidence), ("image_size", image_size), ("frame_stride", frame_stride)):
            if value is not None:
                settings[key] = value
        _validate_settings(settings)
        now = datetime.now(timezone.utc).isoformat()
        camera.update(name=name, device_id=device_id, active=bool(active), **settings,
                      location=str(location if location is not None else camera.get("location", "")).strip(),
                      created_at=camera.get("created_at") or now, updated_at=now)
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(cameras, handle, indent=2)
            temporary.replace(path)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
        return camera["id"]
