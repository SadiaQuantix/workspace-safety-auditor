# Local deployment

1. Install Python 3.11 and create a virtual environment.
2. Activate the environment and install `requirements-dev.txt` for development or `requirements.txt` for the dashboard.
3. Confirm `models/best.pt` is present.
4. Start the app with `streamlit run src/dashboard/app.py`.
5. Run `python scripts/run_checks.py` in the development environment.
6. Run `python scripts/smoke_dashboard.py` to render all eight pages in a temporary local copy. The smoke test uses a stopped camera component and disables cloud calls. A browser is needed to verify WebRTC; physical RTSP acceptance needs a compatible camera/NVR.
7. Create a complete release archive with `python scripts/package_release.py --output outputs/releases/workspace_safety_auditor.zip`. The archive includes the trained model from the canonical training-run path (or `models/best.pt` fallback), CCTV connector source, installer recipe, migrations, tests and docs. It refuses to overwrite an existing archive.

## Hosting notes

The Streamlit entry point is `src/dashboard/app.py`. The repository includes `packages.txt` for hosts that support system package installation. Browser camera availability depends on the host, browser permissions and the devices on the user's computer.

Local outputs are written under `outputs/`. Hosted filesystems may be temporary, so local persistence should be tested on the chosen host. Optional cloud sync is not required for local image and video analysis. Live cloud replay and deployment have not been verified for a new host.

## Release archive

Create a new local archive with

```bash
python scripts/package_release.py --output outputs/releases/workspace_safety_auditor.zip
```

The archive includes source, tests, documentation and the local model. It omits generated outputs, datasets and backup files. The command refuses to overwrite an existing archive.


## One-command Windows finalization

From the repository root, with the `aiml` environment activated, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\finalize_project.ps1
```

The script checks dependencies, runs the full pytest suite, smoke-renders all nine dashboard tabs with cloud access disabled, validates or rebuilds the Windows CCTV connector, checks its executable interface and creates a timestamped source/model release archive. It does not require a physical camera and does not modify `src_backup` or `tests_backup`.
