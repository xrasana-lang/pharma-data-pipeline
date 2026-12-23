# Pharmaceutical Data Quality Pipeline

> A reproducible Python pipeline for turning inconsistent pharmaceutical inventory, procurement, reagent, and waste records into trusted, analysis-ready outputs.

<div align="center">

[![CI](https://github.com/xrasana-lang/pharma-data-pipeline/actions/workflows/ci.yml/badge.svg)](https://github.com/xrasana-lang/pharma-data-pipeline/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-data%20processing-150458?logo=pandas&logoColor=white)
![Parquet](https://img.shields.io/badge/Output-Parquet-50ABF1)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-portfolio%20project-0F766E)

</div>

## At a glance

This project investigates why pharmaceutical reagent stock is wasted and builds a defensible data-quality foundation for answering that question. It profiles confidential Excel workbooks, standardises inconsistent fields, writes typed Parquet outputs, runs field and relationship checks, and records the reasoning behind every important decision.

The pipeline is deliberately conservative: it repairs only what the evidence supports, preserves original values where possible, and documents unresolved issues instead of silently inventing corrections.

### Evidence snapshot

| Scope | Documented finding |
|---|---:|
| Purchase orders analysed | **4,000** |
| Batches analysed | **6,000** |
| Waste transactions analysed | **2,000** |
| Reagents analysed | **250** |
| Repeated PO numbers repaired | **17** |
| Invalid expiry dates flagged | **14** |
| Missing hazard classes handled | **82** |
| Waste-cost rows matching quantity × unit cost | **0 / 2,000** |

> The figures above come from the documented decisions in [`docs/decisions.md`](docs/decisions.md). The confidential source workbooks are not committed to this repository.

## Pipeline architecture

```mermaid
flowchart LR
    subgraph INPUT["Confidential inputs"]
        RAW["Excel workbooks\nraw operational records"]
    end

    subgraph PREP["Prepare and understand"]
        PROFILE["Profile tables\nnulls · types · duplicates"]
        CLEAN["Clean and standardise\ndates · labels · identifiers"]
    end

    subgraph QUALITY["Quality gates"]
        FIELD["Field checks\nvalidity · ranges · missingness"]
        REL["Relationship checks\nkeys · dates · cross-table links"]
        RULES["Business-rule checks\ncosts · expiry · sequences"]
    end

    subgraph OUTPUT["Trusted outputs"]
        PARQUET["Typed Parquet\ndata/processed/"]
        FINDINGS["Findings and flags\ntraceable decisions"]
    end

    RAW --> PROFILE --> CLEAN --> PARQUET
    PARQUET --> FIELD
    PARQUET --> REL
    PARQUET --> RULES
    FIELD --> FINDINGS
    REL --> FINDINGS
    RULES --> FINDINGS

    classDef source fill:#E0F2FE,stroke:#0284C7,color:#0C4A6E
    classDef process fill:#ECFDF5,stroke:#0F766E,color:#134E4A
    classDef quality fill:#FFF7ED,stroke:#EA580C,color:#7C2D12
    classDef output fill:#F0FDF4,stroke:#16A34A,color:#14532D
    class RAW source
    class PROFILE,CLEAN process
    class FIELD,REL,RULES quality
    class PARQUET,FINDINGS output
```

A source-controlled version of the diagram is also available at [`docs/architecture.mmd`](docs/architecture.mmd), with a rendered preview at [`docs/architecture.png`](docs/architecture.png).

![Pharmaceutical data-quality pipeline architecture](docs/architecture.png)

## What the pipeline does

1. **Profiles** the source tables without modifying the raw workbooks.
2. **Standardises** types, dates, labels, identifiers, and missing values.
3. **Writes** cleaned, typed Parquet outputs to `data/processed/`.
4. **Validates** field values, dates, costs, identifiers, and cross-table relationships.
5. **Documents** evidence, assumptions, limitations, and reversible decisions.

## Quality findings at a glance

```mermaid
pie title Documented issue and decision mix
    "Standardised or repaired" : 4
    "Flagged and retained" : 3
    "Documented, not fixed" : 5
```

The visual summary in [`docs/visual-quality-summary.md`](docs/visual-quality-summary.md) expands these findings into a scan-friendly scorecard.

## Key decisions

| Decision | Treatment | Why it matters |
|---|---|---|
| Supplier-name variants | Standardised `Merck`, `Merck SA`, and `MERCK` to `Merck` | Makes supplier breakdowns consistent while preserving supplier IDs |
| Mixed purchase-order dates | Parsed three date formats into a real date type | Prevents invalid date comparisons and enables delivery-gap checks |
| Repeated purchase-order numbers | Repaired 17 values by row position and retained the originals | Restores the strong sequence evidence without hiding the correction |
| Invalid batch expiry dates | Set 14 impossible dates to missing and added a flag | Avoids using dates that contradict manufacture dates |
| Waste cost | Recalculated from quantity × reagent unit cost and retained recorded cost | Establishes a documented analytical rule while preserving the source value |
| Unreliable cross-table links | Left unresolved and excluded from affected analyses | Prevents false certainty where the source evidence is contradictory |

See the full audit-style matrix in [`docs/decision-matrix.md`](docs/decision-matrix.md) and the detailed reasoning in [`docs/decisions.md`](docs/decisions.md).

## Repository structure

```text
.
├── data/
│   ├── raw/                 # confidential source workbooks; not committed
│   ├── sample/              # synthetic sample workbook (committed; no real data)
│   └── processed/           # generated typed Parquet outputs; not committed
├── docs/
│   ├── architecture.mmd     # source-controlled pipeline diagram
│   ├── architecture.png     # rendered architecture preview
│   ├── decision-matrix.md   # visual summary of treatment and confidence
│   ├── decisions.md         # evidence and reasoning for decisions
│   └── visual-quality-summary.md
├── src/pharma_pipeline/     # pipeline package: config, clean, checks, profile
├── src/pharma_pipeline/     # pipeline package: config, clean, checks, profile, report
├── tests/                   # pytest suite — one test module per decision rule
├── run_pipeline.py          # single entry point (clean -> Parquet -> checks -> manifest)
├── pyproject.toml
└── uv.lock
```

## Running the project

The confidential source workbooks are not distributed with the repository, but a synthetic sample with the same schema and planted defects is committed at `data/sample/pharma_sample.xlsx` (regenerate it any time with `uv run python -m pharma_pipeline.sample_data`). Try the whole pipeline on the sample:

```bash
uv sync
uv run python run_pipeline.py --sample
```

With authorised data in `data/raw/Ubuntu_Pharma_Inventory_Dataset.xlsx`, run the same command without `--sample`. The pipeline writes typed Parquet plus a `run_manifest.json` (input hash, rows in/out, per-decision counts, check results) to `data/processed/`, and exits non-zero if any FAIL-severity check fails. WARN-severity findings are the documented-not-fixed issues (D2, D6, D8, D10, D12) — reported, never hidden.

Generate the HTML quality report and chart PNGs from the latest run with:

```bash
uv run python -m pharma_pipeline.report
```

This writes `data/processed/quality_report.html` (evidence scorecard, D10 receipt-lag histogram, D11 cost reconciliation, waste breakdowns, batch status + interventions, missingness, check table) plus individual charts in `data/processed/charts/`. Everything is computed from the current Parquet outputs and manifest, so the visuals always match the data.

The pipeline also writes **analysis tables** answering why stock is wasted, using only the columns D10/D12 deem trustworthy (waste's own reason/reagent/department/date/quantity/cost; planned lead times from D3-verified dates; never the unreliable receipt/waste-batch links):

- `waste_summary.parquet` — waste quantity and recalculated cost by reason, department, and reagent
- `expiry_risk.parquet` — Active batches expiring within 90/180/365 days, with value at risk at current unit cost
- `supplier_lead_times.parquet` — planned lead-time stats per supplier

Verify the pandas checks against SQL with the DuckDB layer (loads the Parquet files, exposes analysis views, asserts SQL/pandas parity on every relationship check):

```bash
uv run python -m pharma_pipeline.duckdb_layer
```

The cleaned tables also carry the WARN limitations as flag columns, so they travel with the data: `Receipt_Before_Order_Flag` and `Days_Order_To_Receipt` (D10) on receipts; `Waste_Before_Manufacture_Flag`, `Waste_Before_Expiry_Flag`, `Expired_Reason_On_NonExpired_Batch_Flag` and `Reagent_Mismatch_With_Batch_Flag` (D12) on waste; `Storage_Type_Range_Mismatch_Flag` (D6) on batches. Input sheets are validated against schema contracts in `config.py` at load time.

Run the test suite and linter with:

```bash
uv run pytest -q
uv run ruff check src tests run_pipeline.py
```

CI (`.github/workflows/ci.yml`) runs ruff, pytest with a coverage gate, and smoke-runs the pipeline, report generator, and DuckDB parity checks on the sample for Python 3.12 and 3.13 on every push and pull request. A separate workflow publishes the sample-based quality report to GitHub Pages, and gitleaks scans history to guarantee no confidential data or credentials enter the repo.

## What this demonstrates

- Python-based ingestion, profiling, transformation, and validation
- Reproducible environments with `uv` and a locked dependency set, plus automated tests and CI
- Handling inconsistent dates, labels, identifiers, missing values, and invalid records
- Data-quality checks across tables and business relationships
- Typed Parquet outputs for downstream analysis
- Traceable and reversible decisions instead of silent data changes
- Domain-aware interpretation of pharmaceutical inventory and waste workflows
- Documentation of assumptions, unresolved issues, and next engineering steps

## Limitations and next steps

This is a portfolio learning project rather than a production deployment. The confidential workbooks are not distributed; the committed sample is synthetic and smaller than the real data, so the evidence snapshot above comes from the documented decisions, not from the sample. The repository focuses on pipeline design, quality reasoning, reproducibility, and documentation.

Next steps: deeper integrity checks (batch→storage and waste→batch/reagent orphans, duplicate-key detection), property-based tests for the date parser and PO-repair guard, and a golden-file regression test using anonymised aggregate counts from the real data.
