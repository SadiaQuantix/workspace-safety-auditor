"""Suppress repeat observations of the same short-lived PPE incident."""


def incident_observations(tracks, unassigned, violation_classes):
    observations = {(track["track_id"], label): score for track in tracks
                    for label, score in track["ppe_scores"].items() if label in violation_classes}
    assigned_classes = {label for _, label in observations}
    for label, score in unassigned:
        if label in violation_classes and label not in assigned_classes:
            key = (None, label)
            observations[key] = max(score, observations.get(key, 0))
    return observations


class IncidentWindow:
    def __init__(self, clear_seconds=60):
        if clear_seconds <= 0:
            raise ValueError("Clear interval must be positive")
        self.clear_seconds = clear_seconds
        self._seen = {}

    def candidates(self, observations, now):
        """Return unsaved (track ID or None, class) keys, refreshing saved sightings."""
        self._seen = {key: at for key, at in self._seen.items() if now - at < self.clear_seconds}
        keys = set(observations)
        for key in keys:
            track_id, label = key
            if key in self._seen:
                continue
            fallback = (None, label)
            if track_id is not None and fallback in self._seen and fallback not in keys:
                self._seen[key] = self._seen.pop(fallback)
            elif track_id is None:
                matches = [old for old in self._seen if old[1] == label and old not in keys]
                if len(matches) == 1:
                    self._seen[key] = self._seen.pop(matches[0])
        for key in keys:
            if key in self._seen:
                self._seen[key] = now
        return [key for key in observations if key not in self._seen]

    def mark_saved(self, key, now):
        self._seen[key] = now

def camera_incident_observations(observations):
    """Collapse track-ID churn into one active incident per PPE class per camera.

    The annotated evidence frame still contains all visible detections. This prevents
    unstable anonymous track IDs from creating repeated records for the same ongoing
    camera-level violation.
    """
    grouped = {}
    for (_, label), score in observations.items():
        key = (None, str(label))
        grouped[key] = max(float(score), grouped.get(key, 0.0))
    return grouped
