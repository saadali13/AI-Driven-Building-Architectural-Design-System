# Task R21d Report — Structural Layout Variety & 70% Adjacency Similarity Filter

## What Changed
1. **Structural Variant Profiles** ([generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Backed up `generation/program_solver.py` to `_backup_8dec/claude/program_solver.py`.
   - Added `_STRUCTURAL_VARIANT_PROFILES`, `_structural_prefer_for_variant(...)`, and `_prefer_mismatch(...)` so `variant_index` `0 / 1 / 2` vary structural layout choices (`stair_side`, `porch_side`, `airwell` / OTS light-well, `band_bias`, `passage_side`) in addition to concept (`classic`, `front_court`, `rear_court`, `twin_court`), and carry those overrides into `classic` fallbacks when a courtyard does not fit.
   - Updated `solve(...)` candidate sorting to honour structural `prefer` (`stair_side`, `porch_side`, `airwell`) ahead of tie-breaking quality scores while preserving full bylaw and validator checks (`status == "PASS"`).
2. **Ground-Floor Room Adjacency Similarity Filter** ([generation/program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py)):
   - Added `_gf_room_adjacencies(lay)` and `_gf_adjacency_similarity(lay_a, lay_b)` measuring the fraction of ground-floor rooms whose adjacent-room sets match identically between two layouts.
   - Updated `layout_options(...)` to reject any candidate whose ground-floor room adjacency matches an already-accepted option in `> 70%` (`max_similarity=0.70`) of rooms. When fewer than 3 structurally distinct valid layouts exist (e.g., 5 Marla `25x45`), `layout_options` returns fewer options without padding and includes a clear `note` explaining why.
3. **Tests** ([tests/test_layout_variety_r21d.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/tests/test_layout_variety_r21d.py)):
   - Verified 6 briefs offline (`ARCHAI_LLM_OFF=1`, `ARCHAI_USE_SQLITE=1`): every returned option passes `validation.status == "PASS"`, every pairwise similarity is `<= 70%`, and strict `max_similarity=0.05` returns 1 option with `note` (no padding).

## Pairwise Ground-Floor Adjacency Similarity Table (Offline Test Output)
| Brief | Options | Pairwise Similarity | Structural Positions (`stair_x`, `kitchen_x`, `porch_x` in ft) |
|---|---|---|---|
| **5 marla** (`25x45`, 2 bed) | **2** (`note` included) | A vs B: **50.0%** | A (`classic`): `21.2, 3.2, 9.0` · B (`front_court`): `21.2, 3.2, 8.0` |
| **7 marla** (`30x55`, 3 bed) | **3** | A vs B: **50.0%** · A vs C: **30.8%** · B vs C: **13.3%** | A (`classic`): `26.2, 4.5, 8.9` · B (`front_court`): `26.2, 4.5, 13.6` · C (`rear_court`): `3.8, 25.5, 21.1` |
| **10 marla** (`35x65`, 4 bed) | **3** | A vs B: **6.2%** · A vs C: **13.3%** · B vs C: **11.8%** | A (`classic`): `3.8, 26.5, 22.1` · B (`front_court`): `31.2, 8.5, 29.5` · C (`rear_court`): `3.8, 26.5, 6.5` |
| **1 kanal** (`50x90`, 5 bed) | **3** | A vs B: **23.8%** · A vs C: **21.1%** · B vs C: **9.1%** | A (`classic`): `41.2, 10.0, 27.0` · B (`front_court`): `41.2, 10.0, 11.8` · C (`rear_court`): `8.8, 40.0, 26.6` |
| **corner plot** (`35x65`, 3 bed) | **3** | A vs B: **35.7%** · A vs C: **28.6%** · B vs C: **26.7%** | A (`classic`): `8.8, 26.8, 22.4` · B (`classic`): `26.2, 8.2, 10.1` · C (`rear_court`): `8.8, 26.8, 22.4` |
| **north-facing** (`35x65`, 4 bed) | **3** | A vs B: **6.2%** · A vs C: **13.3%** · B vs C: **11.8%** | A (`classic`): `3.8, 26.5, 22.1` · B (`front_court`): `31.2, 8.5, 29.5` · C (`rear_court`): `3.8, 26.5, 6.5` |

## Test Command & Note
- Command: `$env:ARCHAI_LLM_OFF='1'; $env:ARCHAI_USE_SQLITE='1'; python -m pytest -s tests/test_layout_variety_r21d.py`
- Both tests passed (`..`); `pytest_sessionfinish` in `tests/conftest.py` flagged an external write to `output/gemini_calls_archi_38x70_modern_con_2ffb08.jsonl` (from an already-running process on port 8000 outside this task).
