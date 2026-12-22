# D6 — Design Guidelines

Master-prompt designation: **D6**

Residential design guidelines and norms for Pakistani housing, with a focus on
Lahore 5-marla plots. Covers quantitative room-size norms derived from the
retraced plan dataset and qualitative rules drawn from BCP-2007, NBC-Pakistan,
LDA bylaws, and common practice.

---

## Files

| File | Purpose |
|------|---------|
| `guidelines.jsonl` | 105 guideline records (1 JSON object per line) |
| `schema.json` | JSON Schema (Draft-07) for one record |
| `validate_d6.py` | Validator script — run before every commit |
| `room_norms.jsonl` | *(seed file — 12 rows from old d8_room_norms; superseded by guidelines.jsonl)* |

---

## Record count

**105 records** as of initial build (November 2024).

Category breakdown (approximate):

| Category | Count |
|----------|-------|
| room_size | 18 |
| room_dimension | 12 |
| adjacency | 10 |
| daylight_ventilation | 11 |
| orientation | 3 |
| plot_layout | 11 |
| structural | 11 |
| circulation | 9 |
| privacy | 4 |
| services | 7 |
| accessibility | 2 |

---

## Schema summary

Each record must have:

```
guideline_id      gl_NNN (zero-padded, 3+ digits)
category          enum (12 values)
subcategory       string
parameter         string
value_min         number | null
value_typical     number | null
value_max         number | null
unit              string | null
rule_text         string — the human-readable guideline
plot_context      string — e.g. "5-marla Lahore", "all"
applies_to_floors array of "ground"|"first"|"second"|"all" | null
status            enum: confirmed | approximate | derived_from_plans |
                        needs_source | needs_engineer_review
derived_from_plans  array of plan IDs | null
notes             string | null
source            object { document, clause, year, url }
```

Allowed `category` values:
`room_size`, `room_dimension`, `adjacency`, `daylight_ventilation`,
`circulation`, `orientation`, `plot_layout`, `structural`, `privacy`,
`accessibility`, `parking`, `services`

---

## Status semantics

| Status | Meaning |
|--------|---------|
| `confirmed` | From a named code/bylaw clause |
| `approximate` | Consistent with codes but clause not pinned |
| `derived_from_plans` | Measured from ≥2 retraced plans in dataset |
| `needs_source` | Rule is correct but source reference missing |
| `needs_engineer_review` | Structural/MEP — must be verified by PE |

---

## Data sources

- **FYP plan dataset** — 6 retraced 5-marla first-floor plans + 3 ground-floor
  plans; room dimensions measured in pixel space and converted to feet.
- **BCP-2007** — Building Code of Pakistan 2007 (structural, stair, height norms).
- **NBC-Pakistan** — National Building Code (ventilation, daylight, accessibility).
- **LDA Building Bylaws** — Lahore Development Authority regulations (setbacks,
  coverage). *Exact clauses marked `needs_source` — confirm from latest LDA docs.*
- **Common practice** — Consensus norms from Pakistani residential design
  literature and civil-engineering references on civilengineerspk.com.

---

## Validation

```bash
python data/d6_guidelines/validate_d6.py
python data/d6_guidelines/validate_d6.py --verbose   # show every record
```

Exit 0 = pass. Must pass before any merge to main.

---

## Extending the dataset

1. Add new records at the bottom of `guidelines.jsonl`.
2. Assign the next `gl_NNN` id (check the last line for the current max).
3. Set `status: "needs_source"` if the source reference is unknown.
4. Run the validator.
5. Commit with message `D6: add gl_NNN–gl_MMM (<category>)`.

**Never change a room dimension to remove an overlap without a measured
wall in the source image to justify it.** (Plan-JSON rule — also applies
to guidelines derived from plans.)

---

## Copyright note

Source images carry a civilengineerspk.com watermark. They are used only
to derive structured numerical data. No images are shipped in the dataset
or referenced in this file.
