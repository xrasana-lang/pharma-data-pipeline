"""Generate a small synthetic workbook that reproduces every documented defect.

The real workbooks are confidential, so the repo ships this generator
instead: ~120 purchase orders, 180 batches, 60 waste records, etc., with
the same schema and the same planted problems the decisions describe:

- D1: Merck / Merck SA / MERCK spellings (17 rows, 5 countries — D2)
- D3: Order_Date in three formats (ISO, dd/mm/yyyy, dd-Mon-yyyy)
- D4: expiry dates before manufacture dates (flagged, 5 rows)
- D5: missing Lot_Number (filled) and Storage_Location (left missing)
- D7: missing Hazard_Class (filled with Unknown)
- D9: one PO number repeated at wrong row positions (repaired)
- D10/D12: a few receipts dated before their order; some waste/batch
  reagent mismatches (warn-only, documented not fixed)
- D11: recorded waste costs that do not equal quantity x unit cost

Usage: ``uv run python -m pharma_pipeline.sample_data``
Output: ``data/sample/pharma_sample.xlsx`` (committed, tiny and synthetic).
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .config import SAMPLE_FILE

FIRST_NAMES = ["Thandi", "Pieter", "Aisha", "Johan", "Lerato", "Sipho", "Mariam", "Kobus"]
DEPARTMENTS = ["Laboratory", "Pharmacy", "Production", "QC"]
STATUSES = ["Active", "Expired", "Consumed", "Disposed"]
REAGENT_NAMES = [
    "Acetonitrile HPLC Grade", "Paracetamol Reference Standard", "Ethanol 96%",
    "Methanol HPLC Grade", "Sodium Hydroxide Pellets", "Glucose Monohydrate",
    "Caffeine Standard", "Ibuprofen Reference Standard",
]
HAZARDS = ["Flammable", "Corrosive", "Irritant", "Toxic", None]  # None plants D7 gaps
COUNTRIES = ["South Africa", "Germany", "South Africa", "USA", "India"]  # D2 spread


def build_sample(seed: int = 42) -> dict[str, pd.DataFrame]:
    rng = random.Random(seed)
    base = date(2025, 1, 1)

    # --- Reagents (250 in the real data; 24 here) -----------------------
    reagents = pd.DataFrame(
        {
            "Reagent_ID": [f"REA{i:04d}" for i in range(1, 25)],
            "Reagent_Name": [REAGENT_NAMES[i % len(REAGENT_NAMES)] for i in range(24)],
            "Cost_Per_Unit_ZAR": [round(rng.uniform(50, 5000), 2) for _ in range(24)],
            "Shelf_Life_Days": [rng.choice([365, 730, 1095]) for _ in range(24)],
            "Hazard_Class": [rng.choice(HAZARDS) for _ in range(24)],
        }
    )

    # --- Suppliers (30 in the real data; 12 here, 5 of them Merck) -----
    suppliers = pd.DataFrame(
        {
            "Supplier_ID": [f"SUP{i:03d}" for i in range(1, 13)],
            "Supplier_Name": [
                "Merck", "Merck SA", "MERCK", "Merck", "Merck SA",
                "Sigma-Aldrich", "Fisher Scientific", "Thermo Fisher",
                "Roche Diagnostics", "Abbott Labs", "Bayer", "Pfizer",
            ],
            "Country": COUNTRIES * 2 + ["USA", "UK"],
        }
    )

    # --- Purchase orders (4000 in real data; 120 here) ------------------
    n_orders = 120
    order_dates, expected_delivery = [], []
    for i in range(n_orders):
        d = base + timedelta(days=rng.randint(0, 300))
        fmt = i % 3  # cycle through the three documented formats (D3)
        if fmt == 0:
            order_dates.append(d.isoformat())
        elif fmt == 1:
            order_dates.append(d.strftime("%d/%m/%Y"))
        else:
            order_dates.append(d.strftime("%d-%b-%Y"))
        expected_delivery.append(d + timedelta(days=rng.randint(5, 45)))
    orders = pd.DataFrame(
        {
            "PO_Number": [f"PO{i:06d}" for i in range(1, n_orders + 1)],
            "Supplier_ID": [rng.choice(suppliers["Supplier_ID"]) for _ in range(n_orders)],
            "Reagent_ID": [rng.choice(reagents["Reagent_ID"]) for _ in range(n_orders)],
            "Department": [rng.choice(DEPARTMENTS) for _ in range(n_orders)],
            "Quantity": [rng.randint(1, 100) for _ in range(n_orders)],
            "Total_Cost_ZAR": [round(rng.uniform(100, 50000), 2) for _ in range(n_orders)],
            "Order_Date": order_dates,
            "Expected_Delivery_Date": pd.to_datetime(expected_delivery),
            "Order_Officer": [rng.choice(FIRST_NAMES) for _ in range(n_orders)],
        }
    )
    # D9: plant the repeated-number defect — rows 40 and 77 carry PO000010.
    orders.loc[39, "PO_Number"] = "PO000010"
    orders.loc[76, "PO_Number"] = "PO000010"

    # --- Goods receipts (one per order, a few dated before it: D10) -----
    receipts = pd.DataFrame(
        {
            "Receipt_ID": [f"REC{i:06d}" for i in range(1, n_orders + 1)],
            "PO_Number": [f"PO{i:06d}" for i in range(1, n_orders + 1)],
            "Actual_Receipt_Date": [
                pd.to_datetime(expected_delivery[i]) + timedelta(days=rng.randint(0, 10))
                for i in range(n_orders)
            ],
        }
    )
    receipts.loc[5, "Actual_Receipt_Date"] = pd.to_datetime(order_dates[5]) - timedelta(days=30)

    # --- Storage locations (D6: type/range mismatch left as-is) ---------
    locations = pd.DataFrame(
        {
            "Storage_Code": [f"LOC{i:03d}" for i in range(1, 13)],
            "Storage_Type": [rng.choice(["Freezer", "Refrigerator", "Ambient"]) for _ in range(12)],
            "Temperature_Range": [rng.choice(["-20C", "2-8C", "15-25C"]) for _ in range(12)],
        }
    )

    # --- Batch inventory (6000 in real data; 180 here) ------------------
    n_batches = 180
    manufacture = [base + timedelta(days=rng.randint(0, 200)) for _ in range(n_batches)]
    expiry = [m + timedelta(days=rng.choice([365, 730])) for m in manufacture]
    for idx in (3, 17, 42, 88, 150):  # D4: five impossible expiry dates
        expiry[idx] = manufacture[idx] - timedelta(days=5)
    batches = pd.DataFrame(
        {
            "Batch_ID": [f"BAT{i:05d}" for i in range(1, n_batches + 1)],
            "Reagent_ID": [rng.choice(reagents["Reagent_ID"]) for _ in range(n_batches)],
            "Lot_Number": [f"LOT{rng.randint(1000, 9999)}" for _ in range(n_batches)],
            "Manufacture_Date": pd.to_datetime(manufacture),
            "Expiry_Date": pd.to_datetime(expiry),
            "Current_Status": [rng.choice(STATUSES) for _ in range(n_batches)],
            "Storage_Code": [rng.choice(locations["Storage_Code"]) for _ in range(n_batches)],
        }
    )
    batches.loc[[1, 9, 55], "Lot_Number"] = None  # D5: filled with Unknown
    batches.loc[[2, 71], "Storage_Code"] = None  # D5: left missing (join key)

    # --- Waste transactions (2000 in real data; 60 here) ----------------
    n_waste = 60
    waste_rows = []
    for i in range(n_waste):
        batch = batches.iloc[rng.randrange(n_batches)]
        reagent_id = batch["Reagent_ID"]
        qty = rng.randint(1, 20)
        unit = float(reagents.loc[reagents["Reagent_ID"] == reagent_id, "Cost_Per_Unit_ZAR"].iloc[0])
        waste_rows.append(
            {
                "Waste_ID": f"WAS{i:05d}",
                "Batch_ID": batch["Batch_ID"],
                "Reagent_ID": reagent_id,
                "Department": rng.choice(DEPARTMENTS),
                "Waste_Reason": rng.choice(["Expired", "Damaged", "Contaminated", "Spillage"]),
                "Quantity_Wasted": qty,
                "Waste_Cost_ZAR": round(qty * unit * rng.uniform(0.5, 2.0), 2),  # D11: wrong on purpose
                "Date": pd.to_datetime(batch["Manufacture_Date"]) + timedelta(days=rng.randint(1, 300)),
            }
        )
    waste = pd.DataFrame(waste_rows)

    dictionary = pd.DataFrame(
        {
            "Sheet": ["Suppliers", "Reagents", "Purchase_Orders", "Goods_Receipts",
                      "Batch_Inventory", "Storage_Locations", "Waste_Transactions"],
            "Description": ["Supplier records"] * 7,
        }
    )

    return {
        "Suppliers": suppliers,
        "Reagents": reagents,
        "Purchase_Orders": orders,
        "Goods_Receipts": receipts,
        "Batch_Inventory": batches,
        "Storage_Locations": locations,
        "Waste_Transactions": waste,
        "Data_Dictionary": dictionary,
    }


def write_sample(path: Path = SAMPLE_FILE, seed: int = 42) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sheets = build_sample(seed)
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        for name, frame in sheets.items():
            frame.to_excel(writer, sheet_name=name, index=False)
    return path


def main() -> None:
    path = write_sample()
    print(f"Wrote synthetic sample workbook to {path}")


if __name__ == "__main__":
    main()
