# PnR Scoring Spec

PnR stands for **Proof of Non-Response**.

This document is the scoring contract. A developer or AI worker should update
this file before changing scoring code.

## Goal

PnR does not score "how dangerous is this domain?" in isolation. It scores:

> Given a credible warning, how strong is the evidence that an actor failed to
> respond adequately?

That distinction matters. A severe domain with a strong timely response should
not receive a high PnR score. A moderately severe event with total silence can
receive a high score because the product measures accountability failure.

## Score

```text
non_response_score =
  100 * (
    risk_severity_norm * 0.32 +
    evidence_strength * 0.24 +
    delay_factor * 0.22 +
    jurisdiction_complexity * 0.12 +
    impact_factor * 0.10
  ) * status_multiplier
```

The result is clamped to `[0, 100]`.

## Component Definitions

### `risk_severity_norm`

`risk_severity / 10`, clamped to `[0, 1]`.

This captures domain harm if the warning is ignored.

### `evidence_strength`

Confidence that the warning and observed response behavior are real. Use lower
values when the evidence is indirect, stale, or based on a weak source.

### `delay_factor`

Represents time behavior. The implementation is:

```text
if proof_class == silent_non_response:
    delay_factor = 1.0
elif response_at or deadline_at is missing:
    delay_factor = 0.6
elif response_at <= deadline_at:
    delay_factor = 0.15 if adequate_response else 0.55
else:
    allowed = max(deadline_at - warning_at, 1 second)
    late = response_at - deadline_at
    delay_factor = min(1.0, 0.55 + late / allowed)
```

The `late / allowed` normalization means lateness is measured relative to the
original warning window. Being 12 hours late on a 24-hour warning is worse than
being 12 hours late on a 30-day consultation.

If a timestamp has no timezone, the implementation assumes UTC. Strict
verification should prefer explicit `Z` or `+00:00` timestamps.

### `jurisdiction_complexity`

Measures how easy it is for actors to deflect responsibility. A high value means
the domain crosses agencies, countries, standards bodies, or public/private
boundaries.

### `impact_factor`

Computed from `impacted_population` using log scaling. This prevents huge
population numbers from overwhelming every other signal.

```text
impact_factor = min(1.0, log10(impacted_population + 1) / 6.0)
```

## Weights

| Component | Weight | Reason |
|---|---:|---|
| `risk_severity_norm` | 0.32 | ignoring severe warnings matters most |
| `evidence_strength` | 0.24 | weak evidence should not create strong accusations |
| `delay_factor` | 0.22 | PnR is specifically about response behavior |
| `jurisdiction_complexity` | 0.12 | deflection risk is higher in multi-owner domains |
| `impact_factor` | 0.10 | scale matters, but should not dominate |

Weights sum to `1.0`.

## Proof Classes

| Class | Meaning |
|---|---|
| `silent_non_response` | no response before scoring time |
| `late_response` | response arrived after deadline |
| `deflective_response` | response exists but quality is weak or jurisdiction is denied |
| `adequate_response` | timely response with sufficient quality |

`deflective_response` is intentionally independent of timeliness. A response
that arrives before the deadline is still deflective if it denies jurisdiction,
only acknowledges receipt, denies without substance, or has `response_quality <
0.45`.

## Status Multipliers

| Class | Multiplier | Reason |
|---|---:|---|
| `silent_non_response` | 1.18 | total silence is the strongest PnR signal |
| `deflective_response` | 1.08 | weak or evasive response is still response failure |
| `late_response` | 0.95 | lateness matters, but some substance may exist |
| `adequate_response` | 0.55 | response exists, so PnR risk should fall |

## Tiers

| Tier | Score |
|---|---|
| `critical` | `>= 75` |
| `high` | `>= 60` |
| `watch` | `>= 40` |
| `low` | `< 40` |

## Interpretation

`critical` means investigate first. It does not mean guilty.

`high` means there is a serious response gap, but the evidence or severity may
be less extreme.

`watch` means keep the event in a monitoring queue.

`low` means the response pattern is not currently a priority for PnR.

## Worked Example

If an actor receives a safety warning, misses the deadline, and later says "not
our jurisdiction" with weak evidence of mitigation:

```text
risk_severity_norm = 0.90
evidence_strength = 0.88
delay_factor = 1.00
jurisdiction_complexity = 0.90
impact_factor = 0.95
status_multiplier = 1.08
```

This becomes a critical non-response signal because both the domain risk and
the response behavior are bad.

## Boundary

The score is an audit-prioritization signal. It is not legal liability.
