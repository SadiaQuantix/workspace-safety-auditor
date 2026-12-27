"""Class-aware evaluation for normalized YOLO bounding boxes."""

from collections import defaultdict


def box_iou(a, b):
    width = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = width * height
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0.0


def yolo_box(x, y, width, height):
    return (x - width / 2, y - height / 2, x + width / 2, y + height / 2)


def evaluate_thresholds(samples, thresholds=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8), iou=0.5):
    """Each sample contains truth (class, box) and predictions (class, score, box)."""
    if not 0 < iou <= 1 or any(not 0 <= threshold <= 1 for threshold in thresholds):
        raise ValueError("Invalid evaluation thresholds")
    samples = list(samples)
    output = {}
    for threshold in thresholds:
        counts = defaultdict(lambda: [0, 0, 0])
        for truth, predictions in samples:
            unmatched = set(range(len(truth)))
            for label, score, box in sorted(predictions, key=lambda p: p[1], reverse=True):
                if score < threshold:
                    continue
                candidates = [(box_iou(box, truth[i][1]), i) for i in unmatched if truth[i][0] == label]
                best, index = max(candidates, default=(0.0, -1))
                if best >= iou:
                    counts[label][0] += 1
                    unmatched.remove(index)
                else:
                    counts[label][1] += 1
            for index in unmatched:
                counts[truth[index][0]][2] += 1
        output[str(threshold)] = {
            label: metrics(*values) for label, values in sorted(counts.items())
        }
    return output


def metrics(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall, "f1": f1}
