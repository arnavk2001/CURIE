"""Phase 7 tests: docs and validation utilities."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_readme_exists_with_core_sections():
    readme = (ROOT / "README.md")
    assert readme.exists()

    text = readme.read_text(encoding="utf-8")
    assert "# CURIE Triangle Mesh System" in text
    assert "## Testing" in text
    assert "## Phase 7 Utilities" in text


def test_generate_test_report_script_dry_run(tmp_path: Path):
    output_file = tmp_path / "phase7_report.json"

    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "generate_test_report.py"),
        "--dry-run",
        "--output",
        str(output_file),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)

    assert proc.returncode == 0
    assert output_file.exists()

    data = json.loads(output_file.read_text(encoding="utf-8"))
    assert data["dry_run"] is True
    assert data["status"] == "passed"


def test_validate_scenarios_script_dry_run_lists_expected_groups():
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "validate_scenarios.py"),
        "--dry-run",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)

    assert proc.returncode == 0
    out = proc.stdout
    assert "core_contracts" in out
    assert "control_plane" in out
    assert "mesh_data_path" in out
    assert "websocket_events" in out
    assert "reliability_and_deploy" in out
