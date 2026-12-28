# 🦺 Workspace Safety Auditor

A Streamlit computer-vision prototype for reviewing potential personal protective equipment (PPE) observations in construction imagery. It combines a custom YOLO11n model, anonymous person tracks, browser camera previews and human review.

**Human review is required.** Predictions can miss PPE or produce false positives. This prototype is not a certified safety system.

## Features

- Analyze local images and recorded video, with annotated outputs and CSV downloads.
- Monitor selected browser cameras in independent panels with a combined status view.
- Track anonymous person boxes and associate explicitly detected PPE classes.
- Review potential incidents, evidence, alert actions and worker profiles.
- Explore filtered reports, review coverage and source summaries.
- Queue new local changes for optional cloud sync and retry from the dashboard.

## Private accounts and data isolation

The hosted dashboard requires an individual Supabase Auth email/password account. Each signed-in account has its own local workspace, database rows and private evidence-storage folder. Row-level security restricts event, alert and evidence access to the authenticated owner. Do not configure a Supabase service-role/secret key as the app key.

Configure these values in Streamlit Secrets before deployment:

```toml
SUPABASE_URL = "https://YOUR_PROJECT.supabase.co"
SUPABASE_ANON_KEY = "YOUR_SUPABASE_PUBLISHABLE_OR_LEGACY_ANON_KEY"
SUPABASE_BUCKET = "safety-evidence"
```

New accounts can be created from the app's sign-up tab. If Supabase email confirmation is enabled, users must confirm their address before signing in. Historical events, alerts and evidence without a verified owner are intentionally kept unassigned and are not visible to newly registered accounts; they are not automatically transferred to the first account.

## Run locally

Use Python 3.11 and run from the project root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
streamlit run src/dashboard/app.py
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1`. The dashboard uses the trained model at `models/best.pt` when the local training-run model is unavailable.

The browser camera requires a supported browser and camera permission. Separate physical feeds require distinct available devices. The optional standalone monitor runs with `python -m src.monitoring.webcam_monitor`.

## Verify

```bash
python scripts/run_checks.py
python scripts/smoke_model.py --count 3
python scripts/benchmark_pipeline.py --limit 20
```

The last two commands require local validation images. The dataset is not included in a fresh clone.

## Documentation

- [Architecture and behavior](docs/ARCHITECTURE.md)
- [Local deployment](docs/DEPLOYMENT.md)
- [Portfolio demo](docs/DEMO.md)
- [Field evaluation](docs/FIELD_EVALUATION.md)

## Data and limitations

Generated evidence, worker records, evaluation reports and training data remain outside the source package. A fresh installation starts without historical observations. Browser restart requests and audio playback depend on browser behavior. Anonymous track IDs can change after occlusion. The optional threshold candidates require independent validation.

The model was trained on the construction PPE dataset using Ultralytics YOLO11n. The dataset is not redistributed here. Review the applicable dataset and [Ultralytics](https://docs.ultralytics.com/) licensing terms before reuse.

## Author

**SadiaQuantix** · [GitHub](https://github.com/SadiaQuantix)
