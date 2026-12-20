# 🦺 Workspace Safety Auditor

**AI-powered Personal Protective Equipment (PPE) detection and workplace safety review**

Workspace Safety Auditor is a computer-vision project that uses a custom-trained YOLO11n model to detect people, PPE items, and selected PPE-missing classes in construction-site imagery. It provides a Streamlit interface for reviewing existing violation evidence and analyzing uploaded images and videos.

> **Important:** This is a prototype decision-support tool. Model detections are potential safety observations, not verified incidents. A qualified human reviewer must confirm every alert before operational use.

## Features

- **Safety dashboard** — summary metrics and charts from the available violation-event records.
- **Image detection** — upload an image, run PPE inference, view annotated results, and download the output.
- **Video analysis** — upload a video for frame-by-frame analysis and download the annotated video and detection results.
- **Evidence review** — inspect saved evidence and assign a review status (`UNVERIFIED`, `CONFIRMED`, or `FALSE_POSITIVE`).
- **Violation logging** — save potential detections with confidence information and supporting evidence.
- **Standalone webcam monitor** — run a separate webcam monitoring script with local evidence logging.

## Detected classes

The model was trained using a 12-class construction PPE dataset:

`helmet`, `gloves`, `vest`, `boots`, `goggles`, `Person`, `no_helmet`, `no_goggle`, `no_gloves`, `no_boots`, `forklift`, `no_vest`

The current alert workflow excludes `no_goggle` because that class performed weakly during validation. Detection quality varies by class and scene conditions.

## Model and validation

The project uses **YOLO11n** and was trained for 10 epochs at an image size of 416 with a batch size of 4.

| Metric | Validation result |
|---|---:|
| Precision | 78.3% |
| Recall | 57.2% |
| mAP@50 | 62.3% |
| mAP@50–95 | 41.3% |

These are results from the project's validation run, not a guarantee of real-world performance. The dataset is limited, and the model may miss violations or produce false detections. Performance can change with camera angle, lighting, occlusion, image quality, PPE design, and site conditions.

## Project structure

```text
workspace-safety-auditor/
├── models/
│   └── best.pt
├── src/
│   ├── alerts/
│   ├── dashboard/
│   │   └── app.py
│   ├── detection/
│   │   ├── evaluate_images.py
│   │   ├── predict.py
│   │   ├── preview_dataset.py
│   │   ├── process_video.py
│   │   ├── train.py
│   │   └── validate_dataset.py
│   └── monitoring/
│       ├── log_violations.py
│       └── webcam_monitor.py
├── tests/
├── docs/
├── requirements.txt
└── .gitignore
```

Training data, generated outputs, evidence images, and training runs are excluded from the Git repository. The trained inference model is included at `models/best.pt`.

## Run locally

### 1. Clone the repository

```bash
git clone https://github.com/SadiaQuantix/workspace-safety-auditor.git
cd workspace-safety-auditor
```

### 2. Create and activate an environment

Python 3.11 is the development environment used for this project.

```bash
conda create -n workspace-safety python=3.11 -y
conda activate workspace-safety
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Launch the dashboard

Run this command from the repository root:

```bash
streamlit run src/dashboard/app.py
```

Streamlit will print a local URL (usually `http://localhost:8501`) in the terminal.

## Webcam monitoring

The webcam monitor is a separate script; it is not launched from the Streamlit dashboard.

```bash
python -m src.monitoring.webcam_monitor
```

Make sure a webcam is available and permitted by your operating system. Follow the terminal/window instructions to stop monitoring.

## Review workflow

1. Open the **Evidence Review** tab.
2. Select a potential event.
3. Inspect its evidence image and detection details.
4. Set the review status to `CONFIRMED` or `FALSE_POSITIVE` after human assessment.
5. Leave uncertain observations as `UNVERIFIED`.

A model-generated prediction must never be treated as a confirmed safety incident without review.

## Data and persistence notes

The raw dataset and generated files are not committed to this repository. In particular, the local application reads violation-event records and evidence from the `outputs/` directory when those files are present.

A fresh clone may therefore have no historical event records or evidence to display in the dashboard's review workflow. Image and video analysis can still be used with the included model, subject to the installed dependencies and available compute resources.

## Dataset and attribution

The model was trained using the Ultralytics `construction-ppe` dataset. The dataset itself is not redistributed in this repository. Obtain it from its original source and review the applicable dataset terms and license before reuse or redistribution.

This project uses the Ultralytics YOLO framework. Refer to the official [Ultralytics documentation](https://docs.ultralytics.com/) and its licensing information before using the framework or model in a commercial deployment.

## Limitations

- This is a prototype, not a certified occupational health and safety system.
- Predictions can be incorrect; human verification is required.
- The model does not identify or track unique workers.
- The current system does not send email or SMS notifications.
- Webcam monitoring runs separately from the Streamlit dashboard.
- Video-analysis results are downloadable outputs; they are not automatically merged into the dashboard's central event-review records.
- Image uploads are analyzed for display; they are not automatically added to the central event log.
- Model performance has not been established for every workplace, camera, PPE type, or environmental condition.

## Future improvements

- Expand and balance the training dataset, especially weaker classes.
- Improve validation with more diverse real-world footage and per-class error analysis.
- Add configurable alert thresholds and stronger temporal filtering.
- Integrate image and video findings into a consistent review and audit workflow.
- Add secure, persistent storage and role-based reviewer access.
- Evaluate deployment performance and monitoring reliability under realistic conditions.

## Author

**SadiaQuantix**

- GitHub: [@SadiaQuantix](https://github.com/SadiaQuantix)

---

Built as a practical computer-vision portfolio project exploring object detection, model evaluation, video processing, evidence logging, and Streamlit application development.
