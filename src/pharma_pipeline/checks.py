"""Data-quality checks with an explicit severity model.

- **FAIL** checks assert invariants the cleaning rules guarantee (D1, D3,
  D4, D9, D11). A failure means the code or input changed unexpectedly —
  the pipeline stops with a non-zero exit.
- **WARN** checks report documented-but-unfixed data properties (D2, D6,
  D8, D10, D12). They never fail the run; they are recorded in the run
  manifest so regressions in *known* issues stay visible.

This replaces the old print-only ``check_*.py`` scripts, which reported
problems but always exited 0.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd


@dataclass
class CheckResult:
    name: str
    severity: str  # "fail" or "warn"
    passed: bool
    detail: str = ""
    value: float | int | None = None


@dataclass
class CheckReport:
    results: list[CheckResult] = field(default_factory=list)

    def add(self, name: str, severity: str, passed: bool, detail: str = "", value=None):
        self.results.append(CheckResult(name, severity, passed, detail, value))

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if r.severity == "fail" and not r.passed]

    @property
    def warnings(self) -> list[CheckResult]:
        return [r for r in self.results if r.severity == "warn" and not r.passed]

    def to_dict(self) -> dict:
        return {
            "checks": [vars(r) for r in self.results],
            "failures": [r.name for r in self.failures],
            "warnings": [r.name for r in self.warnings],
        }


def count_orphans(child: pd.DataFrame, child_col: str, parent: pd.DataFrame, parent_col: str) -> int:
    """Child values (ignoring missing) with no match in the parent table."""
    values = child[child_col].dropna()
    return int((~values.isin(parent[parent_col])).sum())


def check_cleaned_tables(tables: dict[str, pd.DataFrame]) -> CheckReport:
    """Run all checks against cleaned tables.

    Expected keys: suppliers, reagents, purchase_orders, batch_inventory,
    goods_receipts, storage_locations, waste_transactions.
    """
    report = CheckReport()
    orders = tables["purchase_orders"]
    batches = tables["batch_inventory"]
    waste = tables["waste_transactions"]
    receipts = tables["goods_receipts"]

    # --- FAIL: invariants guaranteed by the cleaning rules -------------
    report.add(
        "D9: PO_Number unique after repair",
        "fail",
        bool(orders["PO_Number"].is_unique),
        f"duplicated PO numbers: {int(orders['PO_Number'].duplicated().sum())}",
    )
    report.add(
        "D3: Order_Date fully parsed",
        "fail",
        int(orders["Order_Date"].isna().sum()) == 0,
        f"unparseable Order_Date rows: {int(orders['Order_Date'].isna().sum())}",
    )
    report.add(
        "D4: no Expiry_Date before Manufacture_Date",
        "fail",
        int((batches["Expiry_Date"] < batches["Manufacture_Date"]).sum()) == 0,
        f"remaining bad expiry rows: {int((batches['Expiry_Date'] < batches['Manufacture_Date']).sum())}",
    )
    report.add(
        "D1: no Merck name variants remain",
        "fail",
        not tables["suppliers"]["Supplier_Name"].isin(["Merck SA", "MERCK"]).any(),
    )
    report.add(
        "D7: no missing Hazard_Class remains",
        "fail",
        int(tables["reagents"]["Hazard_Class"].isna().sum()) == 0,
    )
    gap = (orders["Expected_Delivery_Date"] - orders["Order_Date"]).dt.days
    report.add(
        "D3: no negative delivery gaps",
        "fail",
        int((gap < 0).sum()) == 0,
        f"negative gaps: {int((gap < 0).sum())}",
    )
    report.add(
        "Keys unique: Supplier_ID, Reagent_ID, Batch_ID",
        "fail",
        all(
            tables[t][c].is_unique
            for t, c in [
                ("suppliers", "Supplier_ID"),
                ("reagents", "Reagent_ID"),
                ("batch_inventory", "Batch_ID"),
            ]
        ),
    )
    report.add(
        "D11: waste cost recomputed for every row with a reagent",
        "fail",
        int(waste["Waste_Cost_ZAR"].isna().sum())
        == int(waste["Waste_Cost_Original_ZAR"].isna().sum()),
        "mismatch between calculated and original missing-cost counts",
    )

    # --- WARN: documented, not fixed (D2/D6/D10/D12) -------------------
    orphans_orders_suppliers = count_orphans(orders, "Supplier_ID", tables["suppliers"], "Supplier_ID")
    report.add(
        "Links: orders -> suppliers orphans",
        "warn",
        orphans_orders_suppliers == 0,
        "orders referencing missing suppliers",
        value=orphans_orders_suppliers,
    )
    orphans_batches_reagents = count_orphans(batches, "Reagent_ID", tables["reagents"], "Reagent_ID")
    report.add(
        "Links: batches -> reagents orphans",
        "warn",
        orphans_batches_reagents == 0,
        "batches referencing missing reagents",
        value=orphans_batches_reagents,
    )
    receipt_orphans = count_orphans(receipts, "PO_Number", orders, "PO_Number")
    report.add(
        "D10: receipts with no matching order",
        "warn",
        receipt_orphans == 0,
        "receipts whose PO_Number matches no (repaired) order",
        value=receipt_orphans,
    )
    joined = receipts.merge(orders[["PO_Number", "Order_Date"]], on="PO_Number", how="left")
    days = (joined["Actual_Receipt_Date"] - joined["Order_Date"]).dt.days
    n_negative = int((days < 0).sum())
    report.add(
        "D10: receipts dated before their order",
        "warn",
        n_negative == 0,
        "goods receipt cannot predate its order; link/date unreliable",
        value=n_negative,
    )
    waste_joined = waste.merge(
        batches[["Batch_ID", "Reagent_ID"]], on="Batch_ID", how="left",
        suffixes=("_waste", "_batch"),
    )
    n_waste_mismatch = int(
        (waste_joined["Reagent_ID_waste"] != waste_joined["Reagent_ID_batch"]).sum()
    )
    report.add(
        "D12: waste reagent disagrees with batch reagent",
        "warn",
        n_waste_mismatch == 0,
        "waste-to-batch link unreliable; use waste's own columns",
        value=n_waste_mismatch,
    )
    return report
