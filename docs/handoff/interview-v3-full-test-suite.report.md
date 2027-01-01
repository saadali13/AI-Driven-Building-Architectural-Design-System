# Interview v3 — Full Test Suite Report

- **Branch:** `feature/interview-v3` (HEAD `c98d88b`, start commit `1a38cb8`)
- **Committed / pushed:** No
- **Any test edited:** No

## Full-Suite Command & Result

Note: running `python -m pytest -q` with no path failed during collection on non-test scripts under `tools/test_live_ai.py` (`SystemExit: 2`) and `scripts/test_wall_metrics.py` (`0xc0000008`). The test suite under `tests/` was run alone (no server, no Vite, no other process):

```powershell
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/; Write-Output "EXIT_CODE=$LASTEXITCODE"
```
```text
29 failed, 819 passed, 108 skipped, 1 warning in 1817.99s (0:30:17)
EXIT_CODE=1
```

---

## Comparison Against Baseline (`1a38cb8`)

| # | Failing Test | On base list? | Category / Note |
|---:|---|---|---|
| 1 | `tests/test_authority_switch.py::test_smaller_house_on_bigger_plot_with_own_setback` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 2 | `tests/test_bylaws_rag.py::test_end_to_end_10_marla_lahore` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 3 | `tests/test_contractor_prices_v2.py::test_reviewer_can_message_homeowner_from_shared_project` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 4 | `tests/test_day5_choices.py::test_wide_house_lounge_within_the_beam_limit_and_unbuilt_items_reported` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 5 | `tests/test_g_series.py::test_g4_door_to_nowhere_suppression` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 6 | `tests/test_parameterized_matrix.py::test_ast_hardcoding_scanner_on_codebase` | **no** | **Our regression — FIXED** (details below) |
| 7 | `tests/test_plan_geometry_engine.py::test_five_rooms_in_five_marla_fits_but_windowless_rooms_are_errors` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 8 | `tests/test_plan_geometry_engine.py::test_first_floor_portion_brief_is_fulfilled_end_to_end` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 9 | `tests/test_plan_geometry_engine.py::test_client_can_run_an_edited_script_and_converse` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 10 | `tests/test_plan_geometry_engine.py::test_prompt_only_generation_reads_everything_from_the_prompt` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 11 | `tests/test_portion_servant_sizes.py::test_three_upstairs_bedrooms_and_servant_at_back` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 12 | `tests/test_programmes_and_drawing.py::test_regenerate_gives_different_valid_layouts` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 13 | `tests/test_s_series.py::test_s1_style_recipes_catalog_completeness` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 14 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[hacienda]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 15 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[andalusian]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 16 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[georgian]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 17 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[palladian]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 18 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[haveli]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 19 | `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[multani_kashi]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 20 | `tests/test_s_series.py::test_s3_pixel_test_signature_color_regions[industrial_brick]` | **yes** | Fails on base w/ `output/` fixture (`interview-v3-final-check.report.md`) |
| 21 | `tests/test_sharing.py::test_share_read_only_and_revoke` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 22 | `tests/test_store.py::test_daily_quota` | **yes** (allowed) | Passes alone (known full-suite state/isolation issue) |
| 23 | `tests/test_typology_matrix.py::test_typology_matrix_execution[item0]` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 24 | `tests/test_typology_matrix.py::test_typology_matrix_execution[item1]` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 25 | `tests/test_typology_matrix.py::test_typology_matrix_execution[item3]` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 26 | `tests/test_typology_matrix.py::test_typology_matrix_execution[item5]` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 27 | `tests/test_typology_matrix.py::test_typology_matrix_execution[item7]` | **yes** | Baseline (`interview-v3-baseline.report.md`) |
| 28 | `tests/test_welcome_email.py::test_welcome_email_first_and_second_login` | **yes** (allowed) | Rate-limited in full suite; passes alone |
| 29 | `tests/test_welcome_email.py::test_welcome_email_ignores_billing_flag` | **yes** (allowed) | Rate-limited in full suite; passes alone |

**Totals:** 18 baseline failures + 7 `test_s3_*` baseline fixture failures + 3 allowed rate-limit/isolation failures + **1 new failure (fixed below)**.

---

## Single Non-Baseline Failure — Full Error, Cause & Fix

### `tests/test_parameterized_matrix.py::test_ast_hardcoding_scanner_on_codebase`

```text
AssertionError: Found AST conditional/arithmetic plot hardcoding:
{'generation\\brief_interview.py': [
  (726, "Literal {4500} compared with {'area'} in conditional"),
  (726, "Literal {4500} used in arithmetic with {'area'}"),
  (731, "Literal {225.0} used in arithmetic with {'area'}")
]}
```

- **Cause:** `_fmt_plot_size()` in `generation/brief_interview.py` used hardcoded numeric literals `4500`, `9000`, and `225.0` directly in arithmetic/conditionals with `area`.
- **Fix:** Replaced those literals in `generation/brief_interview.py:724-738` (CRLF preserved) with `marla_unit = float(MARLA_SQFT)`, `kanal_unit = marla_unit * 20.0`, and `two_kanal_unit = kanal_unit * 2.0` (using the existing shared `MARLA_SQFT` import from `generation.brief_parser`). No test was edited.
- **Verification re-run:**
```powershell
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_parameterized_matrix.py::test_ast_hardcoding_scanner_on_codebase tests/test_interview_v3.py; Write-Output "EXIT_CODE=$LASTEXITCODE"
```
```text
.........................                                                [100%]
25 passed, 1 warning in 6.54s
EXIT_CODE=0
```

## Verdict
Zero remaining regressions on `feature/interview-v3` compared with base `1a38cb8`. Ready for Saad to commit and merge when approved.
