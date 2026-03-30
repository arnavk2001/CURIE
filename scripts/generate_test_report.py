#!/usr/bin/env python3
"""Generate a structured test report from pytest output."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def parse_summary(output: str) -> dict:
    """Parse standard pytest summary counts from output text."""
    summary = {
        "passed": 0,
        "failed": 0,
        "errors": 0,
        "warnings": 0,
        "skipped": 0,
    }

    patterns = {
        "passed": r"(\d+)\s+passed",
        "failed": r"(\d+)\s+failed",
        "errors": r"(\d+)\s+error",
        "warnings": r"(\d+)\s+warning",
        "skipped": r"(\d+)\s+skipped",
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, output)
        if match:
            summary[key] = int(match.group(1))

    return summary


def run_pytest(pytest_args: list[str]) -> tuple[int, str]:
    """Run pytest and capture combined output."""
    cmd = [sys.executable, "-m", "pytest", *pytest_args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    output = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, output


def build_report(returncode: int, output: str, command: list[str], dry_run: bool) -> dict:
    """Construct report document."""
    summary = parse_summary(output)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "command": command,
        "dry_run": dry_run,
        "exit_code": returncode,
        "status": "passed" if returncode == 0 else "failed",
        "summary": summary,
        "raw_output_tail": "\n".join(output.splitlines()[-40:]),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a JSON test report from pytest")
    parser.add_argument("--output", default="test_reports/latest_report.json")
    parser.add_argument("--dry-run", action="store_true", help="Do not execute pytest")
    parser.add_argument(
        "--pytest-args",
        nargs=argparse.REMAINDER,
        default=["tests/", "-q", "--tb=short"],
        help="Arguments passed to pytest",
    )
    args = parser.parse_args()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    command = [sys.executable, "-m", "pytest", *args.pytest_args]

    if args.dry_run:
        report = build_report(0, "dry run only", command, dry_run=True)
    else:
        returncode, output = run_pytest(args.pytest_args)
        report = build_report(returncode, output, command, dry_run=False)

    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Report written to {output_path}")

    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
