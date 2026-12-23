"""Tests for the analytical layer and DuckDB SQL parity checks."""

import pandas as pd
import pytest

from pharma_pipeline.analysis import expiry_risk, supplier_lead_times, waste_summary
from pharma_pipeline.clean import (
    CLEANERS,
    add_batch_flags,
    add_receipt_flags,
    add_waste_flags,
    clean_waste_transactions,
)
from pharma_pipeline.sample_data import build_sample


def _cleaned_sample() -> dict[str, pd.DataFrame]:
    sample = build_sample()
    sheet = {
        "suppliers": "Suppliers", "reagents": "Reagents",
        "purchase_orders": "Purchase_Orders", "batch_inventory": "Batch_Inventory",
        "goods_receipts": "Goods_Receipts", "storage_locations": "Storage_Locations",
    }
    cleaned = {}
    for name, fn in CLEANERS.items():
        cleaned[name], _ = fn(sample[sheet[name]])
    cleaned["waste_transactions"], _ = clean_waste_transactions(
        sample["Waste_Transactions"], sample["Reagents"]
    )
    cleaned["goods_receipts"], _ = add_receipt_flags(
        cleaned["goods_receipts"], cleaned["purchase_orders"]
    )
    cleaned["batch_inventory"], _ = add_batch_flags(
        cleaned["batch_inventory"], cleaned["storage_locations"]
    )
    cleaned["waste_transactions"], _ = add_waste_flags(
        cleaned["waste_transactions"], cleaned["batch_inventory"]
    )
    return cleaned


# --- Analysis ---------------------------------------------------------------
def test_waste_summary_groups_by_trusted_columns():
    waste = pd.DataFrame(
        {
            "Waste_ID": ["W1", "W2", "W3"],
            "Waste_Reason": ["Expired", "Expired", "Damaged"],
            "Department": ["QC", "Lab", "QC"],
            "Reagent_ID": ["R1", "R1", "R2"],
            "Quantity_Wasted": [2, 3, 1],
            "Waste_Cost_ZAR": [100.0, 50.0, 10.0],
        }
    )
    summary = waste_summary(waste)
    expired = summary[(summary["dimension"] == "Waste_Reason") & (summary["group"] == "Expired")]
    assert len(expired) == 1
    assert expired.iloc[0]["waste_records"] == 2
    assert expired.iloc[0]["total_quantity"] == 5
    assert expired.iloc[0]["total_cost_zar"] == 150.0


def test_expiry_risk_only_active_within_horizon():
    batches = pd.DataFrame(
        {
            "Batch_ID": ["B1", "B2", "B3"],
            "Reagent_ID": ["R1", "R1", "R1"],
            "Current_Status": ["Active", "Active", "Consumed"],
            "Expiry_Date": pd.to_datetime(["2025-06-01", "2027-01-01", "2025-06-01"]),
        }
    )
    reagents = pd.DataFrame({"Reagent_ID": ["R1"], "Cost_Per_Unit_ZAR": [250.0]})
    ref = pd.Timestamp("2025-01-01")
    risk = expiry_risk(batches, reagents, horizons=(180,), reference_date=ref)
    assert risk["Batch_ID"].tolist() == ["B1"]  # B2 beyond horizon, B3 not Active
    assert risk.iloc[0]["value_at_risk_zar"] == 250.0
    assert risk.iloc[0]["days_to_expiry"] == 151


def test_supplier_lead_times_uses_planned_dates_only():
    orders = pd.DataFrame(
        {
            "Supplier_ID": ["S1", "S1", "S2"],
            "Order_Date": pd.to_datetime(["2025-01-01", "2025-01-01", "2025-01-01"]),
            "Expected_Delivery_Date": pd.to_datetime(["2025-01-11", "2025-01-21", "2025-01-06"]),
        }
    )
    suppliers = pd.DataFrame(
        {"Supplier_ID": ["S1", "S2"], "Supplier_Name": ["Merck", "Bayer"]}
    )
    lead = supplier_lead_times(orders, suppliers)
    s1 = lead[lead["Supplier_ID"] == "S1"].iloc[0]
    assert s1["median_days"] == 15.0
    assert s1["min_days"] == 10 and s1["max_days"] == 20


# --- DuckDB parity ------------------------------------------------------------
def test_duckdb_sql_parity_with_pandas(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    from pharma_pipeline.duckdb_layer import connect, create_analysis_views, run_parity_checks

    tables = _cleaned_sample()
    for name, frame in tables.items():
        frame.to_parquet(tmp_path / f"{name}.parquet", index=False)
    from pharma_pipeline.analysis import build_analysis_tables

    for name, frame in build_analysis_tables(tables).items():
        frame.to_parquet(tmp_path / f"{name}.parquet", index=False)

    con = connect(tmp_path)
    create_analysis_views(con)
    results = run_parity_checks(con, tables)
    assert all(results.values()), results
    # Views actually query the analysis tables.
    n = con.execute("SELECT COUNT(*) FROM v_waste_by_reason").fetchone()[0]
    assert n > 0
    assert duckdb is not None
