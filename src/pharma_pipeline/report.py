"""Generate the HTML data-quality report and README chart PNGs.

Reads the cleaned Parquet tables plus ``run_manifest.json`` produced by a
pipeline run, so every visual is reproducible from the current data —
nothing is hand-copied from prose. Run after the pipeline:

    uv run python -m pharma_pipeline.report
    uv run python -m pharma_pipeline.report --processed-dir data/processed

Outputs (in the processed directory by default):
- ``quality_report.html`` — standalone report page
- ``charts/*.png`` — evidence scorecard, receipt-lag histogram (D10),
  waste-cost reconciliation (D11), waste by reason/department,
  batch status + interventions, missingness heatmap
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from .config import PROCESSED_DIR

log = logging.getLogger(__name__)

TEAL = "#0F766E"
AMBER = "#D97706"
RED = "#DC2626"
SLATE = "#334155"
GREY = "#94A3B8"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#CBD5E1",
        "axes.labelcolor": SLATE,
        "xtick.color": SLATE,
        "ytick.color": SLATE,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)


def _save(fig, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return path


def _b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def chart_evidence_scorecard(tables: dict[str, pd.DataFrame], out: Path) -> Path:
    """D10/D11/D12 headline rates computed from the cleaned tables."""
    waste = tables["waste_transactions"]
    receipts = tables["goods_receipts"]
    batches = tables["batch_inventory"]

    n_cost_match = int(
        (waste["Waste_Cost_ZAR"] == waste["Waste_Cost_Original_ZAR"]).sum()
    )
    n_receipt_neg = int(receipts["Receipt_Before_Order_Flag"].sum()) if "Receipt_Before_Order_Flag" in receipts else 0
    wj = waste.merge(
        batches[["Batch_ID", "Reagent_ID"]], on="Batch_ID", how="left",
        suffixes=("_w", "_b"),
    )
    n_waste_match = int((wj["Reagent_ID_w"] == wj["Reagent_ID_b"]).sum())
    expired = waste[waste["Waste_Reason"] == "Expired"]
    n_exp_before = int(expired["Waste_Before_Expiry_Flag"].sum()) if "Waste_Before_Expiry_Flag" in expired else 0

    rows = [
        ("Waste-cost agreement (D11)", n_cost_match, len(waste)),
        ("Receipt before order (D10)", n_receipt_neg, len(receipts)),
        ("Waste reagent = batch reagent (D12)", n_waste_match, len(waste)),
        ("Expired waste before expiry (D12)", n_exp_before, len(expired)),
    ]
    labels = [r[0] for r in rows][::-1]
    pcts = [100.0 * r[1] / r[2] if r[2] else 0.0 for r in rows][::-1]
    counts = [f"{r[1]:,} / {r[2]:,}" for r in rows][::-1]

    fig, ax = plt.subplots(figsize=(10, 4.2))
    fig.suptitle("Evidence scorecard — computed from this run's cleaned tables",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.02)
    colors = [RED if p > 40 else TEAL for p in pcts]
    bars = ax.barh(labels, pcts, color=colors, height=0.6)
    for bar, p, c in zip(bars, pcts, counts):
        ax.text(p + 1.2, bar.get_y() + bar.get_height() / 2,
                f"{c}  ({p:.1f}%)", va="center", fontsize=10.5, color=SLATE)
    ax.set_xlabel("% of checked rows")
    ax.set_xlim(0, 108)
    fig.text(0.5, -0.02, "Red = majority of rows affected.  See docs/decisions.md (D10–D12).",
             ha="center", fontsize=9.5, color=SLATE)
    return _save(fig, out)


def chart_receipt_lag(receipts: pd.DataFrame, out: Path) -> Path:
    """D10: days order→receipt; negative values are impossible."""
    days = receipts["Days_Order_To_Receipt"].dropna() if "Days_Order_To_Receipt" in receipts else pd.Series(dtype=float)
    fig, ax = plt.subplots(figsize=(9, 4.2))
    fig.suptitle("D10 — Days from order to receipt\nNegative = receipt dated before its order (impossible)",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.04)
    if len(days):
        ax.hist(days[days >= 0], bins=14, color=TEAL, edgecolor="white", label="Receipt after order")
        ax.hist(days[days < 0], bins=2, color=RED, edgecolor="white", label="Receipt BEFORE order (D10)")
        ax.axvline(0, color=RED, linewidth=2)
        ax.axvline(days.median(), color=SLATE, linestyle="--", linewidth=1.5,
                   label=f"Median {days.median():.0f} days")
        ax.text(0.02, 0.94, f"{int((days < 0).sum())} of {len(days)} receipts predate their order",
                transform=ax.transAxes, fontsize=10, color=RED, va="top")
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_xlabel("Days: Actual_Receipt_Date − Order_Date")
    ax.set_ylabel("Receipts")
    return _save(fig, out)


def chart_cost_reconciliation(waste: pd.DataFrame, out: Path) -> Path:
    """D11: recorded vs recalculated waste cost totals."""
    recorded = float(waste["Waste_Cost_Original_ZAR"].sum())
    recalculated = float(waste["Waste_Cost_ZAR"].sum())
    n_match = int((waste["Waste_Cost_ZAR"] == waste["Waste_Cost_Original_ZAR"]).sum())
    fig, ax = plt.subplots(figsize=(8.5, 4.2))
    fig.suptitle("D11 — Waste cost reconciliation: recorded vs quantity × unit cost",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.04)
    bars = ax.bar(
        ["Recorded\nWaste_Cost_Original_ZAR", "Recalculated (D11)\nQuantity × Cost_Per_Unit"],
        [recorded, recalculated], color=[GREY, TEAL], width=0.55,
    )
    for bar, v in zip(bars, [recorded, recalculated]):
        ax.text(bar.get_x() + bar.get_width() / 2, v * 1.02, f"R {v:,.0f}",
                ha="center", fontsize=11, color=SLATE, fontweight="bold")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"R {x:,.0f}"))
    ax.set_ylabel("Total waste cost (ZAR)")
    ax.set_ylim(0, max(recorded, recalculated) * 1.18)
    ax.text(0.5, -0.20, f"{n_match} / {len(waste)} rows matched the rule.",
            transform=ax.transAxes, ha="center", fontsize=10, color=RED)
    return _save(fig, out)


def chart_waste_breakdowns(waste: pd.DataFrame, out: Path) -> Path:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2))
    fig.suptitle(f"Waste transactions by reason and department (n={len(waste)})",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.02)
    vc = waste["Waste_Reason"].value_counts()
    axes[0].barh(vc.index[::-1], vc.values[::-1], color=TEAL, height=0.62)
    for i, v in enumerate(vc.values[::-1]):
        axes[0].text(v + 0.3, i, str(v), va="center", fontsize=10, color=SLATE)
    axes[0].set_xlabel("Waste records")
    axes[0].set_title("By reason", fontsize=11, color=SLATE)
    axes[0].set_xlim(0, vc.max() * 1.18 if len(vc) else 1)
    vd = waste["Department"].value_counts()
    axes[1].bar(vd.index, vd.values, color=TEAL, width=0.62)
    for i, v in enumerate(vd.values):
        axes[1].text(i, v + 0.4, str(v), ha="center", fontsize=10, color=SLATE)
    axes[1].set_ylabel("Waste records")
    axes[1].set_title("By department", fontsize=11, color=SLATE)
    axes[1].set_ylim(0, vd.max() * 1.2 if len(vd) else 1)
    plt.tight_layout()
    return _save(fig, out)


def chart_batch_status_interventions(
    tables: dict[str, pd.DataFrame], manifest: dict, out: Path
) -> Path:
    batches = tables["batch_inventory"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
    fig.suptitle(f"Batch inventory status and cleaning interventions (n={len(batches)})",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.02)
    vc = batches["Current_Status"].value_counts()
    axes[0].pie(
        vc.values,
        labels=[f"{k}\n{v}" for k, v in vc.items()],
        colors=[TEAL, AMBER, SLATE, GREY],
        wedgeprops={"width": 0.45, "edgecolor": "white"},
        textprops={"fontsize": 10, "color": SLATE},
    )
    axes[0].set_title("Current_Status", fontsize=11, color=SLATE)

    def stat(table: str, key: str) -> int:
        return int(manifest.get("tables", {}).get(table, {}).get("decision_stats", {}).get(key, 0))

    inter = pd.Series(
        {
            "D9 PO numbers repaired": stat("purchase_orders", "po_numbers_repaired"),
            "D4 expiry flagged": stat("batch_inventory", "bad_expiry_flagged"),
            "D5 lot filled Unknown": stat("batch_inventory", "lot_number_filled"),
            "D7 hazard filled": stat("reagents", "hazard_class_filled"),
            "D1 names renamed": stat("suppliers", "rows_renamed"),
            "D6 storage mismatch flagged": stat("batch_inventory", "storage_mismatch_flagged"),
        }
    )
    axes[1].barh(inter.index[::-1], inter.values[::-1], color=AMBER, height=0.6)
    for i, v in enumerate(inter.values[::-1]):
        axes[1].text(v + 0.08, i, str(v), va="center", fontsize=10, color=SLATE)
    axes[1].set_xlabel("Rows affected")
    axes[1].set_title("Rows touched per decision", fontsize=11, color=SLATE)
    axes[1].set_xlim(0, max(inter.max() * 1.25, 1))
    plt.tight_layout()
    return _save(fig, out)


def chart_missingness(tables: dict[str, pd.DataFrame], out: Path) -> Path:
    """Heatmap-style bar chart: % missing per column, worst first."""
    rows = []
    for name, frame in tables.items():
        for col in frame.columns:
            rows.append((f"{name}.{col}", 100.0 * frame[col].isna().mean()))
    rows.sort(key=lambda r: r[1], reverse=True)
    top = [r for r in rows if r[1] > 0][:18]
    fig, ax = plt.subplots(figsize=(10, max(4.2, 0.32 * len(top))))
    fig.suptitle(f"Missing values by column (% of rows) — {len(top)} column(s) affected",
                 fontsize=12, fontweight="bold", color=SLATE, y=1.01)
    if not top:
        ax.text(0.5, 0.5, "No missing values in any cleaned column.",
                ha="center", va="center", fontsize=12, color=SLATE)
        ax.set_xlim(0, 1)
        return _save(fig, out)
    labels = [r[0] for r in top][::-1]
    vals = [r[1] for r in top][::-1]
    colors = [RED if v > 5 else (AMBER if v > 0 else TEAL) for v in vals]
    bars = ax.barh(labels, vals, color=colors, height=0.62)
    for bar, v in zip(bars, vals):
        if v > 0:
            ax.text(v + 0.15, bar.get_y() + bar.get_height() / 2, f"{v:.1f}%",
                    va="center", fontsize=9.5, color=SLATE)
    ax.set_xlabel("% missing")
    ax.set_xlim(0, max(vals) * 1.18 if vals and max(vals) > 0 else 1)
    return _save(fig, out)


def load_tables(processed_dir: Path) -> dict[str, pd.DataFrame]:
    tables = {}
    for path in sorted(processed_dir.glob("*.parquet")):
        tables[path.stem] = pd.read_parquet(path)
    return tables


def generate(processed_dir: Path = PROCESSED_DIR) -> Path:
    """Build charts + HTML report from a pipeline run's outputs."""
    manifest_path = processed_dir / "run_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"No run manifest at {manifest_path}. Run the pipeline first: "
            "uv run python run_pipeline.py --sample"
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    tables = load_tables(processed_dir)
    charts_dir = processed_dir / "charts"

    paths = {
        "scorecard": chart_evidence_scorecard(tables, charts_dir / "evidence_scorecard.png"),
        "receipt_lag": chart_receipt_lag(tables["goods_receipts"], charts_dir / "receipt_lag.png"),
        "cost": chart_cost_reconciliation(tables["waste_transactions"], charts_dir / "cost_reconciliation.png"),
        "waste": chart_waste_breakdowns(tables["waste_transactions"], charts_dir / "waste_breakdowns.png"),
        "batch": chart_batch_status_interventions(tables, manifest, charts_dir / "batch_status_interventions.png"),
        "missingness": chart_missingness(tables, charts_dir / "missingness.png"),
    }

    checks = manifest.get("checks", {}).get("checks", [])
    check_rows = "".join(
        "<tr>"
        f"<td>{html.escape(str(c.get('name', '')))}</td>"
        f"<td>{html.escape(str(c.get('severity', '')).upper())}</td>"
        f"<td>{'PASS' if c.get('passed') else 'FAIL'}</td>"
        f"<td>{html.escape(str(c.get('detail', '')))}</td>"
        "</tr>"
        for c in checks
    )
    table_rows = "".join(
        "<tr>"
        f"<td>{html.escape(name)}</td>"
        f"<td>{info.get('rows_in')}</td><td>{info.get('rows_out')}</td>"
        f"<td>{html.escape(json.dumps(info.get('decision_stats', {}), default=str))}</td>"
        "</tr>"
        for name, info in sorted(manifest.get("tables", {}).items())
    )

    def img(key: str, alt: str) -> str:
        return f'<img alt="{html.escape(alt)}" src="data:image/png;base64,{_b64(paths[key])}">'

    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Pharma Data Quality Report</title>
<style>
 body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 1080px; padding: 0 1rem; color: #1e293b; }}
 h1 {{ color: #0f766e; }} h2 {{ color: #334155; margin-top: 2.2rem; }}
 img {{ max-width: 100%; height: auto; border: 1px solid #e2e8f0; border-radius: 8px; }}
 table {{ border-collapse: collapse; width: 100%; font-size: 0.9rem; }}
 th, td {{ border: 1px solid #e2e8f0; padding: 0.4rem 0.6rem; text-align: left; vertical-align: top; }}
 th {{ background: #f1f5f9; }} .meta {{ color: #64748b; font-size: 0.9rem; }}
</style></head><body>
<h1>Pharmaceutical Data Quality Report</h1>
<p class="meta">Generated by <code>pharma_pipeline.report</code> from the cleaned tables and run manifest.
Pipeline v{html.escape(str(manifest.get('pipeline_version', '?')))} ·
run at {html.escape(str(manifest.get('run_at', '?')))} ·
input SHA-256 <code>{html.escape(str(manifest.get('input_sha256', '?'))[:16])}…</code></p>
<p>FAIL-severity checks guard the cleaning invariants (D1, D3, D4, D7, D9, D11).
WARN-severity findings are the documented-not-fixed issues (D2, D6, D10, D12) —
see <code>docs/decisions.md</code>. Flag columns (<code>*_Flag</code>) now carry those
limitations inside the cleaned tables themselves.</p>

<h2>Evidence scorecard</h2>
{img("scorecard", "Evidence scorecard")}

<h2>D10 — Receipts dated before their order</h2>
{img("receipt_lag", "Receipt lag histogram")}

<h2>D11 — Waste cost reconciliation</h2>
{img("cost", "Waste cost reconciliation")}

<h2>Waste breakdowns</h2>
{img("waste", "Waste by reason and department")}

<h2>Batch status and interventions</h2>
{img("batch", "Batch status and rows touched per decision")}

<h2>Missingness</h2>
{img("missingness", "Missing values by column")}

<h2>Check results</h2>
<table><tr><th>Check</th><th>Severity</th><th>Result</th><th>Detail</th></tr>{check_rows}</table>

<h2>Tables and decision stats</h2>
<table><tr><th>Table</th><th>Rows in</th><th>Rows out</th><th>Decision stats</th></tr>{table_rows}</table>
</body></html>"""

    html_path = processed_dir / "quality_report.html"
    html_path.write_text(doc, encoding="utf-8")
    log.info("Wrote %s and %d charts in %s", html_path, len(paths), charts_dir)
    return html_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate the HTML quality report from pipeline outputs.")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    generate(args.processed_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
