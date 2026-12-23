"""DuckDB layer: load cleaned Parquet, expose views, SQL parity checks.

The pandas checks in ``checks.py`` are the source of truth. This module
re-expresses the relationship checks in SQL against the same Parquet
files and asserts the two implementations agree — catching bugs in
either. It also creates convenience views (``v_waste_by_reason``,
``v_expiry_risk``, ``v_supplier_lead_times``) over the analysis tables.

Requires the optional ``duckdb`` dependency (dev group). Run standalone:

    uv run python -m pharma_pipeline.duckdb_layer
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import duckdb
import pandas as pd

from .config import PROCESSED_DIR

log = logging.getLogger(__name__)

CLEANED_TABLES = (
    "suppliers",
    "reagents",
    "purchase_orders",
    "goods_receipts",
    "batch_inventory",
    "storage_locations",
    "waste_transactions",
)
ANALYSIS_TABLES = ("waste_summary", "expiry_risk", "supplier_lead_times")


def connect(processed_dir: Path = PROCESSED_DIR) -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with cleaned + analysis Parquet registered as views."""
    con = duckdb.connect()
    for name in CLEANED_TABLES + ANALYSIS_TABLES:
        path = processed_dir / f"{name}.parquet"
        if path.exists():
            con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{path}')")
        else:
            log.warning("Parquet not found (skipped): %s", path)
    return con


def create_analysis_views(con: duckdb.DuckDBPyConnection) -> None:
    """Convenience views over the analysis tables, if present."""
    views = {
        "v_waste_by_reason": (
            'SELECT "group" AS waste_reason, waste_records, total_quantity, total_cost_zar '
            "FROM waste_summary WHERE dimension = 'Waste_Reason' ORDER BY total_cost_zar DESC"
        ),
        "v_waste_by_department": (
            'SELECT "group" AS department, waste_records, total_quantity, total_cost_zar '
            "FROM waste_summary WHERE dimension = 'Department' ORDER BY total_cost_zar DESC"
        ),
        "v_expiry_risk_180d": (
            "SELECT * FROM expiry_risk WHERE horizon_days = 180 ORDER BY days_to_expiry"
        ),
        "v_supplier_lead_times": "SELECT * FROM supplier_lead_times ORDER BY median_days DESC",
    }
    existing = {row[0] for row in con.execute("SHOW TABLES").fetchall()}
    for name, sql in views.items():
        source = name.removeprefix("v_").split("_180d")[0]
        source = "waste_summary" if name.startswith("v_waste") else (
            "expiry_risk" if name == "v_expiry_risk_180d" else "supplier_lead_times"
        )
        if source in existing:
            con.execute(f"CREATE OR REPLACE VIEW {name} AS {sql}")


# SQL mirrors of the pandas relationship checks in checks.py (WARN tier).
# Each returns a single-row result to compare against the pandas value.
SQL_CHECKS: dict[str, str] = {
    "orders_suppliers_orphans": (
        "SELECT COUNT(*) FROM purchase_orders o LEFT JOIN suppliers s "
        "ON o.Supplier_ID = s.Supplier_ID WHERE o.Supplier_ID IS NOT NULL AND s.Supplier_ID IS NULL"
    ),
    "batches_reagents_orphans": (
        "SELECT COUNT(*) FROM batch_inventory b LEFT JOIN reagents r "
        "ON b.Reagent_ID = r.Reagent_ID WHERE b.Reagent_ID IS NOT NULL AND r.Reagent_ID IS NULL"
    ),
    "receipts_before_order": "SELECT COUNT(*) FROM goods_receipts WHERE Receipt_Before_Order_Flag",
    "waste_reagent_mismatch": "SELECT COUNT(*) FROM waste_transactions WHERE Reagent_Mismatch_With_Batch_Flag",
    "storage_mismatch": "SELECT COUNT(*) FROM batch_inventory WHERE Storage_Type_Range_Mismatch_Flag",
}


def run_parity_checks(
    con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]
) -> dict[str, bool]:
    """Assert SQL and pandas orphan/flag counts agree. Returns name->passed."""
    from .checks import count_orphans

    expected = {
        "orders_suppliers_orphans": count_orphans(
            tables["purchase_orders"], "Supplier_ID", tables["suppliers"], "Supplier_ID"
        ),
        "batches_reagents_orphans": count_orphans(
            tables["batch_inventory"], "Reagent_ID", tables["reagents"], "Reagent_ID"
        ),
        "receipts_before_order": int(tables["goods_receipts"]["Receipt_Before_Order_Flag"].sum()),
        "waste_reagent_mismatch": int(tables["waste_transactions"]["Reagent_Mismatch_With_Batch_Flag"].sum()),
        "storage_mismatch": int(tables["batch_inventory"]["Storage_Type_Range_Mismatch_Flag"].sum()),
    }
    results: dict[str, bool] = {}
    for name, sql in SQL_CHECKS.items():
        sql_value = int(con.execute(sql).fetchone()[0])
        results[name] = sql_value == expected[name]
        log.info("parity %s: sql=%d pandas=%d -> %s", name, sql_value, expected[name],
                 "PASS" if results[name] else "FAIL")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DuckDB parity checks on cleaned Parquet.")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    con = connect(args.processed_dir)
    create_analysis_views(con)
    tables = {
        p.stem: pd.read_parquet(p)
        for p in sorted(args.processed_dir.glob("*.parquet"))
        if p.stem in CLEANED_TABLES
    }
    results = run_parity_checks(con, tables)
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
