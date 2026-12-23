# Pharmaceutical Data Quality Pipeline

> A reproducible Python pipeline for turning inconsistent pharmaceutical inventory, procurement, reagent, and waste records into trusted, analysis-ready outputs.

<div align="center">

![Python](https://img.shields.io/badge/Python-3.14%2B-3776AB?logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-data%20processing-150458?logo=pandas&logoColor=white)
![Parquet](https://img.shields.io/badge/Output-Parquet-50ABF1)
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
│   └── processed/           # generated typed Parquet outputs; not committed
├── docs/
│   ├── architecture.mmd     # source-controlled pipeline diagram
│   ├── architecture.png     # rendered architecture preview
│   ├── decision-matrix.md   # visual summary of treatment and confidence
│   ├── decisions.md         # evidence and reasoning for decisions
│   └── visual-quality-summary.md
├── src/
│   ├── profile_*.py         # source-table profiling scripts
│   ├── clean_*.py           # cleaning and transformation scripts
│   └── check_*.py           # validation and relationship checks
├── pyproject.toml
└── uv.lock
```

## Running the project

The source workbooks are not distributed with the repository. To run the pipeline with authorised data:

```bash
uv sync
uv run python src/profile_suppliers.py
uv run python src/clean_suppliers.py
uv run python src/check_reagents.py
```

The scripts expect the authorised Excel workbooks in `data/raw/` and write generated outputs to `data/processed/`.

## What this demonstrates

- Python-based ingestion, profiling, transformation, and validation
- Reproducible environments with `uv` and a locked dependency set
- Handling inconsistent dates, labels, identifiers, missing values, and invalid records
- Data-quality checks across tables and business relationships
- Typed Parquet outputs for downstream analysis
- Traceable and reversible decisions instead of silent data changes
- Domain-aware interpretation of pharmaceutical inventory and waste workflows
- Documentation of assumptions, unresolved issues, and next engineering steps

## Limitations and next steps

This is a portfolio learning project rather than a production deployment. The source data is synthetic and the raw workbooks are confidential, so the repository focuses on pipeline design, quality reasoning, reproducibility, and documentation.

The next engineering steps are to add automated unit tests, a database target, orchestration with Airflow or Prefect, structured logging, and a CI workflow that runs the checks on every change.
