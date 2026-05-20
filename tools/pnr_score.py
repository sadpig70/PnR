#!/usr/bin/env python3
"""Compute Proof of Non-Response scores from CSV event records."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path


DEFLECTIVE_TYPES = {"no_jurisdiction_claim", "acknowledgement_only", "denial_only"}
REQUIRED_FIELDS = [
    "event_id",
    "domain",
    "warning_source",
    "actor",
    "actor_type",
    "warning_at",
    "deadline_at",
    "response_at",
    "response_type",
    "response_quality",
    "risk_severity",
    "evidence_strength",
    "jurisdiction_complexity",
    "impacted_population",
]
NUMERIC_RANGES = {
    "response_quality": (0.0, 1.0),
    "risk_severity": (0.0, 10.0),
    "evidence_strength": (0.0, 1.0),
    "jurisdiction_complexity": (0.0, 1.0),
}


def parse_time(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def num(row: dict[str, str], key: str, default: float = 0.0) -> float:
    raw = (row.get(key) or "").strip()
    if not raw:
        return default
    return float(raw)


def validation_issue(row_number: int, event_id: str, severity: str, message: str) -> dict[str, object]:
    return {
        "row": row_number,
        "event_id": event_id or None,
        "severity": severity,
        "message": message,
    }


def validate_row(
    row: dict[str, str],
    row_number: int,
    seen_event_ids: set[str],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """Validate one CSV row against the documented PnR event contract."""
    errors: list[dict[str, object]] = []
    warnings: list[dict[str, object]] = []
    event_id = (row.get("event_id") or "").strip()

    for field in REQUIRED_FIELDS:
        if field == "response_at":
            continue
        if not (row.get(field) or "").strip():
            errors.append(validation_issue(row_number, event_id, "error", f"missing required field: {field}"))

    if event_id:
        if event_id in seen_event_ids:
            errors.append(validation_issue(row_number, event_id, "error", "duplicate event_id"))
        seen_event_ids.add(event_id)

    for field in ("warning_at", "deadline_at", "response_at"):
        raw = (row.get(field) or "").strip()
        if not raw:
            continue
        try:
            parsed = parse_time(raw)
        except ValueError as exc:
            errors.append(validation_issue(row_number, event_id, "error", f"invalid {field}: {exc}"))
            continue
        if parsed and ("+" not in raw and not raw.endswith("Z")):
            warnings.append(
                validation_issue(row_number, event_id, "warning", f"{field} has no timezone; assuming UTC")
            )

    warning_at = parse_time(row.get("warning_at", "")) if not errors else None
    deadline_at = parse_time(row.get("deadline_at", "")) if not errors else None
    if warning_at and deadline_at and deadline_at < warning_at:
        errors.append(validation_issue(row_number, event_id, "error", "deadline_at is earlier than warning_at"))

    for field, (low, high) in NUMERIC_RANGES.items():
        raw = (row.get(field) or "").strip()
        if not raw:
            continue
        try:
            value = float(raw)
        except ValueError:
            errors.append(validation_issue(row_number, event_id, "error", f"{field} is not numeric"))
            continue
        if value < low or value > high:
            warnings.append(
                validation_issue(
                    row_number,
                    event_id,
                    "warning",
                    f"{field}={value} outside [{low}, {high}]; scoring will clamp",
                )
            )

    impacted_raw = (row.get("impacted_population") or "").strip()
    if impacted_raw:
        try:
            impacted = float(impacted_raw)
        except ValueError:
            errors.append(validation_issue(row_number, event_id, "error", "impacted_population is not numeric"))
        else:
            if impacted < 0:
                warnings.append(
                    validation_issue(
                        row_number,
                        event_id,
                        "warning",
                        "impacted_population is negative; scoring will treat impact as 0",
                    )
                )

    return errors, warnings


def impact_factor(impacted_population: float) -> float:
    if impacted_population <= 0:
        return 0.0
    return min(1.0, math.log10(impacted_population + 1) / 6.0)


def classify(row: dict[str, str]) -> str:
    response_at = parse_time(row.get("response_at", ""))
    deadline_at = parse_time(row.get("deadline_at", ""))
    response_type = (row.get("response_type") or "").strip()
    quality = num(row, "response_quality")

    if response_at is None:
        return "silent_non_response"
    if deadline_at is not None and response_at > deadline_at:
        if response_type in DEFLECTIVE_TYPES or quality < 0.45:
            return "deflective_response"
        return "late_response"
    if response_type in DEFLECTIVE_TYPES or quality < 0.45:
        return "deflective_response"
    return "adequate_response"


def delay_factor(row: dict[str, str], proof_class: str) -> float:
    if proof_class == "silent_non_response":
        return 1.0

    response_at = parse_time(row.get("response_at", ""))
    deadline_at = parse_time(row.get("deadline_at", ""))
    warning_at = parse_time(row.get("warning_at", ""))
    if not response_at or not deadline_at:
        return 0.6
    if response_at <= deadline_at:
        return 0.15 if proof_class == "adequate_response" else 0.55

    allowed = max((deadline_at - (warning_at or deadline_at)).total_seconds(), 1.0)
    late = (response_at - deadline_at).total_seconds()
    return min(1.0, 0.55 + late / allowed)


def status_multiplier(proof_class: str) -> float:
    return {
        "silent_non_response": 1.18,
        "deflective_response": 1.08,
        "late_response": 0.95,
        "adequate_response": 0.55,
    }[proof_class]


def tier(score: float) -> str:
    if score >= 75:
        return "critical"
    if score >= 60:
        return "high"
    if score >= 40:
        return "watch"
    return "low"


def score_event(row: dict[str, str]) -> dict[str, object]:
    proof = classify(row)
    risk = min(max(num(row, "risk_severity") / 10.0, 0.0), 1.0)
    evidence = min(max(num(row, "evidence_strength"), 0.0), 1.0)
    jurisdiction = min(max(num(row, "jurisdiction_complexity"), 0.0), 1.0)
    impact = impact_factor(num(row, "impacted_population"))
    delay = delay_factor(row, proof)
    raw = (
        risk * 0.32
        + evidence * 0.24
        + delay * 0.22
        + jurisdiction * 0.12
        + impact * 0.10
    )
    score = max(0.0, min(100.0, raw * status_multiplier(proof) * 100.0))

    return {
        "event_id": row["event_id"],
        "domain": row["domain"],
        "actor": row["actor"],
        "actor_type": row["actor_type"],
        "proof_class": proof,
        "non_response_score": round(score, 2),
        "accountability_tier": tier(score),
        "components": {
            "risk": round(risk, 3),
            "evidence": round(evidence, 3),
            "delay": round(delay, 3),
            "jurisdiction": round(jurisdiction, 3),
            "impact": round(impact, 3),
        },
        "notes": row.get("notes", ""),
    }


def rollup(events: list[dict[str, object]]) -> list[dict[str, object]]:
    by_actor: dict[str, list[dict[str, object]]] = defaultdict(list)
    for event in events:
        by_actor[str(event["actor"])].append(event)

    rows = []
    for actor, items in by_actor.items():
        scores = [float(item["non_response_score"]) for item in items]
        counts = defaultdict(int)
        for item in items:
            counts[str(item["proof_class"])] += 1
        rows.append(
            {
                "actor": actor,
                "events": len(items),
                "mean_score": round(sum(scores) / len(scores), 2),
                "max_score": round(max(scores), 2),
                "silent_count": counts["silent_non_response"],
                "late_count": counts["late_response"],
                "deflective_count": counts["deflective_response"],
                "top_tier": tier(max(scores)),
            }
        )
    rows.sort(key=lambda row: (row["max_score"], row["mean_score"]), reverse=True)
    return rows


def write_report(path: Path, result: dict[str, object]) -> None:
    events = result["event_scores"]
    actors = result["actor_rollups"]
    validation = result["validation"]
    lines = [
        "# PnR Non-Response Report",
        "",
        "PnR stands for **Proof of Non-Response**.",
        "",
        "This is exploratory accountability evidence, not legal certification.",
        "",
        "## Summary",
        "",
        f"- events: {len(events)}",
        f"- actors: {len(actors)}",
        f"- skipped invalid rows: {len(validation['skipped_rows'])}",
        f"- validation warnings: {len(validation['warnings'])}",
        f"- critical events: {sum(1 for e in events if e['accountability_tier'] == 'critical')}",
        f"- high events: {sum(1 for e in events if e['accountability_tier'] == 'high')}",
        "",
        "## Actor Rollup",
        "",
        "| Actor | Events | Mean | Max | Silent | Late | Deflective | Tier |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for actor in actors:
        lines.append(
            f"| {actor['actor']} | {actor['events']} | {actor['mean_score']} | {actor['max_score']} | "
            f"{actor['silent_count']} | {actor['late_count']} | {actor['deflective_count']} | {actor['top_tier']} |"
        )
    lines.extend(["", "## Top Events", ""])
    top = sorted(events, key=lambda event: event["non_response_score"], reverse=True)[:10]
    for event in top:
        lines.append(
            f"- `{event['event_id']}` {event['actor']} :: {event['proof_class']} "
            f"score={event['non_response_score']} tier={event['accountability_tier']}"
        )
    if validation["errors"] or validation["warnings"]:
        lines.extend(["", "## Validation Notes", ""])
        for issue in validation["errors"] + validation["warnings"]:
            lines.append(
                f"- {issue['severity']} row={issue['row']} event={issue['event_id']}: {issue['message']}"
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def emit_issues(issues: list[dict[str, object]]) -> None:
    for issue in issues:
        print(
            f"PnR {issue['severity']} row={issue['row']} event={issue['event_id']}: {issue['message']}",
            file=sys.stderr,
        )


def run(input_path: Path, *, strict: bool = False, frozen_time: str | None = None) -> dict[str, object]:
    with input_path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    seen_event_ids: set[str] = set()
    validation_errors: list[dict[str, object]] = []
    validation_warnings: list[dict[str, object]] = []
    valid_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, object]] = []

    for index, row in enumerate(rows, start=2):
        errors, warnings = validate_row(row, index, seen_event_ids)
        validation_errors.extend(errors)
        validation_warnings.extend(warnings)
        if errors:
            skipped_rows.append(
                {
                    "row": index,
                    "event_id": (row.get("event_id") or "").strip() or None,
                    "reason": "; ".join(str(error["message"]) for error in errors),
                }
            )
            continue
        valid_rows.append(row)

    issues = validation_errors + validation_warnings
    emit_issues(issues)
    if strict and issues:
        raise ValueError(f"strict validation failed with {len(issues)} issue(s)")

    event_scores = [score_event(row) for row in valid_rows]
    event_scores.sort(key=lambda row: row["non_response_score"], reverse=True)
    generated_at = parse_time(frozen_time).isoformat() if frozen_time else datetime.now(timezone.utc).isoformat()
    return {
        "schema_version": "0.1",
        "generated_at": generated_at,
        "source": str(input_path),
        "event_scores": event_scores,
        "actor_rollups": rollup(event_scores),
        "validation": {
            "strict": strict,
            "errors": validation_errors,
            "warnings": validation_warnings,
            "skipped_rows": skipped_rows,
        },
        "boundary": {
            "legal_certification": False,
            "production_aox_certified": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="fail if any validation error or warning is found")
    parser.add_argument("--frozen-time", help="ISO timestamp to use as generated_at for deterministic output")
    args = parser.parse_args()

    try:
        result = run(args.input, strict=args.strict, frozen_time=args.frozen_time)
    except ValueError as exc:
        print(f"PnR validation failed: {exc}", file=sys.stderr)
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.report:
        write_report(args.report, result)
    print(f"PnR scored {len(result['event_scores'])} events -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
