# Field evaluation

Use representative, approved site footage with independently reviewed labels. Include different lighting, camera distances, occlusion and PPE types. Keep a separate test set that was not used for training or threshold selection.

Prepare matching image and YOLO label directories and a dataset YAML with the class names. Run:

First inspect the pairs and label counts with `python scripts/inspect_field_dataset.py --images <images> --labels <labels> --dataset-yaml <dataset.yaml>`. Empty label files represent reviewed negative images. The check cannot establish site independence or annotation accuracy. Confirm both with the reviewer.

For a fixed-confidence field report, run `python scripts/evaluate_field_fixed.py --model models/best.pt --images <images> --labels <labels> --dataset-yaml <dataset.yaml> --confidence 0.5 --output <new-report.json>`. Choose the confidence before reviewing the field results. The report includes per-class precision, recall and F1 at IoU 0.5. Class IDs and names must match the model. This evaluates one global confidence, so it does not measure the dashboard's per-class threshold profile.

`python scripts/evaluate_ppe_quality.py --images <images> --labels <labels> --dataset-yaml <dataset.yaml> --limit <count> --output <new-report.json>`

Report per-class precision, recall, F1 and sample counts. Review false positives and false negatives with a qualified reviewer. Compare candidate thresholds on the separate test set before using them operationally.

The existing validation-image evaluation is not a substitute for a field test. Live camera behavior and the quality of PPE associations need observation on the intended hardware.

## Threshold holdout

To compare candidates on validation images not used for threshold selection, run:

```bash
python scripts/evaluate_threshold_holdout.py --selection-report outputs/evaluation/step5_validation_20261227.json --output outputs/evaluation/new_holdout_report.json
```

This uses the remaining images from the same validation split and seed. It does not establish performance on a new site or an independent dataset.

The 120-image checkpoint had candidate F1 of 0.616 for missing helmets, 0.673 for missing gloves and 0.696 for missing vests. Missing-goggle recall was 0.042. These are sample results at IoU 0.5, not field acceptance results.
