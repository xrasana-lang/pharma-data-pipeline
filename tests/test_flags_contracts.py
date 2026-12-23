"""Tests for D6/D10/D12 flag columns and input schema contracts."""

import pandas as pd
import pytest

from pharma_pipeline.clean import (
    add_batch_flags,
    add_receipt_flags,
    add_waste_flags,
)
from pharma_pipeline.config import validate_tables
from pharma_pipeline.sample_data import build_sample


# --- D10 flags -------------------------------------------------------------
def test_d10_flags_negative_and_orphan_receipts():
    receipts = pd.DataFrame(
        {
            "PO_Number": ["PO000001", "PO000002", "PO000099"],
            "Actual_Receipt_Date": pd.to_datetime(["2025-01-05", "2025-02-01", "2025-01-05"]),
        }
    )
    orders = pd.DataFrame(
        {
            "PO_Number": ["PO000001", "PO000002"],
            "Order_Date": pd.to_datetime(["2025-01-01", "2025-02-10"]),
        }
    )
    cleaned, stats = add_receipt_flags(receipts, orders)
    assert cleaned["Days_Order_To_Receipt"].tolist()[:2] == [4, -9]
    assert cleaned["Receipt_Before_Order_Flag"].tolist() == [False, True, False]
    assert pd.isna(cleaned.loc[2, "Days_Order_To_Receipt"])  # orphan: unknown lag
    assert stats == {"receipts_before_order": 1, "receipts_without_order": 1}
    assert len(cleaned) == 3  # join must not multiply rows


# --- D12 flags -------------------------------------------------------------
def test_d12_flags_waste_disagreements():
    waste = pd.DataFrame(
        {
            "Batch_ID": ["BAT1", "BAT2"],
            "Reagent_ID": ["REA0001", "REA0009"],
            "Waste_Reason": ["Expired", "Damaged"],
            "Date": pd.to_datetime(["2024-01-01", "2026-06-01"]),
        }
    )
    batches = pd.DataFrame(
        {
            "Batch_ID": ["BAT1", "BAT2"],
            "Reagent_ID": ["REA0001", "REA0002"],
            "Manufacture_Date": pd.to_datetime(["2025-01-01", "2025-01-01"]),
            "Expiry_Date": pd.to_datetime(["2026-01-01", "2026-01-01"]),
            "Current_Status": ["Active", "Active"],
        }
    )
    cleaned, stats = add_waste_flags(waste, batches)
    # Row 0: wasted before manufacture AND before expiry, expired-reason on Active batch.
    assert bool(cleaned.loc[0, "Waste_Before_Manufacture_Flag"])
    assert bool(cleaned.loc[0, "Waste_Before_Expiry_Flag"])
    assert bool(cleaned.loc[0, "Expired_Reason_On_NonExpired_Batch_Flag"])
    assert not bool(cleaned.loc[0, "Reagent_Mismatch_With_Batch_Flag"])
    # Row 1: reagent disagrees with its batch; dates are fine.
    assert bool(cleaned.loc[1, "Reagent_Mismatch_With_Batch_Flag"])
    assert stats["reagent_mismatch_with_batch"] == 1


# --- D6 flags --------------------------------------------------------------
def test_d6_flags_storage_mismatch():
    batches = pd.DataFrame({"Storage_Code": ["LOC1", "LOC2", None]})
    locations = pd.DataFrame(
        {
            "Storage_Code": ["LOC1", "LOC2"],
            "Storage_Type": ["Freezer", "Refrigerator"],
            "Temperature_Range": ["2-8C", "2-8C"],  # LOC1 freezer at fridge temp = mismatch
        }
    )
    cleaned, stats = add_batch_flags(batches, locations)
    assert cleaned["Storage_Type_Range_Mismatch_Flag"].tolist() == [True, False, False]
    assert stats["storage_mismatch_flagged"] == 1
    assert pd.isna(cleaned.loc[2, "Storage_Type"])  # no code -> no invented values


# --- Schema contracts --------------------------------------------------------
def test_validate_tables_accepts_sample():
    sample = build_sample()
    tables = {
        "suppliers": sample["Suppliers"],
        "reagents": sample["Reagents"],
        "purchase_orders": sample["Purchase_Orders"],
        "goods_receipts": sample["Goods_Receipts"],
        "batch_inventory": sample["Batch_Inventory"],
        "storage_locations": sample["Storage_Locations"],
        "waste_transactions": sample["Waste_Transactions"],
        "data_dictionary": sample["Data_Dictionary"],
    }
    validate_tables(tables)  # must not raise


def test_validate_tables_names_missing_columns():
    tables = {"suppliers": pd.DataFrame({"Supplier_ID": [1]})}  # 2 cols short, rest absent
    with pytest.raises(ValueError, match="Supplier_Name"):
        validate_tables(tables, source="test.xlsx")
