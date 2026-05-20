# DESIGN-PnR

PnR stands for **Proof of Non-Response**.

PnR // Proof of Non-Response concrete MVP (done) @v:0.1
    ProductThesis // non-action becomes machine-readable accountability evidence (done)
    OnboardingDocs // explain system to first-time engineers and AI workers (done)
    DataContract // warning, deadline, actor response, and impact fields (done)
    ScoringModel // convert silence, delay, and deflection into a risk-weighted score (done) @dep:DataContract
    Prototype // runnable CLI producing JSON and Markdown reports (done) @dep:ScoringModel
    ValidationHardening // row validation, strict mode, deterministic output (done) @dep:Prototype
    Verification // sample and pilot runs with structural checks (done) @dep:ValidationHardening

## Reader Contract

This design must be understandable to a new engineer or AI worker without prior
IdeaFirst context. The reader should be able to answer:

- What is PnR?
- What data does it need?
- What does the score mean?
- What does the score not mean?
- Which command verifies the project?
- Where should future changes be documented?

## Product Thesis

PnR measures the accountability value of non-response.

Core claim:

> In governance-phase domains, silence is not missing data. It is evidence.

The MVP treats warning notices, response deadlines, actor responses, evidence
strength, and impact scale as a single audit object. The output is not legal
liability. It is a structured early-warning index showing which actors repeatedly
ignored, delayed, or deflected credible risk notices.

## Execution Shape

```text
PnR_MVP
    ReadEventCsv
        # input: examples/*.csv or data/*.csv
        # output: list[pnr_event]
    ClassifyResponse
        # silent_non_response | late_response | deflective_response | adequate_response
    ScoreEvent
        # output: non_response_score 0..100
    RollUpActors
        # output: mean/max score and proof-class counts by actor
    EmitReports
        # output: JSON for machines, Markdown for humans
    ValidateInputs
        # output: errors, warnings, skipped_rows
        # strict: any validation issue exits non-zero
```

## PPR

```python
def AI_score_non_response(event):
    status = classify_response(event.response_at, event.deadline_at, event.response_quality)
    delay = compute_delay_factor(status, event.response_at, event.deadline_at)
    base = weighted_sum(
        risk_severity=0.32,
        evidence_strength=0.24,
        delay_factor=0.22,
        jurisdiction_complexity=0.12,
        impacted_population=0.10,
    )
    score = apply_status_multiplier(base, status)
    return bounded(score, 0, 100)
```

```python
def AI_extend_pnr(new_domain):
    read README.md
    read docs/ENGINEERING_GUIDE.md
    read spec/non_response_schema.yaml
    add_rows_to_csv(new_domain)
    run scripts/verify.ps1
    inspect reports/*.md
    update spec before changing code
```

## Acceptance Criteria

- `tools/pnr_score.py` runs with only Python standard library.
- `examples/sample_events.csv` produces valid JSON.
- `data/pilot_events_20260520.csv` produces a Markdown report.
- Reports preserve the standalone boundary: this is exploratory evidence, not legal certification.
- First-time readers can run the project by following `README.md` and `docs/ENGINEERING_GUIDE.md`.
