#!/usr/bin/env python3
"""Cross-platform PnR verification runner."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FROZEN_TIME = "2026-05-20T00:00:00Z"


def run_command(args: list[str]) -> None:
    subprocess.run(args, cwd=ROOT, check=True)


def load_json(path: str) -> dict[str, object]:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def main() -> int:
    py = sys.executable
    run_command(
        [
            py,
            "tools/pnr_score.py",
            "--input",
            "examples/sample_events.csv",
            "--output",
            "examples/sample_output.json",
            "--report",
            "reports/sample_report.md",
            "--strict",
            "--frozen-time",
            FROZEN_TIME,
        ]
    )
    run_command(
        [
            py,
            "tools/pnr_score.py",
            "--input",
            "data/pilot_events_20260520.csv",
            "--output",
            "results/pnr_scores_20260520.json",
            "--report",
            "reports/pnr_report_20260520.md",
            "--strict",
            "--frozen-time",
            FROZEN_TIME,
        ]
    )

    sample = load_json("examples/sample_output.json")
    pilot = load_json("results/pnr_scores_20260520.json")

    if len(sample["event_scores"]) != 3:
        raise AssertionError("Expected 3 sample events")
    if len(pilot["event_scores"]) != 8:
        raise AssertionError("Expected 8 pilot events")
    if pilot["boundary"]["legal_certification"] is not False:
        raise AssertionError("Boundary violation: legal_certification must be false")
    if pilot["validation"]["errors"]:
        raise AssertionError("Expected zero validation errors")
    if pilot["generated_at"] != "2026-05-20T00:00:00+00:00":
        raise AssertionError("Expected deterministic generated_at")
    if not (ROOT / "reports/pnr_report_20260520.md").exists():
        raise AssertionError("Pilot report missing")

    print("PnR verification passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
