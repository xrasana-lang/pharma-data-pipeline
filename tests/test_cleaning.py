"""Tests for every cleaning decision (D1, D3, D4, D5, D7, D9, D11).

Each test builds a tiny in-memory frame with the planted defect, runs the
cleaner, and asserts the documented treatment. The sample-workbook tests
at the bottom verify the same rules end-to-end on generated data.
"""

import pandas as pd
import pytest

from pharma_pipeline.checks import check_cleaned_tables, count_orphans
from pharma_pipeline.clean import (
    clean_batch_inventory,
    clean_purchase_orders,
    clean_reagents,
    clean_suppliers,
    clean_waste_transactions,
    expected_po_numbers,
    parse_order_dates,
)
from pharma_pipeline.pipeline import load_workbook, run
from pharma_pipeline.sample_data import build_sample


# --- D1: Merck spellings -------------------------------------------------
def test_d1_merck_variants_standardised():
    df = pd.DataFrame({"Supplier_Name": ["Merck", "Merck SA", "MERCK", "Bayer"]})
    cleaned, stats = clean_suppliers(df)
    assert cleaned["Supplier_Name"].tolist() == ["Merck", "Merck", "Merck", "Bayer"]
    assert stats["rows_renamed"] == 2
    assert df["Supplier_Name"].tolist()[1] == "Merck SA"  # input untouched


# --- D3: mixed date formats ----------------------------------------------
def test_d3_three_formats_parsed_dayfirst():
    values = pd.Series(["2025-02-12", "02/02/2024", "01-May-2025", "25/12/2024"])
    parsed, counts = parse_order_dates(values)
    assert str(parsed.iloc[0].date()) == "2025-02-12"
    assert str(parsed.iloc[1].date()) == "2024-02-02"  # day/month, not month/day
    assert str(parsed.iloc[2].date()) == "2025-05-01"
    assert str(parsed.iloc[3].date()) == "2024-12-25"  # only valid as dayfirst
    assert counts["still_missing"] == 0


# --- D9: repeated PO numbers ----------------------------------------------
def _orders(n=10, dup_rows=()):
    df = pd.DataFrame(
        {
            "PO_Number": [f"PO{i:06d}" for i in range(1, n + 1)],
            "Order_Date": ["2025-01-01"] * n,
            "Expected_Delivery_Date": pd.to_datetime(["2025-01-20"] * n),
        }
    )
    for row in dup_rows:
        df.loc[row, "PO_Number"] = "PO000001"
    return df


def test_d9_repair_by_row_position_preserves_original():
    cleaned, stats = clean_purchase_orders(_orders(dup_rows=(4,)))
    assert stats["po_numbers_repaired"] == 1
    assert cleaned.loc[4, "PO_Number"] == "PO000005"
    assert cleaned.loc[4, "PO_Number_Original"] == "PO000001"
    assert bool(cleaned.loc[4, "PO_Number_Repaired"])
    assert cleaned["PO_Number"].is_unique


def test_d9_refuses_implausible_repair():
    # A sorted/filtered sheet would disagree everywhere — must not guess.
    df = _orders(n=20)
    df["PO_Number"] = df["PO_Number"].iloc[::-1].values
    with pytest.raises(ValueError, match="D9 repair refused"):
        clean_purchase_orders(df)


def test_expected_po_numbers_zero_padded():
    assert expected_po_numbers(3).tolist() == ["PO000001", "PO000002", "PO000003"]


# --- D4/D5: batch inventory -----------------------------------------------
def test_d4_bad_expiry_cleared_and_flagged_d5_lot_filled():
    df = pd.DataFrame(
        {
            "Manufacture_Date": pd.to_datetime(["2025-01-10", "2025-01-10"]),
            "Expiry_Date": pd.to_datetime(["2025-01-05", "2027-01-10"]),  # row 0 impossible
            "Lot_Number": [None, "LOT1234"],
            "Storage_Code": ["LOC001", None],
        }
    )
    cleaned, stats = clean_batch_inventory(df)
    assert bool(cleaned.loc[0, "Expiry_Date_Flag"])
    assert pd.isna(cleaned.loc[0, "Expiry_Date"])
    assert stats["bad_expiry_flagged"] == 1
    assert cleaned.loc[0, "Lot_Number"] == "Unknown"
    assert pd.isna(cleaned.loc[1, "Storage_Code"])  # join key left missing on purpose


# --- D7: hazard class ------------------------------------------------------
def test_d7_missing_hazard_class_filled():
    df = pd.DataFrame({"Hazard_Class": ["Flammable", None]})
    cleaned, stats = clean_reagents(df)
    assert cleaned["Hazard_Class"].tolist() == ["Flammable", "Unknown"]
    assert stats["hazard_class_filled"] == 1


# --- D11: waste cost --------------------------------------------------------
def test_d11_cost_recomputed_original_preserved():
    waste = pd.DataFrame(
        {
            "Reagent_ID": ["REA0001", "REA0002"],
            "Quantity_Wasted": [3, 2],
            "Waste_Cost_ZAR": [999.0, 888.0],
        }
    )
    reagents = pd.DataFrame(
        {"Reagent_ID": ["REA0001", "REA0002"], "Cost_Per_Unit_ZAR": [10.0, 25.0]}
    )
    cleaned, _ = clean_waste_transactions(waste, reagents)
    assert cleaned["Waste_Cost_ZAR"].tolist() == [30.0, 50.0]
    assert cleaned["Waste_Cost_Original_ZAR"].tolist() == [999.0, 888.0]
    assert len(cleaned) == 2  # merge must not multiply rows


# --- Checks: severity model -------------------------------------------------
def test_count_orphans_skips_missing():
    child = pd.DataFrame({"k": ["a", "b", None]})
    parent = pd.DataFrame({"k": ["a"]})
    assert count_orphans(child, "k", parent, "k") == 1


def test_warn_checks_do_not_count_as_failures():
    sample = build_sample()
    from pharma_pipeline.clean import CLEANERS

    cleaned = {}
    for name, fn in CLEANERS.items():
        cleaned[name], _ = fn(sample[{"suppliers": "Suppliers", "reagents": "Reagents",
                                       "purchase_orders": "Purchase_Orders",
                                       "batch_inventory": "Batch_Inventory",
                                       "goods_receipts": "Goods_Receipts",
                                       "storage_locations": "Storage_Locations"}[name]])
    cleaned["waste_transactions"], _ = clean_waste_transactions(
        sample["Waste_Transactions"], sample["Reagents"]
    )
    report = check_cleaned_tables(cleaned)
    assert report.failures == []  # sample must satisfy every FAIL invariant
    assert all(r.severity == "warn" for r in report.warnings)


# --- End-to-end on the generated sample ------------------------------------
def test_end_to_end_sample_pipeline(tmp_path):
    from pharma_pipeline.sample_data import write_sample

    sample_file = write_sample(tmp_path / "sample.xlsx")
    tables = load_workbook(sample_file)
    assert tables["purchase_orders"]["PO_Number"].duplicated().sum() == 2  # defect planted

    exit_code = run(sample_file, tmp_path / "out")
    assert exit_code == 0
    manifest = tmp_path / "out" / "run_manifest.json"
    assert manifest.exists()
    assert (tmp_path / "out" / "purchase_orders.parquet").exists()
