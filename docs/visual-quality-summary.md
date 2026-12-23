# Visual quality summary

> A portfolio-facing scorecard based only on the documented findings. It is not a replacement for a live dashboard because the confidential source workbooks are not included in this repository.

## Scope cards

| **4,000**<br>Purchase orders | **6,000**<br>Batches | **2,000**<br>Waste transactions | **250**<br>Reagents |
|---|---|---|---|

## Intervention cards

| **17**<br>PO numbers repaired | **14**<br>Expiry dates flagged | **82**<br>Hazard classes filled as `Unknown` | **0 / 2,000**<br>Waste-cost rows matching the rule |
|---|---|---|---|

## Evidence bars

```text
Waste cost agreement       0 / 2,000       [                    ]  0.0%
Receipt dates before order 1,992 / 4,000   [██████████          ] 49.8%
Batch reagent link match   24 / 5,961      [                    ]  0.4%
Waste reagent link match   4 / 2,000       [                    ]  0.2%
Expired waste before expiry 286 / 352      [████████████████    ] 81.3%
```

## What the scorecard says

1. **The largest risk is not missing data alone; it is unreliable relationships.** Key fields technically join, but several business relationships do not agree semantically.
2. **The waste-cost rule is explicit and reproducible.** Recorded costs should not be used for analysis without reconciliation because none of the 2,000 rows matches quantity multiplied by unit cost.
3. **Conservative treatment is part of the design.** Unresolved findings are not hidden behind aggressive cleaning; they remain visible as limitations and review items.

## Suggested next visual layer

With authorised source workbooks available locally, this scorecard can become a generated HTML report with charts for missingness, waste by reason, cost reconciliation, date anomalies, and relationship-check outcomes. The current repository intentionally stops at evidence-backed documentation because the workbooks are confidential.
