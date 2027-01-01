# Task R21b Report — Wire Layout Variants into First Generation

## What Changed
1. **First-Generation Variant & Seed Wiring** ([api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py), [generation/gemini_cad_engine.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/gemini_cad_engine.py)):
   - `/api/generate` and `/api/generate_job` now accept optional `variant_index` (`0..2`, default `0`) and `seed` (mapped to `abs(seed) % 3` when `variant_index` is omitted), reject invalid values (`-1`, `3`, non-int, bool) with HTTP `400`, and return `variant_index`, `concept`, and `corridor_fallback` in the response.
   - `synthesize_from_prompt` and `synthesize_design` forward `variant_index` and `seed` to `_program_solve(...)`.
2. **Cache & Dedupe + Zero LLM Spend on Variants** ([generation/layout_intent.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/layout_intent.py)):
   - `plan_layout(..., variant_index=0)` includes `# variant_index=<n>` in the prompt/cache key so variant 1 never reuses variant 0's cached intent, and skips `_call_llm` whenever `variant_index > 0` (using offline reference layouts instead — zero Gemini credits spent on variants).
3. **Brief-Driven Concept Ranking** ([generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Added `_concept_order_for_brief(brief, site_req)` (documented inline): explicit courtyard/L-shape/U-shape briefs put that courtyard concept first; north-facing and corner plots rank `front_court` ahead of `rear_court` and `twin_court` during variant rotation.
4. **Corridor Fallback Filtering** ([generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Filtered out corridor layouts whenever non-corridor valid layouts exist for the same brief; only falls back to a corridor layout if it is the only valid option, setting `corridor_fallback: True` and adding an assumption note.
5. **Offline `/api/layout_options` Endpoint** ([api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py), [generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Added `POST /api/layout_options` calling `layout_options(...)` offline (zero LLM calls), returning up to 3 distinct valid options (`Layout A` / `Layout B` / `Layout C`) with `variant_index`, `concept`, `corridor_fallback`, `stair`, `porch`, and `rooms_fingerprint`.

## Verified Fingerprint Table (10 Marla `35x65`, CDA Islamabad, 2 storey, 4 bedrooms, drawing, TV lounge, kitchen, car porch)
| Option | `variant_index` | Concept | `corridor_fallback` | Ground-Floor Room Order (`rooms_fingerprint`) |
|---|---|---|---|---|
| **Layout A** | `0` | `classic` | `false` | `SIDE PASSAGE -> REAR LAWN -> TV LOUNGE -> STAIRWELL -> KITCHEN -> DRAWING ROOM -> CAR PORCH -> FRONT LAWN -> DRIVEWAY -> FRONT LAWN -> BEDROOM 1 -> DRESSING -> BATH 1 -> BEDROOM 2 -> DRESSING -> BATH 2` |
| **Layout B** | `1` | `front_court` | `false` | `SIDE PASSAGE -> REAR LAWN -> TV LOUNGE -> STAIRWELL -> KITCHEN -> COURTYARD LAWN -> CAR PORCH -> DRAWING ROOM -> FRONT LAWN -> DRIVEWAY -> FRONT LAWN -> BEDROOM 1 -> DRESSING -> BATH 1 -> BEDROOM 2 -> BATH 2 -> DRESSING` |
| **Layout C** | `2` | `rear_court` | `false` | `SIDE PASSAGE -> REAR LAWN -> TV LOUNGE -> STAIRWELL -> KITCHEN -> DRAWING ROOM -> CAR PORCH -> FRONT LAWN -> DRIVEWAY -> FRONT LAWN -> BEDROOM 1 -> DRESSING -> BATH 1 -> REAR COURTYARD LAWN` |

## Backups & Tests
- Backed up `api_server.py`, `generation/gemini_cad_engine.py`, `generation/program_solver.py`, `generation/layout_intent.py` to `_backup_8dec/claude/`.
- Added [tests/test_layout_variants_r21b.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/tests/test_layout_variants_r21b.py) covering:
  - Distinct fingerprints for `variant_index` `0 / 1 / 2` and determinism across repeated runs.
  - `layout_options()` returning 3 distinct valid options offline (`ARCHAI_LLM_OFF=1`, `ARCHAI_USE_SQLITE=1`).
  - Courtyard brief prioritisation (`front_court` at `variant_index=0`).
  - `layout_intent` skipping `_call_llm` for `variant_index > 0`.
  - `/api/generate` & `/api/generate_job` rejecting invalid `variant_index` (`-1`, `3`, `"abc"`, `True`, `9`) with `400`, `/api/layout_options` returning 3 options, and legacy calls without `variant_index` defaulting to `0` (`classic`).
- Ran `python -m pytest -q tests/test_layout_variants_r21b.py tests/test_layout_concepts.py` (server stopped): **8 passed in 284.75s**.
