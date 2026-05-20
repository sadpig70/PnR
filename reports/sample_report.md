# PnR Non-Response Report

PnR stands for **Proof of Non-Response**.

This is exploratory accountability evidence, not legal certification.

## Summary

- events: 3
- actors: 3
- skipped invalid rows: 0
- validation warnings: 0
- critical events: 2
- high events: 0

## Actor Rollup

| Actor | Events | Mean | Max | Silent | Late | Deflective | Tier |
|---|---:|---:|---:|---:|---:|---:|---|
| AI-bio consortium | 1 | 99.6 | 99.6 | 0 | 0 | 1 | critical |
| LATAM cubesat operator | 1 | 94.33 | 94.33 | 1 | 0 | 0 | critical |
| commodity exchange | 1 | 31.13 | 31.13 | 0 | 0 | 0 | low |

## Top Events

- `PNR-S-002` AI-bio consortium :: deflective_response score=99.6 tier=critical
- `PNR-S-001` LATAM cubesat operator :: silent_non_response score=94.33 tier=critical
- `PNR-S-003` commodity exchange :: adequate_response score=31.13 tier=low
