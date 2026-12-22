# D8 — Room Norms

Typical and minimum dimension / area norms for room types in Pakistani residential construction, primarily derived from the FYP 5-marla plan dataset.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one room norm record |
| `room_norms.jsonl` | One record per line, each validated against schema |
| `validate_d8.py` | Runs jsonschema validation, prints counts |

## Record counts

Run `python data/d8_room_norms/validate_d8.py` for current counts.

| Room type | Records |
|---|---|
| bedroom_master | 3 |
| bedroom_single | 1 |
| kitchen | 2 |
| bathroom | 2 |
| lounge | 1 |
| staircase | 1 |
| lobby | 1 |
| garage | 1 |
| **Total** | **12** |

| Status | Records |
|---|---|
| derived_from_plans | 10 |
| needs_source | 2 |

## Status meanings

- **derived_from_plans** — Value observed and measured from the FYP plan dataset (5-marla Lahore residential). Representative but NOT an official standard.
- **needs_source** — Value commonly cited in practice but primary code/bylaw document not confirmed.
- **confirmed** — Value sourced from a named official code or bylaw (none yet).

## Important note

Most values here are `derived_from_plans` — they describe what was observed in the dataset, not what any authority mandates. For regulatory minimums, cross-reference D2 (regulations) and D3 (standards).

## Missing / to-do

- Drawing room norms (separate from lounge, present in some 5-marla plans)
- Servant room / outhouse norms
- Stair riser/tread dimensions (standard 7"/11" or 8"/10")
- Minimum window area as % of floor area (LDA/NBC requirement — needs primary source)
- 10-marla and 1-kanal norms (larger plots not in current dataset)
