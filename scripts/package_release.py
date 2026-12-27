"""Package project source and the local model into a new release archive."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def release_files(root):
    fixed = ["README.md", "requirements.txt", "requirements-dev.txt", "packages.txt",
             "models/best.pt", "docs/ARCHITECTURE.md", "docs/FIELD_EVALUATION.md",
             "docs/DEPLOYMENT.md", "docs/DEMO.md"]
    files = [root / name for name in fixed]
    for folder in ("src", "tests"):
        files.extend(p for p in (root / folder).rglob("*.py")
                     if "__pycache__" not in p.parts and "backup" not in p.stem.lower())
    files.extend(root / "scripts" / name for name in (
        "run_checks.py", "smoke_model.py", "smoke_dashboard.py", "benchmark_tracking.py", "benchmark_pipeline.py",
        "evaluate_ppe_quality.py", "evaluate_threshold_holdout.py", "inspect_field_dataset.py", "evaluate_field_fixed.py", "create_demo_clip.py", "package_release.py",
    ))
    missing = [p for p in files if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing release file: {missing[0]}")
    return sorted(set(files))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    files = release_files(ROOT)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.output, "x", compression=ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())
    print(f"Packaged {len(files)} files into {args.output}")


if __name__ == "__main__":
    main()
