"""Load validation candidates only for the model that produced the report."""

import json
from pathlib import Path

VIOLATIONS = {"no_helmet", "no_goggle", "no_gloves", "no_boots", "no_vest"}


def load_candidate_thresholds(report_path, model_path):
    report = json.loads(Path(report_path).read_text(encoding="utf-8"))
    if Path(report["model"]).resolve() != Path(model_path).resolve():
        raise ValueError("The validation report belongs to a different model path")
    candidates = report.get("candidate_thresholds", {})
    result = {}
    for label, value in candidates.items():
        if label not in VIOLATIONS:
            continue
        value = float(value)
        if not 0.1 <= value <= 0.9:
            raise ValueError("Invalid candidate confidence threshold")
        result[label] = value
    if not result:
        raise ValueError("No PPE alert thresholds are available in the report")
    return result


def prediction_floor(default, thresholds):
    return min([float(default), *thresholds.values()])


def keep_prediction(label, score, default, thresholds):
    return score >= thresholds.get(label, default)
