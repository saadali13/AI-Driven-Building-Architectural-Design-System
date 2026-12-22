# D5 — Climate Data

Climate parameters for Pakistani cities relevant to residential building design (thermal comfort, rain load, wind).

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one climate record |
| `climate.jsonl` | One record per line, each validated against schema |
| `validate_d5.py` | Runs jsonschema validation, prints counts |

## Record counts

Run `python data/d5_climate/validate_d5.py` for current counts.

| City | Records |
|---|---|
| Lahore | 6 |
| Karachi | 2 |
| Islamabad | 2 |
| **Total** | **10** |

| Status | Records |
|---|---|
| approximate | 8 |
| confirmed | 1 |
| needs_source | 1 |

## Status meanings

- **confirmed** — Directly sourced from a named document with clause.
- **approximate** — Consistent with public summaries of PMD data but exact 30-year climatological normal not confirmed from primary PMD source; suitable for RAG context, NOT for formal engineering calculations.
- **needs_source** — Value is general knowledge; primary document needed.

## ⚠️ Important caution

Most records are **approximate**. For structural / HVAC engineering use, obtain exact 30-year normals from the **Pakistan Meteorological Department (PMD)** primary data products at [pmd.gov.pk](https://www.pmd.gov.pk). The values here are suitable for conversational context (e.g. "Lahore is hot and humid in summer") but not for design calculations.

## Missing / to-do

- Exact PMD 30-year normals (1991-2020) for Lahore, Karachi, Islamabad — requires PMD data files from user
- Design dry-bulb and wet-bulb temperatures for HVAC sizing
- Heating/cooling degree days (base 18.3°C)
- Solar radiation (kWh/m²/day) — relevant for solar panel feasibility
- Peshawar, Multan, Faisalabad climate data
