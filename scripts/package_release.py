"""Package the complete project source, docs, CCTV connector and local model.

The release archive is created only at a new path; existing archives are never
overwritten. Backup folders and generated runtime data are excluded.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]

FIXED_FILES = (
    "README.md",
    "requirements.txt",
    "requirements-dev.txt",
    "packages.txt",
    "docs/ARCHITECTURE.md",
    "docs/FIELD_EVALUATION.md",
    "docs/DEPLOYMENT.md",
    "docs/DEMO.md",
    "docs/CCTV_INTEGRATION.md",
    "docs/LOCAL_RTSP_RELAY.md",
    "docs/PORTFOLIO.md",
    "installer/WorkspaceSafetyCCTV.iss",
    "supabase/migrations/20261228111552_user_data_isolation_and_private_evidence.sql",
    "supabase/migrations/20261230082847_user_owned_cctv_camera_registry.sql",
    "supabase/migrations/20261230084247_account_scoped_remote_cctv_frame_relay.sql",
    "supabase/migrations/20261230084429_owner_folder_storage_policies_for_private_evidence.sql",
)

SCRIPT_FILES = (
    "run_checks.py", "smoke_model.py", "smoke_dashboard.py",
    "benchmark_tracking.py", "benchmark_pipeline.py",
    "evaluate_ppe_quality.py", "evaluate_threshold_holdout.py",
    "inspect_field_dataset.py", "evaluate_field_fixed.py",
    "create_demo_clip.py", "package_release.py",
    "build_cctv_connector.ps1", "verify_cctv_connector.ps1",
    "run_cctv_site_agent.py", "discover_onvif_cameras.py",
    "run_rtsp_relay.py", "run_cctv_remote_free.ps1", "finalize_project.ps1",
)


def _model_path(root: Path) -> Path:
    candidates = (
        root / "outputs" / "runs" / "ppe_yolo11n_full" / "weights" / "best.pt",
        root / "models" / "best.pt",
    )
    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size >= 1_000_000:
            return candidate
    expected = " or ".join(str(path.relative_to(root)) for path in candidates)
    raise FileNotFoundError(f"Trained PPE model not found or unexpectedly small. Expected: {expected}")


def release_files(root: Path) -> list[Path]:
    files = [root / name for name in FIXED_FILES]
    files.append(_model_path(root))
    for folder in ("src", "tests"):
        files.extend(
            path for path in (root / folder).rglob("*.py")
            if "__pycache__" not in path.parts and "backup" not in path.stem.lower()
        )
    files.extend(root / "scripts" / name for name in SCRIPT_FILES)
    missing = [path for path in files if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing release file: {missing[0].relative_to(root)}")
    return sorted(set(files))


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a complete Workspace Safety Auditor release archive.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    files = release_files(ROOT)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "x", compression=ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())
    print(f"Packaged {len(files)} files into {output}")
    print("Included the local trained PPE model, tests, CCTV connector, migrations and documentation.")


if __name__ == "__main__":
    main()
