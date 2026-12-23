"""Cleaning / standardisation functions, one per table.

Each function takes a raw DataFrame and returns ``(cleaned, stats)`` where
``stats`` counts the rows each decision touched, for the run manifest.
Original values are preserved alongside flags (see docs/decisions.md) so
every correction stays visible and reversible. Nothing here mutates its
input.
"""

from __future__ import annotations

import pandas as pd

# D3: the three documented Order_Date formats in the source workbook.
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%Y")


def parse_order_dates(values: pd.Series) -> tuple[pd.Series, dict]:
    """Parse mixed-format order dates (D3).

    Slash dates are read as day/month/year — evidence: the first number
    exceeds 12 in 823 rows, the second in 0. Returns the parsed series
    plus a per-format audit count; unparseable values become ``NaT``.
    """
    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")
    counts: dict[str, int] = {}
    remaining = values
    for fmt in DATE_FORMATS:
        attempt = pd.to_datetime(remaining, format=fmt, errors="coerce")
        counts[fmt] = int(attempt.notna().sum())
        parsed = parsed.fillna(attempt)
        remaining = remaining[attempt.isna()]
    counts["still_missing"] = int(parsed.isna().sum())
    return parsed, counts


def expected_po_numbers(n: int) -> pd.Series:
    """``PO`` + 1-based row position, zero-padded to 6 digits (D9)."""
    return pd.Series([f"PO{i:06d}" for i in range(1, n + 1)])


def clean_suppliers(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """D1: standardise Merck name variants. D2: Country left untouched."""
    cleaned = df.copy()
    before = cleaned["Supplier_Name"]
    cleaned["Supplier_Name"] = before.replace({"Merck SA": "Merck", "MERCK": "Merck"})
    return cleaned, {"rows_renamed": int((before != cleaned["Supplier_Name"]).sum())}


def clean_reagents(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """D7: fill missing Hazard_Class with ``Unknown``. D8: labels untouched."""
    cleaned = df.copy()
    n = int(cleaned["Hazard_Class"].isna().sum())
    cleaned["Hazard_Class"] = cleaned["Hazard_Class"].fillna("Unknown")
    return cleaned, {"hazard_class_filled": n}


def clean_purchase_orders(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """D3: parse Order_Date. D9: repair repeated PO numbers by row position.

    The repair is guarded: if the number of mismatches is implausible
    (more than 5% of rows) the function refuses to guess and raises,
    because a sorted/filtered sheet would otherwise corrupt good numbers.
    """
    cleaned = df.copy().reset_index(drop=True)
    parsed, date_counts = parse_order_dates(cleaned["Order_Date"])
    cleaned["Order_Date"] = parsed

    expected = expected_po_numbers(len(cleaned))
    repaired = cleaned["PO_Number"] != expected
    n_repaired = int(repaired.sum())
    if n_repaired > max(10, 0.05 * len(cleaned)):
        raise ValueError(
            f"D9 repair refused: {n_repaired} of {len(cleaned)} PO numbers "
            "disagree with their row position. The sheet order may have "
            "changed; investigate before repairing."
        )
    cleaned["PO_Number_Original"] = cleaned["PO_Number"]
    cleaned["PO_Number_Repaired"] = repaired
    cleaned.loc[repaired, "PO_Number"] = expected[repaired]
    stats = {
        "po_numbers_repaired": n_repaired,
        "order_dates_unparseable": date_counts["still_missing"],
        "order_dates_by_format": date_counts,
    }
    return cleaned, stats


def clean_batch_inventory(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """D4: expiry before manufacture -> missing + flag. D5: fill Lot_Number.

    Storage_Location is deliberately left missing (it is a join key; a
    placeholder would silently break the link to Storage_Locations).
    """
    cleaned = df.copy()
    bad_expiry = cleaned["Expiry_Date"] < cleaned["Manufacture_Date"]
    cleaned["Expiry_Date_Flag"] = bad_expiry
    cleaned.loc[bad_expiry, "Expiry_Date"] = pd.NaT
    n_lot = int(cleaned["Lot_Number"].isna().sum())
    cleaned["Lot_Number"] = cleaned["Lot_Number"].fillna("Unknown")
    return cleaned, {"bad_expiry_flagged": int(bad_expiry.sum()), "lot_number_filled": n_lot}


def clean_goods_receipts(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Type the receipts table (no value repairs — see D10).

    Receipt dates are parsed to a real date type; every other value is
    preserved so the documented link problems stay visible, not hidden.
    """
    cleaned = df.copy()
    if "Actual_Receipt_Date" in cleaned.columns:
        cleaned["Actual_Receipt_Date"] = pd.to_datetime(
            cleaned["Actual_Receipt_Date"], errors="coerce"
        )
    return cleaned, {"rows": len(cleaned)}


def clean_storage_locations(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Pass-through typing for Storage_Locations (see D6 — not fixed)."""
    return df.copy(), {"rows": len(df)}


def clean_waste_transactions(
    waste: pd.DataFrame, reagents: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    """D11: Waste_Cost_ZAR = Quantity_Wasted x Cost_Per_Unit_ZAR.

    The recorded cost is preserved in ``Waste_Cost_Original_ZAR``. A
    row-count assertion guards the merge: a duplicated Reagent_ID in the
    reagents table must never silently multiply waste rows.
    """
    cleaned = waste.copy()
    cleaned["Waste_Cost_Original_ZAR"] = cleaned["Waste_Cost_ZAR"]
    unit_costs = reagents.drop_duplicates("Reagent_ID")[["Reagent_ID", "Cost_Per_Unit_ZAR"]]
    cleaned = cleaned.merge(unit_costs, on="Reagent_ID", how="left")
    assert len(cleaned) == len(waste), "D11 merge changed the waste row count"
    cleaned["Waste_Cost_ZAR"] = cleaned["Quantity_Wasted"] * cleaned["Cost_Per_Unit_ZAR"]
    cleaned = cleaned.drop(columns="Cost_Per_Unit_ZAR")
    n_no_reagent = int(cleaned["Waste_Cost_ZAR"].isna().sum())
    return cleaned, {"waste_rows_without_reagent_cost": n_no_reagent}


# Table name -> cleaner. Waste needs two inputs, handled in pipeline.py.
CLEANERS = {
    "suppliers": clean_suppliers,
    "reagents": clean_reagents,
    "purchase_orders": clean_purchase_orders,
    "batch_inventory": clean_batch_inventory,
    "goods_receipts": clean_goods_receipts,
    "storage_locations": clean_storage_locations,
}
