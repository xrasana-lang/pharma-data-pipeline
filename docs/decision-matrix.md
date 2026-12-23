# Data-quality decision matrix

This matrix is the visual summary of the detailed evidence in [`decisions.md`](decisions.md). It separates what was changed from what was deliberately left unresolved.

## Treatment overview

| ID | Area | Evidence | Treatment | Confidence | Traceability |
|---|---|---|---|---|---|
| D1 | Supplier names | `Merck`, `Merck SA`, and `MERCK` represent 17 rows | Standardised to `Merck` | High | Supplier IDs retained |
| D2 | Supplier country | 17 Merck rows span 5 countries | Not fixed | Low | Country left unchanged |
| D3 | Purchase-order dates | Three date formats across 4,000 rows | Parsed as day/month/year and converted to dates | High | Source values remain available in raw input |
| D4 | Batch expiry | 14 dates occur 5 days before manufacture | Cleared and flagged | High | Batch rows retained; flag added |
| D5 | Batch identifiers | 100 missing lot numbers; 116 missing storage locations | Filled lot number with `Unknown`; preserved missing storage links | Medium | Join-sensitive fields not fabricated |
| D6 | Storage metadata | Storage type and temperature range disagree | Not fixed | Low | Both source columns retained |
| D7 | Hazard class | 82 of 250 reagents have no class | Filled with `Unknown` | Medium | Unknown is distinct from a safety classification |
| D8 | Hazard labels | Some labels appear implausible | Not fixed | Low | Safety officer review required |
| D9 | Purchase-order sequence | 17 rows contain repeated `PO000123` values | Repaired by row position | High | Original value and repair flag retained |
| D10 | Receipt/order links | 1,992 of 4,000 receipts predate their order | Excluded from affected analysis | Low | Limitation documented |
| D11 | Waste cost | 0 of 2,000 rows match quantity × unit cost | Recalculated from quantity and unit cost | High | Recorded cost retained for reconciliation |
| D12 | Waste/batch links | Only 4 of 2,000 reagent links agree; 803 waste dates predate manufacture | Excluded from affected analysis | Low | Waste's own columns used instead |

## Confidence legend

- **High** — the evidence supports a reproducible correction or rule.
- **Medium** — the treatment is safe for visibility but should not be interpreted as domain truth.
- **Low** — the issue is preserved and documented because the available source evidence cannot support a reliable correction.

## Design principle

The pipeline distinguishes **cleaning** from **claiming certainty**. A value may be standardised for consistent analysis while the underlying business meaning remains open for confirmation. Original values, flags, and limitations are preserved wherever a correction could affect auditability.
