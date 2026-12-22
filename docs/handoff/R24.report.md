# Task R24 Report — Arbitrary Plot Size Normalisation & Area-Bracket Bylaws

## What Changed
All edited files were backed up to `_backup_8dec/claude/` prior to editing.
1. **Server-Side Postel Plot Normalisation** ([generation/brief_parser.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py)):
   - Added `normalise_plot_size(...)` mirroring `frontend-v2/src/utils/postel.ts`: parses explicit dimensions (`22x50`, `38.5x70`, `40'x68'`, `40 by 68`) or area-only inputs (`7.5 marla`, `1 kanal`, `sq yd`, `sq ft`), computes `area_sqft`, `marla`, `kanal`, `sqyd`, and flags `is_standard_size`.
2. **Area-Bracket Resolution & Assumptions** ([generation/rag/bylaw_context.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/rag/bylaw_context.py), [generation/rag/rule_retriever.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/rag/rule_retriever.py), [generation/rag/hybrid_rag.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/rag/hybrid_rag.py)):
   - Added `RuleRetriever.get_bracket_label(...)` reading the matching area bracket from `data/rules/rules_table.jsonl` (never inventing bylaw numbers).
   - Updated `get_bylaw_context(...)` to use `normalise_plot_size(...)`, record `bracket_label`, `is_standard_size`, and `authority_assumed` on `BylawContext`, emit plain-English non-standard assumptions (`"Non-standard plot (...): rules for <bracket> applied."`), and ask the user to confirm authority when none was specified.
3. **Plain-English Rules Applied & Impossible-Plot Rejection** ([generation/rules_applied.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/rules_applied.py), [generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Added `rule`, `value`, and `source_clause` in plain English on every item in `rules_applied["items"]` (no internal field names).
   - Forwarded `ctx.assumptions` into `lay["assumptions"]`, and added clean rejection (`NO_VALID_DESIGN` + smallest feasible plot suggestion) for truly impossible plots (`width < 14 ft`, `length < 24 ft`, or `area < 400 sq ft`), while preserving R23 near-miss `feasible_alternatives` / `suggestions` for non-standard plots.

## Verified Test Table (`tests/test_any_plot_size_r24.py`, offline)
| Input | Normalised Size | Area Bracket Used | Setbacks (F/R/S ft) | Max Coverage | Result |
|---|---|---|---|---|---|
| `22x50` | `22x50` (`1100 sqft`, `4.89m`, non-std) | `Less than 5-Marla` | `5 / 5 / 0` | `80%` | **design ok** |
| `25x45` | `25x45` (`1125 sqft`, `5.00m`, std) | `5 Marla & above but less than 10 marlas` | `5 / 5 / 0` | `75%` | **design ok** |
| `31x61` | `31x61` (`1891 sqft`, `8.40m`, non-std) | `5 Marla & above but less than 10 marlas` | `5 / 5 / 0` | `75%` | **design ok** |
| `36x58` | `36x58` (`2088 sqft`, `9.28m`, non-std) | `5 Marla & above but less than 10 marlas` | `5 / 5 / 0` | `75%` | **design ok** |
| `38.5x70 corner` (CDA) | `38.5x70` (`2695 sqft`, `11.98m`, non-std) | `Terraced Type A; 201-320 sq yd; frontage 30-39 ft` | `15 / 10 / 5` | `70%` | **design ok** |
| `40x80` | `40x80` (`3200 sqft`, `14.22m`, non-std) | `10 Marlas to 30 Marlas` | `10 / 7 / 5` | `70%` | **design ok** |
| `50x90` | `50x90` (`4500 sqft`, `20.00m`, std) | `10 Marlas to 30 Marlas` | `10 / 7 / 5` | `65%` | **design ok** |
| `60x100` | `60x100` (`6000 sqft`, `26.67m`, non-std) | `10 Marlas to 30 Marlas` | `10 / 7 / 5` | `65%` | **design ok** |
| `7.5 marla` | `31x54` (`1674 sqft`, `7.50m`, non-std) | `5 Marla & above but less than 10 marlas` | `5 / 5 / 0` | `75%` | **design ok** |
| `12x25` (too small) | `12x25` (`300 sqft`, `1.33m`, non-std) | `Less than 5-Marla` | `5 / 5 / 0` | `80%` | **rejected** (`NO_VALID_DESIGN`) |

## Test Command & Result
- `$env:ARCHAI_LLM_OFF='1'; $env:ARCHAI_USE_SQLITE='1'; python -m pytest -s tests/test_any_plot_size_r24.py`
- **2 passed in 85.42s** (exit code 0).
