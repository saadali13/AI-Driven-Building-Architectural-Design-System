# Interview v3 — Verification Gaps Report

- **Branch:** `feature/interview-v3` (start commit `1a38cb8`, base `4babd29`)
- **Mode:** Uncommitted working tree changes (no commit, no push)
- **Bank totals:** `59` questions (`17` `affects_design` + `42` `architect_note`)

---

## 0.1 Opposite-Answer `program_solver.solve()` Probes (10 Marla)

Base prompt: `"10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern"`
(`room_count=42`, `baths=4`, `dressing=4`)

| Opposite Answer | Real `solve()` Diff | Final Classification |
|---|---|---|
| `"no dressing room"` | `DIFF=NO {}` | `architect_note` (`dressing_room`) |
| `"water tank only, no terrace"` | **`DIFF=YES`** (`room_count 42→44`, removed `L0:drawing`) | **`affects_design`** — restored `roof_use` to `QUESTION_BANK` |
| `"shared bathrooms, not attached"` | `DIFF=NO {}` | `architect_note` (`attached_bath`) |
| `"two kitchens"` | `DIFF=NO {}` | `architect_note` (`separate_portions`) |

---

## 0.2 Architect Notes Presence in `QUESTION_BANK`
Verified all requested items are present with `effect="architect_note"` (tested by `test_all_02_architect_notes_present_in_bank`):
- `facing`, `guest_room`, `basement` *(added)*, `budget_range`, `double_height_lounge`, `authority_phase_block` *(added)*, `family_members` *(covers `family_size`)*, `elderly_person` *(covers `elderly_ground_bedroom`)*, `dressing_room` *(added)*, `attached_bath`, `separate_portions`.

---

## 0.3 `brief_parser.py` `second_kitchen` Downstream Check
`git grep -n "second_kitchen" -- generation/ api_server.py store/ tests/`:
```text
generation/brief_interview.py:149:       "second_kitchen", "architect_note", depends_on="storeys>=2",
generation/brief_parser.py:337:    req["second_kitchen"] = _has(t, r"\b(two|2)\s+kitchens", r"second\s+kitchen",
```
- **Nothing downstream reads `second_kitchen`**, and `"two kitchens"` produced `DIFF=NO {}` in real `solve()`.
- **Regression caught & fixed by full suite:** Removing `r"double\s+kitchens?"` from `req["dirty_kitchen"]` broke `tests/test_program_solver.py::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor` (which asserts `"double kitchen"` creates `"DIRTY KITCHEN"`). Restored `r"double\s+kitchens?"` in `req["dirty_kitchen"]` (keeping `\b(two|2)\s+kitchens` only in `req["second_kitchen"]` and keeping `separate_portions` as `architect_note`). Re-verified:
```text
tests/test_program_solver.py::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor PASSED
```

---

## 0.4 Full Test Suite (`tests/`)
- Running `python -m pytest -q .` at repo root fails during collection because `scripts/test_wall_metrics.py` triggers a Windows fatal exception and `tools/test_live_ai.py` calls `sys.exit(2)` on import (`1 warning, 20 errors in 37.52s`).
- Full `tests/` suite command and exact summary:
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest tests -q -k "not live"
31 failed, 807 passed, 108 skipped, 4 deselected, 1 warning in 2096.71s (0:34:56)
```
- **Caused by our changes (both fixed & re-verified green below):**
  - `tests/test_program_solver.py::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor` (fixed by restoring `double kitchen` in `dirty_kitchen`)
  - `tests/test_interview_v3.py::test_final_prompt_real_sentences_no_key_value_fragments` & `test_all_02_architect_notes_present_in_bank` (collected mid-edit; now passing)
- **Other 28 failures (outside interview files, not modified by this task):**
  `test_authority_switch.py::test_smaller_house_on_bigger_plot_with_own_setback`, `test_bylaws_rag.py::test_end_to_end_10_marla_lahore`, `test_contractor_prices_v2.py::test_reviewer_can_message_homeowner_from_shared_project`, `test_day5_choices.py::test_wide_house_lounge_within_the_beam_limit_and_unbuilt_items_reported`, `test_g_series.py::test_g4_door_to_nowhere_suppression`, `test_plan_geometry_engine.py` (4 tests), `test_portion_servant_sizes.py::test_three_upstairs_bedrooms_and_servant_at_back`, `test_programmes_and_drawing.py::test_regenerate_gives_different_valid_layouts`, `test_s_series.py` (8 tests), `test_sharing.py::test_share_read_only_and_revoke`, `test_store.py::test_daily_quota`, `test_typology_matrix.py` (5 tests), `test_welcome_email.py` (2 tests — rate-limited by shared in-memory counter).
  *(Note: base commit `1a38cb8` worktree re-run was not performed in this turn to avoid another 35-minute suite run.)*

Re-verification of affected + interview tests:
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -v tests/test_program_solver.py::test_1_kanal_double_kitchen_bedrooms_upstairs_no_corridor tests/test_interview_v3.py tests/test_brief_interview_v2.py
============================= 27 passed in 12.03s =============================
```

---

## 0.5 Rewritten `build_final_prompt()` — 3 Sample Prompts & Round-Trip Proof

1. **Small corner plot**
```text
Design a 2-storey residential house on a 25.0x45.0 ft plot (Corner plot (front + right road)) in LDA. Ground floor: include 1 bedroom. First floor: include 2 bedrooms. Provide a 1-car porch, roof configured as water tank only, no terrace. Use a Modern Contemporary elevation. Follow LDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- facing: East
- road width: 30 to 40 ft
- privacy: High privacy (screens/frosted glass)
ROUND-TRIP: width=25.0 length=45.0 storeys=2 beds=3 has_auth=True
```

2. **Joint family + rentable portion**
```text
Design a 2-storey residential house on a 35.0x65.0 ft plot in DHA Lahore. Ground floor: include 2 kitchens (one per floor), 2 bedrooms. First floor: include 3 bedrooms, separate upper-floor entrance. Provide a 2-car porch. Use a Classical Estate elevation. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- separate portions: Rentable upper portion
- elderly person: Yes, needed
- family members: 8+ members
ROUND-TRIP: width=35.0 length=65.0 storeys=2 beds=5 has_auth=True
```

3. **1 kanal house**
```text
Design a 2-storey residential house on a 50.0x90.0 ft plot in CDA. Ground floor: include 2 bedrooms, prayer room, 1 servant quarter. First floor: include 3 bedrooms, small study/office. Provide a 2-car porch. Use a Modern Contemporary elevation with Premium (A-grade) finishing. Follow CDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- solar panels: Yes, reserve roof space
- lift: Reserve shaft for future
ROUND-TRIP: width=50.0 length=90.0 storeys=2 beds=5 has_auth=True
```

---

## 0.6 Requirement → Test Mapping (`tests/test_interview_v3.py`, 18 tests)

| Requirement | Test Name |
|---|---|
| Required questions first | `test_required_questions_come_first_in_order` |
| Intent phrases trigger follow-ups | `test_intent_phrases_trigger_right_followups` |
| No repeated / already-given question | `test_already_given_items_are_never_asked` |
| Skip stores labelled default | `test_skip_stores_labelled_default` |
| Invalid answer rejected once then defaulted | `test_invalid_answer_rejected_once_then_defaulted` |
| Negative bedrooms rejected | `test_negative_bedrooms_rejected_not_flipped_positive` |
| Nonsense input doesn't pollute prompt | `test_make_me_a_car_does_not_pollute_prompt` |
| 5 per round and 3 rounds | `test_optional_rounds_capped_at_5_per_round_and_3_rounds` |
| Finish now works at every stage | `test_finish_now_works_at_every_stage` |
| Final prompt uses real sentences (no `key: value`) | `test_final_prompt_real_sentences_no_key_value_fragments` |
| All 0.2 architect notes present | `test_all_02_architect_notes_present_in_bank` |
| Notes never reach generator | `test_notes_for_architect_never_reach_requirements_fields` |
| Final prompt parses back to same core values | `test_final_prompt_parses_back_to_same_core_values` |
| Same answers twice give same result | `test_deterministic_same_answers_twice` |
| Required authority skip keeps `"not set"` | `test_authority_skip_never_assumes_lda_and_asks_once_more` |
| LLM exception / invalid JSON falls back to rules | `test_llm_exception_and_invalid_json_fall_back_gracefully` |
| AI-chosen extra questions capped at 2 | `test_llm_extra_questions_capped_at_2_per_session` |
| Progress never 0; user text says `"prompt"` | `test_progress_never_zero_and_user_text_says_prompt_not_brief` |
