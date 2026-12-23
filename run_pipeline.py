#!/usr/bin/env python3
"""Single entry point for the pharma data-quality pipeline.

Usage (from the project root):

    uv run python run_pipeline.py --sample   # synthetic sample data
    uv run python run_pipeline.py            # authorised workbook in data/raw/

Runs clean -> Parquet -> checks -> run manifest, and exits non-zero if
any FAIL-severity check fails. See ``src/pharma_pipeline/pipeline.py``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from pharma_pipeline.pipeline import main

if __name__ == "__main__":
    sys.exit(main())
