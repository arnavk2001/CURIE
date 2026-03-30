#!/usr/bin/env python3
"""Run scenario-focused validation sets for CURIE phases."""

from __future__ import annotations

import argparse
import subprocess
import sys


SCENARIOS: dict[str, list[str]] = {
    "core_contracts": [
        "tests/test_phase0_phase1.py",
        "tests/test_phase2_verification.py",
    ],
    "control_plane": [
        "tests/test_phase3_api.py",
        "tests/test_phase3_cloud.py",
    ],
    "mesh_data_path": [
        "tests/test_phase4_mesh.py",
    ],
    "websocket_events": [
        "tests/test_phase5_websocket.py",
    ],
    "reliability_and_deploy": [
        "tests/test_phase6_deployment.py",
        "tests/test_phase6_reliability.py",
    ],
}


def run_scenario(name: str, tests: list[str]) -> tuple[str, int]:
    """Execute one scenario pytest command and return result."""
    cmd = [sys.executable, "-m", "pytest", *tests, "-q", "--tb=short"]
    proc = subprocess.run(cmd)
    return name, proc.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate phase scenarios")
    parser.add_argument("--dry-run", action="store_true", help="Print scenarios without running pytest")
    args = parser.parse_args()

    if args.dry_run:
        for name, tests in SCENARIOS.items():
            print(f"{name}: {' '.join(tests)}")
        return 0

    failures = []
    for name, tests in SCENARIOS.items():
        print(f"[SCENARIO] {name}")
        _, rc = run_scenario(name, tests)
        if rc != 0:
            failures.append(name)

    if failures:
        print("Failed scenarios:", ", ".join(failures))
        return 1

    print("All scenarios passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
