# Workspace Safety Auditor architecture

## Processing flow

1. The Streamlit dashboard in `src/dashboard/app.py` accepts images, recorded video and browser camera streams.
2. The YOLO model produces bounding boxes and class scores. The live processor samples frames according to the configured inference interval.
3. The live processor tracks anonymous person boxes and associates PPE boxes using spatial overlap. Tracks can change after occlusion.
4. Potential violations create annotated evidence and queued events. Continuous detections are suppressed until the class has been absent for the configured clearing period.
5. The dashboard drains events into the local event store and can use the configured cloud store. Reviewers assign a status in Evidence Review.
6. Reports aggregate recorded observations by UTC date, category and review status.

## Camera behavior

The browser camera registry stores local display names and optional browser device IDs in `outputs/cameras/browser_cameras.json`. Device IDs are specific to a browser. Multiple panels each run a separate detector and consume additional CPU. Browser permission and actual device availability must be confirmed on the host. Without distinct device IDs, panels may open the same default camera.

Use **Live Monitoring → Manage browser cameras** to add or edit a profile, set its location and default detection settings, or deactivate it. Deactivation retains the profile. The camera table shows the last observed connection state for the current dashboard session. Active profiles can be selected individually for display. Duplicate names and duplicate device IDs among active profiles are rejected.

Selecting multiple profiles displays independent browser stream panels. The fleet summary refreshes every two seconds and shows each selected camera's frame state, frame count and current potential alerts. Observations older than eight seconds are marked stale. Events include the camera name and ID in their source label. Deselecting a camera removes its summary observation. Each panel requires its own available browser device for simultaneous physical feeds.

Frame freshness checks distinguish missing arrivals from exact repeated frames. A stationary scene can produce repeated images. The dashboard warns the operator in either case.

The browser panel offers opt-in, bounded restart requests using the WebRTC component's desired playing state. The operator can configure the delay and attempt limit. Browser permission and the open dashboard session are required. The standalone webcam monitor also retries failed captures with configurable limits. Repeated identical images produce a warning without forcing a restart because a stationary scene can look identical.

The recovery controller and capture wrapper have simulated tests. Actual browser restarts and camera recovery still require validation on the intended hardware.

## Verification

Run the automated suite with `python -m pytest tests -q`. The local inference smoke test is `python scripts/smoke_model.py --count 3`. Its detection counts do not establish accuracy. Live camera behavior, audio playback and simultaneous devices require testing on the intended hardware.

The synthetic tracker benchmark is `python scripts/benchmark_tracking.py --frames 200 --people 10`. It excludes model inference and video decoding.

## Person tracking

The tracker estimates short-term box motion and uses overlap, center distance and size to associate detections. Tracks expire after missed inference updates. IDs are anonymous and local to a stream or video. Occlusion and ambiguous crossings can still change IDs.

Live previews label person boxes with track IDs. Recorded-video analysis writes an anonymous track CSV with frame, timestamp, ID, bounding box and observation count. The dashboard offers this CSV as a download.

## Association and incidents

PPE boxes are associated with a person when sufficient box overlap and a margin over competing tracks are present. Ambiguous boxes remain unassigned. Only explicit missing-PPE detections create potential incidents. The live and dashboard video paths suppress repeats by track and class for a 60-second absence window. Unassigned detections are grouped by class when no track has that class. Track changes and ambiguous scenes can still cause duplicates or missed associations.

The Alert Center supports search, status and severity filters, and a local history of operator actions. Optional tones announce newly observed local alerts. Browser playback depends on permission and interaction.

## Review, registry and reporting

Evidence Review lists local evidence availability and shared references, with a downloadable inventory. A nonlocal reference may be a cloud object and is not checked by the inventory. Review queues support decision notes and a local action history.

The worker registry supports separate registration and updates, search, status filters and deactivation. Worker identity is assigned manually after verification. The dashboard filters by UTC date, source, category, confidence and review status. Reports include review coverage and source summaries.

## Offline operation and checks

New local events, alert changes and review changes are queued for cloud sync when needed. The dashboard retries due jobs while a session is open and offers a manual retry button. The queue uses bounded exponential delays and retains failed jobs. Historical records are not automatically backfilled. Cloud replay has not been tested against a live deployment.

Local application errors are recorded by component and exception type in a bounded log. Run `python scripts/run_checks.py` for syntax checks and the automated suite. Run `python scripts/benchmark_pipeline.py --limit 20` for CPU image decoding and inference latency.

The field evaluation procedure is in `docs/FIELD_EVALUATION.md`. Site footage and independent labels are still needed.

## Interpretation

Model outputs are potential observations. Human review is required before treating them as confirmed incidents. The model can miss small or occluded PPE. Spatial associations do not establish employee identity.

## PPE threshold evaluation

Run `python scripts/evaluate_ppe_quality.py --limit 80 --output <new-report.json>` to measure precision, recall and F1 at several confidence thresholds using matching labeled validation images. The script refuses to overwrite an existing report.

Reports named `step5_validation_*.json` in `outputs/evaluation` can be selected in Live Monitoring as an opt-in experimental threshold profile. The dashboard checks the model path before loading the candidates. Threshold selection uses validation F1 and requires at least ten labeled objects per class. It does not retrain the model. Validate candidates on a separate test set before operational use.

The 80-image checkpoint showed weak missing-goggle recall. Reviewers should treat these alerts as uncertain.
