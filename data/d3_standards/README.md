# D3 — Structural & Safety Standards

Pakistani building codes and safety standards applicable to residential construction.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one standard record |
| `standards.jsonl` | One record per line, each validated against schema |
| `validate_d3.py` | Runs jsonschema validation, prints counts by status/domain |

## Record counts

Run `python data/d3_standards/validate_d3.py` for current counts.

| Domain | Records |
|---|---|
| seismic | 4 |
| structural | 2 |
| fire | 2 |
| wind | 1 |
| **Total** | **9** |

| Status | Records |
|---|---|
| confirmed | 3 |
| needs_source | 3 |
| needs_engineer_review | 3 |

## Status meanings

- **confirmed** — Value and clause verified against named code document.
- **needs_source** — Rule is widely cited but primary code document not yet obtained; `source.year` may be null.
- **needs_engineer_review** — Design-formula value that varies by site conditions; a licensed structural/geotechnical engineer must specify the actual value for each project.

## Primary sources

| Code | Full title | Custodian |
|---|---|---|
| BCP-2007 | Building Code of Pakistan (Seismic Provisions) 2007 | Pakistan Engineering Council / NED University |
| NBC-Pakistan | National Building Code of Pakistan | Ministry of Housing & Works |

## Missing / to-do

- Minimum reinforcement ratios for columns/beams (BCP-2007, Chapter 4) — needs engineer review records
- NBC Pakistan fire egress clause numbers — primary document not yet obtained
- Basic wind speeds for Islamabad, Karachi, Lahore from BCP-2007 wind chapter
- Soil classification zones for seismic amplification (BCP-2007 Table 4-2)
- DHA / Bahria Town fire suppression requirements (needs documents from user)
