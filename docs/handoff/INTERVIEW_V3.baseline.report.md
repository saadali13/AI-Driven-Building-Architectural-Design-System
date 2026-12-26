# Interview v3 — Baseline & Final Verification Report

- **Branch:** `feature/interview-v3` (base commit `f1d9242`, original base `1a38cb8`)
- **Temporary baseline worktree (kept on disk for inspection/deletion):** `C:\Users\m\archicraft_base_1a38cb8` (detached HEAD at `1a38cb8`)
- **Mode:** Uncommitted working tree changes (no commit, no push)

---

## 1. Baseline Comparison (All 31 Failed Tests from Full Suite)

Command run on `C:\Users\m\archicraft_base_1a38cb8` (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, `data/rag_index/` copied):
```text
18 failed, 4 passed, 7 skipped, 1 warning in 260.40s (0:04:20)
```

| Test ID | Fails on base (`1a38cb8`) | Fails on current (now) | Notes |
|---|---|---|---|
| `tests/test_authority_switch.py::test_smaller_house_on_bigger_plot_with_own_setback` | **yes** | yes | Pre-existing |
| `tests/test_bylaws_rag.py::test_end_to_end_10_marla_lahore` | **yes** | yes | Pre-existing |
| `tests/test_contractor_prices_v2.py::test_reviewer_can_message_homeowner_from_shared_project` | **yes** | yes | Pre-existing |
| `tests/test_day5_choices.py::test_wide_house_lounge_within_the_beam_limit_and_unbuilt_items_reported` | **yes** | yes | Pre-existing |
| `tests/test_g_series.py::test_g4_door_to_nowhere_suppression` | **yes** | yes | Pre-existing |
| `tests/test_interview_v3.py::test_final_prompt_real_sentences_no_key_value_fragments` | N/A (new file) | **no** | Collected mid-edit in full run; now passes |
| `tests/test_interview_v3.py::test_all_02_architect_notes_present_in_bank` | N/A (new file) | **no** | Collected mid-edit in full run; now passes |
| `tests/test_plan_geometry_engine.py::test_five_rooms_in_five_marla_fits_but_windowless_rooms_are_errors` | **yes** | yes | Pre-existing |
| `tests/test_plan_geometry_engine.py::test_first_floor_portion_brief_is_fulfilled_end_to_end` | **yes** | yes | Pre-existing |
| `tests/test_plan_geometry_engine.py::test_client_can_run_an_edited_script_and_converse` | **yes** | yes | Pre-existing |
| `tests/test_plan_geometry_engine.py::test_prompt_only_generation_reads_everything_from_the_prompt` | **yes** | yes | Pre-existing |
| `tests/test_portion_servant_sizes.py::test_three_upstairs_bedrooms_and_servant_at_back` | **yes** | yes | Pre-existing |
| `tests/test_program_solver.py::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor` | **no** | **no** | **Our regression — fixed** (restored `double kitchen` in `dirty_kitchen`); re-verified green |
| `tests/test_programmes_and_drawing.py::test_regenerate_gives_different_valid_layouts` | **yes** | yes | Pre-existing |
| `tests/test_s_series.py::test_s1_style_recipes_catalog_completeness` | **yes** | yes | Pre-existing |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[hacienda]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[andalusian]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[georgian]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[palladian]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[haveli]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_quality_bar_signature_elements_present[multani_kashi]` | skipped on base | yes | Style render artifact test |
| `tests/test_s_series.py::test_s3_pixel_test_signature_color_regions[industrial_brick]` | skipped on base | yes | Style render artifact test |
| `tests/test_sharing.py::test_share_read_only_and_revoke` | **yes** | yes | Pre-existing |
| `tests/test_store.py::test_daily_quota` | **no** | **no** | Passed isolated on both base & current |
| `tests/test_typology_matrix.py::test_typology_matrix_execution[item0]` | **yes** | yes | Pre-existing |
| `tests/test_typology_matrix.py::test_typology_matrix_execution[item1]` | **yes** | yes | Pre-existing |
| `tests/test_typology_matrix.py::test_typology_matrix_execution[item3]` | **yes** | yes | Pre-existing |
| `tests/test_typology_matrix.py::test_typology_matrix_execution[item5]` | **yes** | yes | Pre-existing |
| `tests/test_typology_matrix.py::test_typology_matrix_execution[item7]` | **yes** | yes | Pre-existing |
| `tests/test_welcome_email.py::test_welcome_email_first_and_second_login` | **no** | **no** | Passed isolated on both base & current (rate-limited in full suite) |
| `tests/test_welcome_email.py::test_welcome_email_ignores_billing_flag` | **no** | **no** | Passed isolated on both base & current (rate-limited in full suite) |

---

## 2. `roof_use` Field-by-Field Diff (`"water tank only, no terrace"`)
```text
=== read_site DIFF ===
(none)

=== parse_brief DIFF ===
  raw_brief: '10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern' -> '10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern, water tank only, no terrace'
```
- **Finding:** Zero parsed roof/room fields changed — only `raw_brief` changed, which caused a solver side effect dropping `L0:drawing`.
- **Action:** Moved `roof_use` back to `architect_note` in `QUESTION_BANK` and removed it from the design paragraph of `build_final_prompt()`. It now appears exclusively under `Notes for the architect (not used by the generator):`.

---

## 3. Polished `build_final_prompt()` — 3 Sample Outputs & Round-Trips
- No per-floor bedroom split unless user gave per-floor counts (`"Include N bedrooms in total."`).
- Separate `"Kitchens: ..."` sentence.
- No doubled brackets; plot size formatted cleanly without `.0` (`"5 marla (25 x 45 ft)"`, `"10 marla (35 x 65 ft)"`, `"1 kanal (50 x 90 ft)"`).

```text
=== Small corner plot ===
Design a 2-storey residential house on a 5 marla (25 x 45 ft) plot, corner plot front + right road, in LDA. Include 3 bedrooms in total. Provide a 1-car porch. Use a Modern Contemporary elevation. Follow LDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- facing: East
- road width: 30 to 40 ft
- privacy: High privacy (screens/frosted glass)
- roof use: Water tank only, no terrace
ROUND-TRIP: width=25.0 length=45.0 storeys=2 beds=3 has_auth=True

=== Joint family + rentable portion ===
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in DHA Lahore. Include 5 bedrooms in total. Kitchens: 2 kitchens (one per floor). Additional spaces: a separate upper-floor entrance. Provide a 2-car porch. Use a Classical Estate elevation. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- separate portions: Rentable upper portion
- elderly person: Yes, needed
- family members: 8+ members
ROUND-TRIP: width=35.0 length=65.0 storeys=2 beds=5 has_auth=True

=== 1 kanal house ===
Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in CDA. Include 5 bedrooms in total. Additional spaces: small study/office, prayer room, 1 servant quarter. Provide a 2-car porch. Use a Modern Contemporary elevation with Premium (A-grade) finishing. Follow CDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- solar panels: Yes, reserve roof space
- lift: Reserve shaft for future
ROUND-TRIP: width=50.0 length=90.0 storeys=2 beds=5 has_auth=True
```

---

## 4. Tests Added & Exact Summary Lines
- Added `test_ai_path_makes_at_most_one_call_per_turn` in `tests/test_interview_v3.py`.
- Updated `test_final_prompt_real_sentences_no_key_value_fragments` to assert no bedroom split, `"Kitchens:"` sentence, `"10 marla (35 x 65 ft)"`, and no `.0`.
- Exact summary lines on current branch:
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py
38 passed in 159.72s (0:02:39)

$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -v tests/test_store.py::test_daily_quota tests/test_welcome_email.py::test_welcome_email_first_and_second_login tests/test_welcome_email.py::test_welcome_email_ignores_billing_flag
============================== 3 passed in 5.26s ==============================
```
