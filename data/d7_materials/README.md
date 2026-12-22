# D7 — Building Materials

Common building materials used in Pakistani residential construction, with typical specifications and regional notes.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one material record |
| `materials.jsonl` | One record per line, each validated against schema |
| `validate_d7.py` | Runs jsonschema validation, prints counts by status/category |

## Record counts

Run `python data/d7_materials/validate_d7.py` for current counts.

| Category | Records |
|---|---|
| masonry | 2 |
| concrete | 1 |
| steel | 1 |
| roofing | 2 |
| finishes | 1 |
| plumbing | 1 |
| electrical | 1 |
| insulation | 1 |
| **Total** | **10** |

| Status | Records |
|---|---|
| confirmed | 8 |
| needs_source | 2 |

## Status meanings

- **confirmed** — Material and specification well-established from PSQCA standards or widely-known trade practice.
- **needs_source** — Material known but specific code clause not confirmed from primary document.
- **needs_documents_from_user** — Requires project-specific specs (not used yet).

## Missing / to-do

- Marble / granite flooring (locally quarried Balochistan marble — common in higher-spec 5-marla)
- Plaster types (sand-cement, gypsum)
- Paint specifications
- Sanitary ware (locally manufactured Shabbir / imported)
- Thermal brick / perforated brick for DHA-spec construction
- Specific PSQCA standard numbers for electrical wire and PVC pipe
