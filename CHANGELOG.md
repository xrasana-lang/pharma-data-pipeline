# Changelog

All notable changes to this project are documented here, following
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.4.0] - 2026-12-23

### Added
- Analytical layer (`pharma_pipeline.analysis`) answering why stock is
  wasted, using only D10/D12-trusted columns: `waste_summary`,
  `expiry_risk` (90/180/365-day horizons with value at risk), and
  `supplier_lead_times` (planned dates only, per D3).
- DuckDB layer (`pharma_pipeline.duckdb_layer`): loads cleaned Parquet,
  exposes analysis views, and asserts SQL/pandas parity on every
  relationship check.
- GitHub Pages workflow publishing the sample-based quality report;
  gitleaks secrets scan; Dependabot; pre-commit config (ruff + gitleaks);
  CI coverage gate (60%) and DuckDB parity step.

## [0.3.0] - 2026-12-23

### Added
- WARN flag columns so documented limitations travel with the cleaned
  data: D10 receipt flags, D12 waste-vs-batch flags, D6 storage
  type/range mismatch flag (no values altered).
- Input schema contracts (`EXPECTED_COLUMNS`) validated at load time.
- Source-table profiling recorded in `run_manifest.json`.
- Generated visual report (`pharma_pipeline.report`): standalone HTML
  quality report plus evidence scorecard, D10 receipt-lag histogram,
  D11 cost reconciliation, waste breakdowns, batch status/interventions
  and missingness charts.
- Synthetic sample workbook generator with planted D1–D12 defects, so
  the pipeline runs without the confidential workbooks.
- Architecture diagram v2 (sample input, FAIL/WARN gates, manifest, report).

### Changed
- 23 standalone scripts refactored into the `pharma_pipeline` package
  with a single entry point (`run_pipeline.py`); legacy scripts kept as
  deprecated shims.
- Print-only checks converted to a FAIL/WARN severity model with exit
  codes.
- `requires-python` lowered from >=3.14 to >=3.12.

## [0.1.0] - 2026-11-04

- Initial portfolio pipeline: profile/clean/check scripts, typed Parquet
  outputs, and the D1–D12 decision documentation.
