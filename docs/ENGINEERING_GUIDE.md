# PnR Engineering Guide

PnR stands for **Proof of Non-Response**.

This guide is for an engineer or AI worker seeing the project for the first
time. It explains what to run, what each artifact means, and how to change the
system without breaking its core contract.

## 1. What You Are Building

PnR is a small accountability engine.

It answers this question:

> After a credible warning was issued, did the actor respond in time, respond
> adequately, deflect responsibility, or stay silent?

The current MVP is deliberately simple:

- input: CSV rows
- computation: deterministic Python scoring
- output: JSON event scores and Markdown report
- dependencies: Python standard library only

The simplicity is intentional. PnR should be easy to audit. A user must be able
to inspect one row and understand why it received a high score.

## 2. End-to-End Flow

```text
CSV event rows
  -> tools/pnr_score.py
  -> classify each event
  -> compute non_response_score
  -> assign accountability_tier
  -> aggregate actor rollups
  -> write JSON and Markdown
```

The CLI is:

```powershell
py -3 tools/pnr_score.py `
  --input data/pilot_events_20260520.csv `
  --output results/pnr_scores_20260520.json `
  --report reports/pnr_report_20260520.md
```

Full verification is:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verify.ps1
```

Cross-platform verification is:

```bash
python scripts/verify.py
```

## 3. Core Terms

| Term | Meaning |
|---|---|
| Warning | A dated notice, signal, alert, complaint, or disclosure request. |
| Actor | The organization expected to respond. |
| Deadline | The time by which response should occur. |
| Response | The observed reply or action, if any. |
| Response quality | A 0 to 1 estimate of whether the response is substantive. |
| Proof class | The response behavior class assigned by PnR. |
| Non-response score | Risk-weighted evidence score from 0 to 100. |
| Actor rollup | Aggregated scores and counts for one actor. |

## 4. Data Entry Rules

Each CSV row must describe one event, not a whole controversy.

Good row:

```text
A conjunction warning was issued to a cubesat operator at time T.
The response deadline was T+24h.
No maneuver response was observed by the deadline.
```

Bad row:

```text
Space traffic governance is weak.
```

The first row is measurable. The second is a theme.

## 5. Required Fields

The schema lives in `spec/non_response_schema.yaml`. There are 14 required
fields. The fields most likely to need judgment are:

- `response_quality`: 0 means no usable response, 1 means complete response.
- `risk_severity`: 0 to 10 domain-risk estimate.
- `evidence_strength`: 0 to 1 confidence in the warning and response evidence.
- `jurisdiction_complexity`: 0 to 1 estimate of cross-actor ambiguity.
- `impacted_population`: count of people, assets, vehicles, contracts, or other
  exposed units.

When uncertain, choose conservative values and explain the uncertainty in
`notes`.

## 6. Classification Logic

PnR assigns one proof class:

- `silent_non_response`: `response_at` is blank.
- `late_response`: `response_at` is after `deadline_at`.
- `deflective_response`: response exists, but `response_type` is evasive or
  `response_quality < 0.45`. This applies even when the response arrived before
  the deadline.
- `adequate_response`: response is timely, non-deflective, and has
  `response_quality >= 0.45`.

Deflective response types currently include:

- `no_jurisdiction_claim`
- `acknowledgement_only`
- `denial_only`

These are intentionally strict because the product thesis is that governance
failures often hide behind procedural acknowledgement.

## 7. Scoring Logic

The score combines five components:

- risk severity
- evidence strength
- delay or silence
- jurisdiction complexity
- impact scale

Weights: risk `0.32`, evidence `0.24`, delay `0.22`, jurisdiction `0.12`,
impact `0.10`.

Then a multiplier is applied by proof class. Silence and deflection increase
the score. Adequate response reduces it.

Read `spec/pnr_scoring_spec.md` before changing weights.

## 8. How To Add New Events

1. Copy `examples/sample_events.csv` or append to `data/pilot_events_20260520.csv`.
2. Give each row a stable `event_id`.
3. Use ISO-8601 timestamps like `2026-05-03T10:00:00Z`.
4. Leave `response_at` blank only when no response is observed.
5. Keep `actor` spelling identical across rows, or add a future
   `actor_canonical` field before mixing aliases.
6. Run `scripts/verify.ps1` or `python scripts/verify.py`.
7. Inspect the Markdown report before trusting the JSON.

## 9. How To Change The Scoring Model

Change order:

1. Update `spec/pnr_scoring_spec.md`.
2. Update `tools/pnr_score.py`.
3. Add or revise sample rows that expose the changed behavior.
4. Run `scripts/verify.ps1`.
5. Update `.pgf/status-PnR.json` if the workplan state changes.

Never change code first and leave the spec stale. In this project, the spec is
the contract and the script is the implementation.

## 10. Common Mistakes

- Scoring raw danger instead of response failure.
- Treating an acknowledgement as adequate response.
- Mixing many warnings into one row.
- Using vague actors like "the government" when a specific body is known.
- Treating PnR score as legal liability.
- Assuming `"FAA"` and `"Federal Aviation Administration"` roll up together.
  The current MVP groups actors by exact string.
- Forgetting that this is standalone exploratory output, not production AOX
  certification.

## 11. Minimal Acceptance Checklist

Before handing off:

- `powershell -ExecutionPolicy Bypass -File scripts\verify.ps1` passes.
- `python scripts/verify.py` passes in non-Windows environments.
- JSON output is valid.
- Input validation reports zero errors for release examples.
- Markdown report names the proof classes.
- Boundary text still says this is not legal certification.
- New fields, if any, are documented in `spec/non_response_schema.yaml`.
