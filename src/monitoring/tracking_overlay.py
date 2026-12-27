"""Adapters for anonymous person tracks in YOLO video results."""

import cv2


def person_boxes(result, names):
    if result.boxes is None:
        return []
    return [tuple(float(v) for v in box.xyxy[0].tolist())
            for box in result.boxes if str(names[int(box.cls[0].item())]).lower() == "person"]


def ppe_boxes(result, names, classes):
    if result.boxes is None:
        return []
    entries = []
    for box in result.boxes:
        label = str(names[int(box.cls[0].item())])
        if label in classes:
            entries.append((label, tuple(float(v) for v in box.xyxy[0].tolist()), float(box.conf[0].item())))
    return entries


def draw_tracks(image, tracks):
    for track in tracks:
        x1, y1, _, _ = track["box"]
        x = max(0, min(image.shape[1] - 1, int(x1)))
        y = max(16, min(image.shape[0] - 1, int(y1) - 6))
        cv2.putText(image, f"Track {track['track_id']}", (x, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 2, cv2.LINE_AA)
    return image


TRACK_COLUMNS = ("frame", "timestamp_seconds", "track_id", "x1", "y1", "x2", "y2", "observations")


def track_rows(tracks, frame, seconds):
    for track in tracks:
        yield (frame, round(seconds, 3), track["track_id"],
               *(round(v, 1) for v in track["box"]), track["observations"])
