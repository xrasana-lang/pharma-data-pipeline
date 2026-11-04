# Pharmaceutical Data Quality Pipeline

A reproducible Python data pipeline for profiling, cleaning, validating, and documenting pharmaceutical reagent inventory and waste data.

The project uses synthetic data based on a real pharmaceutical laboratory scenario. The source Excel workbooks are confidential and are therefore not included in the repository. The work demonstrates how data-quality investigation can turn inconsistent operational records into trusted, analysis-ready outputs.

## Why this project matters

The business question is why reagent stock is wasted and what could reduce that waste. Possible causes include expired reagents, contamination, ordering decisions, and storage or tracking problems.

The pipeline does not silently overwrite inconsistencies. When records disagree—for example, around waste cost, batch status, expiry dates, or order-to-batch links—the issue is investigated, the decision is documented, and the limitation is preserved where the data cannot support a reliable correction.

## Pipeline architecture

```mermaid
flowchart LR
    RAW["data/raw<br/>Excel workbooks"] --> PROFILE["Profile source tables"]
    PROFILE --> CLEAN["Clean and standardise"]
    CLEAN --> OUTPUT["data/processed<br/>typed Parquet files"]
    OUTPUT --> CHECK["Run validation and relationship checks"]
    CHECK --> DOC["Document decisions and limitations"]

    PROFILE --> P["profile_*.py"]
    CLEAN --> C["clean_*.py"]
    CHECK --> V["check_*.py"]
```

The main flow is:

1. Read and profile the raw Excel tables without modifying the source files.
2. Standardise types, dates, labels, identifiers, and missing values.
3. Write cleaned, typed Parquet outputs to `data/processed/`.
4. Run checks for field validity, relationships, dates, costs, and identifier sequences.
5. Record the reasoning behind each important decision in [`docs/decisions.md`](docs/decisions.md).

## Data coverage

| Area | Profiled | Cleaned | Decisions |
|---|---:|---:|---|
| Suppliers | Yes | Yes | D1, D2 |
| Purchase orders | Yes | Yes | D3, D9 |
| Batch inventory | Yes | Yes | D4, D5 |
| Storage locations | Yes | No changes | D6 |
| Reagents | Partly | Yes | D7, D8 |
| Waste transactions | Yes | Yes | D10 and related checks |

## Key data-quality decisions

- Standardised supplier variants such as `Merck`, `Merck SA`, and `MERCK` to `Merck`.
- Parsed purchase-order dates stored in three different formats.
- Repaired 17 repeated purchase-order numbers by row position while preserving the original values for traceability.
- Blank-filled 14 invalid expiry dates and flagged them rather than inventing replacements.
- Filled missing lot numbers with `Unknown` while leaving missing storage locations unchanged.
- Filled missing reagent hazard classes with `Unknown`; implausible labels remain documented for further review.
- Investigated waste costs, waste dates, receipt dates, and order-to-batch links without claiming certainty where the source data is unreliable.

The full evidence and rationale are in [`docs/decisions.md`](docs/decisions.md).

## What this demonstrates

This project demonstrates practical foundations for Data Engineering and Analytics Engineering roles:

- Python-based ingestion, profiling, transformation, and validation
- Reproducible project structure with `uv` and a locked environment
- Handling inconsistent dates, labels, identifiers, missing values, and invalid records
- Data-quality checks across tables and business relationships
- Typed Parquet outputs for downstream analysis
- Traceable decisions instead of silent data changes
- Domain-aware interpretation of pharmaceutical inventory and waste workflows
- Clear documentation of assumptions, unresolved issues, and next steps

## Repository structure

```text
.
├── data/
│   ├── raw/                 # confidential source workbooks; not committed
│   └── processed/           # generated typed Parquet outputs; not committed
├── docs/
│   └── decisions.md         # evidence and reasoning for cleaning decisions
├── src/
│   ├── profile_*.py         # source-table profiling scripts
│   ├── clean_*.py           # cleaning and transformation scripts
│   └── check_*.py           # validation and relationship checks
├── pyproject.toml
├── uv.lock
└── README.md
```

## Running the project

The source workbooks are not distributed with this repository. To run the pipeline with the original data:

1. Install [uv](https://docs.astral.sh/uv/).
2. Clone the repository and enter the project directory.
3. Place the authorised Excel workbooks in `data/raw/`.
4. Create the environment:

   ```bash
   uv sync
   ```

5. Run a profiling or cleaning script from the project root, for example:

   ```bash
   uv run python src/profile_suppliers.py
   uv run python src/clean_suppliers.py
   uv run python src/check_suppliers.py
   ```

The scripts write generated outputs to `data/processed/`, which is intentionally git-ignored.

## Current limitations and next steps

This is a portfolio learning project rather than a production deployment. The next engineering steps would be to add automated unit tests, a database target, orchestration with Airflow, structured logging, and a CI workflow that runs the checks on every change.

The source data is synthetic and the raw workbooks are not available to reviewers, so the repository focuses on the pipeline design, quality reasoning, reproducibility, and documentation rather than public data reproduction.
