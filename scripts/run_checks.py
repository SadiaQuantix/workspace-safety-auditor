"""Run local syntax and automated tests using the current Python environment."""

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    files = [p for folder in ("src", "tests", "scripts") for p in (ROOT / folder).rglob("*.py")]
    for path in files:
        ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    print(f"Syntax checked: {len(files)} files", flush=True)
    return subprocess.run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
