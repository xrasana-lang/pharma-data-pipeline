"""Source-table profiling: shape, dtypes, missingness, duplicates, value counts.

Read-only — profiling never modifies the raw workbook. Replaces the old
``profile_*.py`` scripts; the summary is also embedded in the run manifest.
"""

from __future__ import annotations

import pandas as pd


def profile_table(df: pd.DataFrame) -> dict:
    return {
        "rows": len(df),
        "columns": len(df.columns),
        "missing_per_column": {c: int(df[c].isna().sum()) for c in df.columns},
        "dtypes": {c: str(df[c].dtype) for c in df.columns},
        "duplicate_rows": int(df.duplicated().sum()),
    }


def profile_workbook(tables: dict[str, pd.DataFrame]) -> dict[str, dict]:
    return {name: profile_table(frame) for name, frame in tables.items()}
