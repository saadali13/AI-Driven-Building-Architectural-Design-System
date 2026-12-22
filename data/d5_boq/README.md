# D5 — BOQ (Bill of Quantities) Dataset

Master-prompt designation: **D5**

Quantity take-off factors and material specifications for Pakistani residential
construction, focused on 5-marla Lahore housing.

---

## Files

| File | Purpose |
|------|---------|
| `quantity_factors.jsonl` | 40 BOQ quantity factors (1 per line) |
| `schema.json` | JSON Schema for one quantity-factor record |
| `materials.jsonl` | Material specifications (copied from d7_materials) |
| `materials_schema.json` | JSON Schema for one material record |
| `validate_d5.py` | Validator for both JSONL files |

---

## Record count

- **quantity_factors.jsonl**: 40 records
- **materials.jsonl**: see file (copied from d7_materials seed)

---

## ⚠️ All coefficients are `needs_engineer_review`

Every `coefficient` in `quantity_factors.jsonl` is marked
`"status": "needs_engineer_review"`. These are common-practice
estimates drawn from CPWD schedules and Pakistani civil-engineering
references. They **must be verified** by a licensed professional
engineer before use in a live BOQ.

Do not use these values for tendering, procurement, or costing without
independent verification.

---

## Schema summary — quantity_factors.jsonl

```
factor_id         qf_NNN (zero-padded, 3+ digits)
element           building element description
trade             enum: civil | structural | masonry | finishing |
                        plumbing | electrical | external |
                        doors_windows | roof | foundation |
                        insulation | steel_work
quantity_basis    what the coefficient multiplies
coefficient       number per unit_in → unit_out (null if unknown)
unit_in           input unit (e.g. sqft, lft, no.)
unit_out          output unit (e.g. cft concrete, kg steel)
coverage_factor   fraction of input area covered (0–1) or null
wastage_pct       wastage allowance %
plot_context      applicable plot/building type
notes             string | null
status            needs_engineer_review | approximate | confirmed
source            object { document, clause, year, url }
```

---

## How to extend

1. Add records at the bottom of `quantity_factors.jsonl`.
2. Assign the next `qf_NNN` id.
3. Set `status: "needs_engineer_review"` unless a PE has confirmed.
4. Run `python data/d5_boq/validate_d5.py`.
5. Commit.

---

## Sources

- **CPWD Schedule of Rates** — Public Works Department standard quantities
- **BCP-2007** — Building Code of Pakistan 2007 (structural ratios)
- **Common practice** — civilengineerspk.com and Pakistani BOQ practice
- **Paint manufacturers** — Berger / ICI Pakistan coverage data

---

## Copyright note

No proprietary rate schedules have been reproduced. All coefficients
are derived from publicly cited rules-of-thumb and are marked
`needs_engineer_review`.
