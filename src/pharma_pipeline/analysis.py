"""Analytical layer: answer "why is pharmaceutical reagent stock wasted?".

Uses ONLY columns the decisions deem trustworthy:

- Waste analysis (D12): waste's own columns — reason, reagent, department,
  date, quantity, recalculated cost (D11). The waste→batch link is NOT used.
- Expiry-risk mart: Active batches' own manufacture/expiry dates and
  statuses; value at risk uses the reagent's current unit cost (D11 caveat:
  one price per reagent, not the price when purchased).
- Supplier lead times (D3): ``Expected_Delivery_Date − Order_Date`` only.
  Actual receipt dates are excluded per D10 (unreliable link).

Outputs (analysis tables, written next to the cleaned Parquet):
- ``waste_summary.parquet`` — quantity + cost by reason/department/reagent
- ``expiry_risk.parquet`` — Active batches expiring within the horizon
- ``supplier_lead_times.parquet`` — planned lead-time stats per supplier

Run via the pipeline (``run_pipeline.py`` writes them automatically) or
standalone: ``uv run python -m pharma_pipeline.analysis``
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

import pandas as pd

from .config import PROCESSED_DIR

log = logging.getLogger(__name__)

# Reference date for "days until expiry" when no explicit date is given:
# the latest manufacture date in the batches table (deterministic, and
# avoids depending on wall-clock time in tests/CI).
EXPIRY_HORIZONS_DAYS = (90, 180, 365)


def waste_summary(waste: pd.DataFrame) -> pd.DataFrame:
    """Waste quantity and recalculated cost by reason, department, reagent.

    One row per (dimension, group) with record count, total quantity and
    total recalculated cost (D11), sorted by cost descending.
    """
    frames = []
    for dimension in ("Waste_Reason", "Department", "Reagent_ID"):
        grouped = (
            waste.groupby(dimension, dropna=False)
            .agg(
                waste_records=("Waste_ID", "count"),
                total_quantity=("Quantity_Wasted", "sum"),
                total_cost_zar=("Waste_Cost_ZAR", "sum"),
            )
            .reset_index()
            .rename(columns={dimension: "group"})
        )
        grouped.insert(0, "dimension", dimension)
        frames.append(grouped)
    return pd.concat(frames, ignore_index=True).sort_values(
        ["dimension", "total_cost_zar"], ascending=[True, False]
    )


def expiry_risk(
    batches: pd.DataFrame,
    reagents: pd.DataFrame,
    horizons: tuple[int, ...] = EXPIRY_HORIZONS_DAYS,
    reference_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Active batches expiring within each horizon, with value at risk.

    ``days_to_expiry`` is measured from ``reference_date`` (default: the
    latest Manufacture_Date in the table). Batches already past expiry but
    still marked Active are included with negative days — that status
    inconsistency is itself a finding (see D4 open question). Value at
    risk = current reagent unit cost (D11 caveat applies).
    """
    cleaned = batches.copy()
    if reference_date is None:
        reference_date = cleaned["Manufacture_Date"].max()
    active = cleaned[cleaned["Current_Status"] == "Active"].copy()
    active["days_to_expiry"] = (active["Expiry_Date"] - reference_date).dt.days
    unit_costs = reagents.drop_duplicates("Reagent_ID")[["Reagent_ID", "Cost_Per_Unit_ZAR"]]
    active = active.merge(unit_costs, on="Reagent_ID", how="left")
    active["value_at_risk_zar"] = active["Cost_Per_Unit_ZAR"]

    frames = []
    for horizon in horizons:
        subset = active[active["days_to_expiry"] <= horizon].copy()
        subset["horizon_days"] = horizon
        frames.append(subset)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values(
        ["horizon_days", "days_to_expiry"]
    )


def supplier_lead_times(orders: pd.DataFrame, suppliers: pd.DataFrame) -> pd.DataFrame:
    """Planned lead-time stats per supplier (D3-verified dates only).

    Uses ``Expected_Delivery_Date − Order_Date``. Actual receipt dates are
    deliberately excluded (D10: the receipt link is unreliable).
    """
    lead = (orders["Expected_Delivery_Date"] - orders["Order_Date"]).dt.days
    frame = orders.assign(planned_lead_days=lead).merge(
        suppliers[["Supplier_ID", "Supplier_Name"]], on="Supplier_ID", how="left"
    )
    grouped = frame.groupby(["Supplier_ID", "Supplier_Name"], dropna=False)["planned_lead_days"]
    result = pd.DataFrame(
        {
            "orders": grouped.count(),
            "min_days": grouped.min(),
            "median_days": grouped.median(),
            "max_days": grouped.max(),
            "mean_days": grouped.mean(),
        }
    ).reset_index()
    return result.sort_values("median_days", ascending=False)


def build_analysis_tables(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """All analysis tables from cleaned tables."""
    return {
        "waste_summary": waste_summary(tables["waste_transactions"]),
        "expiry_risk": expiry_risk(tables["batch_inventory"], tables["reagents"]),
        "supplier_lead_times": supplier_lead_times(
            tables["purchase_orders"], tables["suppliers"]
        ),
    }


def write_analysis_tables(
    tables: dict[str, pd.DataFrame], output_dir: Path = PROCESSED_DIR
) -> dict[str, Path]:
    """Write analysis tables as Parquet next to the cleaned outputs."""
    paths = {}
    for name, frame in build_analysis_tables(tables).items():
        path = output_dir / f"{name}.parquet"
        frame.to_parquet(path, index=False)
        paths[name] = path
        log.info("%s: %d rows -> %s", name, len(frame), path)
    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build analysis tables from cleaned Parquet.")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    tables = {
        p.stem: pd.read_parquet(p)
        for p in sorted(args.processed_dir.glob("*.parquet"))
        if not p.stem.startswith(("waste_summary", "expiry_risk", "supplier_lead_times"))
    }
    write_analysis_tables(tables, args.processed_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
