"""profile_waste_transactions — DEPRECATED shim.

The standalone profile/clean/check scripts were replaced by the
``pharma_pipeline`` package with a single entry point. Run instead:

    uv run python run_pipeline.py --sample   # synthetic sample data
    uv run python run_pipeline.py            # authorised workbook

See README.md ("Running the project") and docs/decisions.md.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pharma_pipeline.pipeline import main  # noqa: E402

if __name__ == "__main__":
    print("profile_waste_transactions: deprecated — delegating to run_pipeline.py", file=sys.stderr)
    sys.exit(main())
