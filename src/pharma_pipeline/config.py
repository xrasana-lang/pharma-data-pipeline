"""Central configuration: paths and workbook sheet names.

All paths resolve relative to the project root (the parent of ``src/``),
so scripts work from any working directory — not just the project root.
Override with environment variables for CI or non-default layouts:

- ``PHARMA_RAW_FILE``: path to the source workbook
- ``PHARMA_PROCESSED_DIR``: output directory for Parquet files
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

RAW_FILE = Path(os.environ.get("PHARMA_RAW_FILE", RAW_DIR / "Ubuntu_Pharma_Inventory_Dataset.xlsx"))
PROCESSED_DIR = Path(os.environ.get("PHARMA_PROCESSED_DIR", PROCESSED_DIR))
SAMPLE_FILE = SAMPLE_DIR / "pharma_sample.xlsx"

SHEETS = {
    "suppliers": "Suppliers",
    "reagents": "Reagents",
    "purchase_orders": "Purchase_Orders",
    "goods_receipts": "Goods_Receipts",
    "batch_inventory": "Batch_Inventory",
    "storage_locations": "Storage_Locations",
    "waste_transactions": "Waste_Transactions",
    "data_dictionary": "Data_Dictionary",
}


def processed_path(table: str) -> Path:
    """Parquet output path for a cleaned table, e.g. ``suppliers``."""
    return PROCESSED_DIR / f"{table}.parquet"


# --- Input schema contracts ---------------------------------------------
# Minimum columns each sheet must provide. Extra columns are allowed (the
# pipeline ignores what it does not use); missing columns are a hard error
# raised at load time with a clear message, instead of a KeyError deep
# inside a cleaner. Derived from the columns the cleaners/checks actually
# reference — keep in sync when adding a new column dependency.
EXPECTED_COLUMNS: dict[str, tuple[str, ...]] = {
    "suppliers": ("Supplier_ID", "Supplier_Name", "Country"),
    "reagents": ("Reagent_ID", "Reagent_Name", "Cost_Per_Unit_ZAR", "Shelf_Life_Days", "Hazard_Class"),
    "purchase_orders": (
        "PO_Number", "Supplier_ID", "Reagent_ID", "Department", "Quantity",
        "Total_Cost_ZAR", "Order_Date", "Expected_Delivery_Date", "Order_Officer",
    ),
    "goods_receipts": ("Receipt_ID", "PO_Number", "Actual_Receipt_Date"),
    "batch_inventory": (
        "Batch_ID", "Reagent_ID", "Lot_Number", "Manufacture_Date",
        "Expiry_Date", "Current_Status", "Storage_Code",
    ),
    "storage_locations": ("Storage_Code", "Storage_Type", "Temperature_Range"),
    "waste_transactions": (
        "Waste_ID", "Batch_ID", "Reagent_ID", "Department", "Waste_Reason",
        "Quantity_Wasted", "Waste_Cost_ZAR", "Date",
    ),
    "data_dictionary": ("Sheet", "Description"),
}


def validate_tables(tables: dict, source: Path | str = "workbook") -> None:
    """Raise ValueError listing every missing required column, per table."""
    problems: list[str] = []
    for name, required in EXPECTED_COLUMNS.items():
        if name not in tables:
            problems.append(f"{name}: table missing entirely")
            continue
        missing = [c for c in required if c not in tables[name].columns]
        if missing:
            problems.append(f"{name} ({SHEETS[name]}): missing columns {missing}")
    if problems:
        raise ValueError(
            f"Input schema contract violated for {source}:\n  - " + "\n  - ".join(problems)
        )
