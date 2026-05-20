$ErrorActionPreference = "Stop"

py -3 tools/pnr_score.py `
  --input examples/sample_events.csv `
  --output examples/sample_output.json `
  --report reports/sample_report.md `
  --strict `
  --frozen-time 2026-05-20T00:00:00Z

py -3 tools/pnr_score.py `
  --input data/pilot_events_20260520.csv `
  --output results/pnr_scores_20260520.json `
  --report reports/pnr_report_20260520.md `
  --strict `
  --frozen-time 2026-05-20T00:00:00Z

py -3 -m json.tool examples/sample_output.json > $null
py -3 -m json.tool results/pnr_scores_20260520.json > $null

$sample = Get-Content examples/sample_output.json -Raw | ConvertFrom-Json
$pilot = Get-Content results/pnr_scores_20260520.json -Raw | ConvertFrom-Json

if ($sample.event_scores.Count -ne 3) {
  throw "Expected 3 sample events"
}

if ($pilot.event_scores.Count -ne 8) {
  throw "Expected 8 pilot events"
}

if (-not (Test-Path reports/pnr_report_20260520.md)) {
  throw "Pilot report missing"
}

if ($pilot.boundary.legal_certification -ne $false) {
  throw "Boundary violation: legal_certification must be false"
}

if ($pilot.validation.errors.Count -ne 0) {
  throw "Expected zero validation errors"
}

if ($pilot.generated_at -ne "2026-05-20T00:00:00+00:00") {
  throw "Expected deterministic generated_at"
}

"PnR verification passed"
