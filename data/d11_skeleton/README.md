# D11 — Skeleton Plan Records

Structured textual summaries of floor plans, one record per plan-floor, intended as RAG context chunks and LLM input. Each record describes room types, areas, and key features without transmitting pixel data.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one skeleton record |
| `skeletons.jsonl` | **Empty** — awaiting Stage 2 plan verification |
| `validate_d11.py` | Runs jsonschema validation, prints counts |

## Why skeletons.jsonl is empty

Skeleton area measurements must come from verified plan geometry. Plans can only be counted as verified once the user has completed the overlay review (Stage 1 condition c) and set `status: verified` on individual plans. Currently 0 plans are user-verified.

**Populates automatically in Stage 2:** once plans are verified, `tools/build_plan.py` or a new `tools/build_skeleton.py` script will read `data/plans_px/*.json`, compute room areas in sq ft, and write one skeleton record per ground + first floor plan.

## Schema overview

Each record links to a `plan_id` from `data/plans_px/` and contains:
- Plot dimensions (width × depth in ft, marla size)
- Total built-up area in sq ft
- Room-by-room summary with area in sq ft
- Boolean flags: `has_garage`, `has_servant_room`, `has_attached_bath`
- Design style tier: budget / standard / executive / luxury

## Intended use

Skeleton records are the primary RAG chunks for plan-related queries:
- "How many bedrooms in this plan?"
- "What is the total area of the master bedroom?"
- "Which 5-marla plan has an attached bathroom on the ground floor?"

They complement but do not replace the pixel-level `plans_px/*.json` data used by Stage 2 and 4.
