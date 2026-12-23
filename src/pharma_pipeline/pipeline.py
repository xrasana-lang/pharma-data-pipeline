"""End-to-end runner: read -> clean -> write Parquet -> check -> manifest.

This replaces the manual "run these ~17 scripts in the right order"
workflow. Exit code is non-zero if any FAIL-severity check fails;
WARN-severity findings (documented-not-fixed issues) are reported and
recorded but do not stop the run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from . import __version__
from .analysis import build_analysis_tables
from .checks import check_cleaned_tables
from .clean import (
    CLEANERS,
    add_batch_flags,
    add_receipt_flags,
    add_waste_flags,
    clean_waste_transactions,
)
from .config import PROCESSED_DIR, RAW_FILE, SAMPLE_FILE, SHEETS, processed_path, validate_tables
from .profile import profile_workbook

log = logging.getLogger(__name__)


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_workbook(path: Path) -> dict[str, pd.DataFrame]:
    """Load every expected sheet and validate the schema contract.

    Missing sheets or required columns are a hard error here, with a
    message naming the sheet/column — instead of a KeyError later.
    """
    tables: dict[str, pd.DataFrame] = {}
    with pd.ExcelFile(path) as xls:
        for name, sheet in SHEETS.items():
            if sheet not in xls.sheet_names:
                raise ValueError(f"Workbook {path} is missing sheet {sheet!r}")
            tables[name] = xls.parse(sheet)
    validate_tables(tables, source=path)
    return tables


def run(input_file: Path, output_dir: Path, manifest_path: Path | None = None) -> int:
    """Run the full pipeline. Returns 0 on success, 1 on FAIL checks."""
    output_dir.mkdir(parents=True, exist_ok=True)
    raw = load_workbook(input_file)
    profiles = profile_workbook(raw)

    cleaned: dict[str, pd.DataFrame] = {}
    stats: dict[str, dict] = {}
    for name, cleaner in CLEANERS.items():
        cleaned[name], stats[name] = cleaner(raw[name])
        log.info("%s: %d rows in, %d rows out", name, len(raw[name]), len(cleaned[name]))
    cleaned["waste_transactions"], stats["waste_transactions"] = clean_waste_transactions(
        raw["waste_transactions"], raw["reagents"]
    )
    log.info(
        "waste_transactions: %d rows in, %d rows out",
        len(raw["waste_transactions"]),
        len(cleaned["waste_transactions"]),
    )

    # Cross-table WARN flags (D6/D10/D12): additive columns only — no
    # values are altered, but the documented limitations now travel
    # with the cleaned tables for every downstream user.
    cleaned["goods_receipts"], receipt_stats = add_receipt_flags(
        cleaned["goods_receipts"], cleaned["purchase_orders"]
    )
    stats["goods_receipts"].update(receipt_stats)
    cleaned["batch_inventory"], batch_stats = add_batch_flags(
        cleaned["batch_inventory"], cleaned["storage_locations"]
    )
    stats["batch_inventory"].update(batch_stats)
    cleaned["waste_transactions"], waste_stats = add_waste_flags(
        cleaned["waste_transactions"], cleaned["batch_inventory"]
    )
    stats["waste_transactions"].update(waste_stats)

    for name, frame in cleaned.items():
        frame.to_parquet(processed_path(name) if output_dir == PROCESSED_DIR else output_dir / f"{name}.parquet", index=False)

    # Analytical layer (trusted columns only — see analysis.py). Written
    # alongside the cleaned tables; failures here must not mask check
    # results, so they are logged and recorded in the manifest.
    analysis_tables: dict[str, pd.DataFrame] = {}
    try:
        analysis_tables = build_analysis_tables(cleaned)
        for name, frame in analysis_tables.items():
            frame.to_parquet(output_dir / f"{name}.parquet", index=False)
            log.info("analysis %s: %d rows", name, len(frame))
    except Exception:
        log.exception("Analysis layer failed; continuing with cleaned tables only")

    report = check_cleaned_tables(cleaned)
    for result in report.results:
        level = logging.ERROR if result.severity == "fail" and not result.passed else logging.INFO
        log.log(level, "[%s] %s: %s", result.severity.upper(), result.name,
                "PASS" if result.passed else f"FAIL — {result.detail}")

    manifest = {
        "pipeline_version": __version__,
        "run_at": datetime.now(UTC).isoformat(),
        "input_file": str(input_file),
        "input_sha256": sha256_of(input_file),
        "tables": {
            name: {
                "rows_in": len(raw[name]),
                "rows_out": len(cleaned[name]),
                "columns_out": list(cleaned[name].columns),
                "decision_stats": stats.get(name, {}),
                "profile": profiles.get(name, {}),
            }
            for name in cleaned
        },
        "analysis_tables": {
            name: {"rows": len(frame), "columns_out": list(frame.columns)}
            for name, frame in analysis_tables.items()
        },
        "checks": report.to_dict(),
    }
    manifest_path = manifest_path or (output_dir / "run_manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    log.info("Manifest written to %s", manifest_path)

    if report.failures:
        log.error("%d FAIL-severity check(s) failed", len(report.failures))
        return 1
    log.info("Pipeline complete: %d warnings (documented, not fixed)", len(report.warnings))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the pharma data-quality pipeline.")
    parser.add_argument("--input", type=Path, default=RAW_FILE,
                        help="Source workbook (default: data/raw/Ubuntu_Pharma_Inventory_Dataset.xlsx)")
    parser.add_argument("--sample", action="store_true",
                        help="Run on the committed synthetic sample instead of the confidential workbook")
    parser.add_argument("--output-dir", type=Path, default=PROCESSED_DIR,
                        help="Directory for Parquet outputs and the run manifest")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    input_file = SAMPLE_FILE if args.sample else args.input
    if not input_file.exists():
        parser.error(
            f"Input workbook not found: {input_file}\n"
            "Either place the authorised workbook there, or run with "
            "--sample (or `uv run python run_pipeline.py --sample`)."
        )
    return run(input_file, args.output_dir)


if __name__ == "__main__":
    sys.exit(main())
