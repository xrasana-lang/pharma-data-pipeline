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
