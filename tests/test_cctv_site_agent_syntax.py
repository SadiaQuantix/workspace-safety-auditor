from __future__ import annotations

import ast
from pathlib import Path


def test_cctv_site_agent_script_has_valid_python_syntax():
    source = Path("scripts/run_cctv_site_agent.py").read_text(encoding="utf-8")
    ast.parse(source, filename="scripts/run_cctv_site_agent.py")
