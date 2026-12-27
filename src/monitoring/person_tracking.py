"""Anonymous, short-lived bounding-box tracks and spatial PPE association."""


def overlap(a, b):
    width = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return width * height


def area(box):
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def iou(a, b):
    intersection = overlap(a, b)
    union = area(a) + area(b) - intersection
    return intersection / union if union > 0 else 0.0


class PersonTracker:
    def __init__(self, min_iou=0.25, max_missed=8, max_center_distance=0.65, association_margin=0.15):
        if (not 0 < min_iou <= 1 or max_missed < 0 or max_center_distance <= 0
                or not 0 <= association_margin <= 1):
            raise ValueError("Invalid tracking thresholds")
        self.min_iou = min_iou
        self.max_missed = max_missed
        self.max_center_distance = max_center_distance
        self.association_margin = association_margin
        self.unassigned_ppe = []
        self._tracks = {}
        self._next_id = 1

    @staticmethod
    def _center(box):
        return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

    def _match_score(self, track, box):
        previous = track["box"]
        vx, vy = track["velocity"]
        elapsed = track["missed"] + 1
        predicted = (previous[0] + vx * elapsed, previous[1] + vy * elapsed,
                     previous[2] + vx * elapsed, previous[3] + vy * elapsed)
        px, py = self._center(predicted)
        bx, by = self._center(box)
        diagonal = max(((previous[2] - previous[0]) ** 2 + (previous[3] - previous[1]) ** 2) ** 0.5, 1.0)
        distance = ((px - bx) ** 2 + (py - by) ** 2) ** 0.5 / diagonal
        ratio = max(area(previous), area(box)) / max(min(area(previous), area(box)), 1e-9)
        if ratio > 3:
            return None
        overlap_score = iou(predicted, box)
        if overlap_score < self.min_iou and distance > self.max_center_distance:
            return None
        return 0.65 * overlap_score + 0.35 * max(0.0, 1 - distance / self.max_center_distance)

    def update(self, people, ppe):
        """PPE entries may include a confidence as a third value."""
        people = [tuple(box) for box in people if area(box) > 0]
        candidates = []
        for track_id, track in self._tracks.items():
            for index, box in enumerate(people):
                score = self._match_score(track, box)
                if score is not None:
                    candidates.append((score, track_id, index))
        candidates.sort(reverse=True)
        matched_tracks, matched_boxes = set(), set()
        current = {}
        for score, track_id, index in candidates:
            if track_id in matched_tracks or index in matched_boxes:
                continue
            matched_tracks.add(track_id)
            matched_boxes.add(index)
            current[track_id] = people[index]
        for index, box in enumerate(people):
            if index not in matched_boxes:
                track_id = self._next_id
                self._next_id += 1
                current[track_id] = box
        for track_id in list(self._tracks):
            if track_id not in current:
                self._tracks[track_id]["missed"] += 1
                if self._tracks[track_id]["missed"] > self.max_missed:
                    del self._tracks[track_id]
        for track_id, box in current.items():
            previous = self._tracks.get(track_id)
            if previous:
                old_x, old_y = self._center(previous["box"])
                new_x, new_y = self._center(box)
                elapsed = previous["missed"] + 1
                measured = ((new_x - old_x) / elapsed, (new_y - old_y) / elapsed)
                weight = 1.0 if previous["hits"] == 1 else 0.5
                velocity = tuple(weight * measured[i] + (1 - weight) * previous["velocity"][i] for i in range(2))
                hits = previous["hits"] + 1
            else:
                velocity, hits = (0.0, 0.0), 1
            self._tracks[track_id] = {"box": box, "missed": 0, "velocity": velocity, "hits": hits}
        labels = {track_id: {} for track_id in current}
        self.unassigned_ppe = []
        for entry in ppe:
            label, box = entry[:2]
            confidence = float(entry[2]) if len(entry) > 2 else 1.0
            if area(box) <= 0:
                continue
            scores = [(overlap(person_box, box) / area(box), track_id)
                      for track_id, person_box in current.items()]
            scores.sort(reverse=True)
            if (scores and scores[0][0] >= 0.5 and
                    (len(scores) == 1 or scores[0][0] - scores[1][0] >= self.association_margin
                     and scores[0][0] > scores[1][0])):
                assigned = labels[scores[0][1]]
                assigned[str(label)] = max(confidence, assigned.get(str(label), 0))
            else:
                self.unassigned_ppe.append((str(label), confidence))
        return [{"track_id": track_id, "box": box, "ppe": sorted(labels[track_id]),
                 "ppe_scores": dict(labels[track_id]),
                 "observations": self._tracks[track_id]["hits"]}
                for track_id, box in sorted(current.items())]
