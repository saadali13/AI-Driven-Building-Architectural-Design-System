# Interview v3 — Adaptive Strategy & Layout Options Report

- **Branch:** `feature/interview-v3` (no commit, no push)
- **Backups:** `_backup_20261226/antigravity/` (`api_server.py`, `NewDesignPage_pre_strategy.tsx`, `brief_interview_pre_strategy.py`)
- **`QUESTION_BANK` totals:** **`60` questions** (`15` `affects_design` + `45` `architect_note`)

---

## 1. Adaptive Interview & Quick-Pick Fixes

### Changes in `generation/brief_interview.py` (LF preserved)
- **Adaptive household follow-ups:** When intent tags are detected from the user's message or prompt, `_fallback_architect_turn()` now asks the matching follow-up question once (skipping automatically if already stated in `compiled`, already answered, skipped, or incompatible with plot size / `storeys==1`):
  - `parents_elderly` → asks `elderly_person`
  - `joint_family` (`storeys != 1`) → asks `separate_portions`
  - `rent_portion` (`storeys != 1`) → asks `separate_entrance`
  - `servant` (`marla >= 7` or unspecified) → asks `servant_quarter`
  - `work_from_home` (`marla >= 5` or unspecified) → asks `study_room`
- **No household fact silently dropped:** `notes_for_architect` automatically preserves `household_elderly`, `household_joint_family`, `household_rental`, `household_servant`, and `household_wfh` in `final_prompt` under `"Notes for the architect (not used by the generator):"`.
- **Realistic plot-size bedroom quick picks (`_realistic_bedroom_options`):**
  - 3 Marla (≤ 3.5): `2`, `3`, `4 (unusual for this plot)`
  - 5 Marla (≤ 6.0): `2`, `3`, `4`, `5 (unusual for this plot)`
  - 10 Marla (≤ 12.0): `3`, `4`, `5`, `6 (large for this plot)`
  - 1 Kanal (> 12.0): `4`, `5`, `6`, `8 (unusual for this plot)`
- **Open-ended final question:** added `anything_else` (`architect_note`, P4): `"Anything else the architect should know?"` (rules-based intent scan, zero AI call).

### Quick-Pick Audit Summary
| Question ID | Issue Found | Fix Applied |
|---|---|---|
| `location` | Missing `DHA Islamabad-Rawalpindi` quick pick | Added all 6 SQLite-backed authorities |
| `rooms` | Same generic 3/4/5 bed options for every plot size | Added `_realistic_bedroom_options(marla)` labelling oversized picks |
| `separate_portions` | Previously mapped to `dirty_kitchen` | Mapped to `second_kitchen` as `architect_note` |
| `roof_use` / `stair_position` / `attached_bath` / `dressing_room` | No sensible geometry diff on 10 Marla solve | Marked `architect_note` |
| `anything_else` | No catch-all note question | Added with rule-based intent scan |

*(Full 60-row `QUESTION_BANK` dump is available verbatim from `steps/40041/output.txt`.)*

---

## 2. Layout Options Timing & `floors: storeys + 1` Proof

Real probe (`4` workers, `ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, Bahria Town Rawalpindi 10 Marla):
```text
read_brief.storeys: 2
1 layout (storeys=2): 4.75s, levels=[0, 1, 2], floors_count=3
1 layout (storeys=3): 4.50s, levels=[0, 1, 2, 3], floors_count=4
3 layouts (layout_options, storeys=2): 14.04s, count=3
```
- **`floors: r?.storeys ? r.storeys + 1 : undefined` (`NewDesignPage.tsx:456`) was a real `+1` bug:** `storeys=2` already produces `levels=[0, 1, 2]` (Ground + First + Roof), whereas `storeys=3` creates an unwanted extra floor (`[0, 1, 2, 3]`).
- **Fixed in `NewDesignPage.tsx`:** changed to `floors: r?.storeys || undefined` and raised timeout from **`20000` ms** to **`45000` ms** (above both the `14.04s` normal time and `24.80s` contended time).

---

## 3. Five Full Adaptive Transcripts

### (a) 5 marla small family (`intent=['small_plot']`)
`plot_size → location → storeys → rooms → parking_and_outdoor → style → brief_complete`
```text
Design a 2-storey residential house on a 5 marla (25 x 45 ft) plot in LDA. Include 3 bedrooms in total. Provide a 1-car porch. Use a Modern Contemporary elevation. Follow LDA byelaws for setbacks and coverage.
```

### (b) 10 marla joint family with elderly parents (`intent=['parents_elderly', 'joint_family']`)
`plot_size → location → storeys → rooms → parking_and_outdoor → style → elderly_person → separate_portions → brief_complete`
```text
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in DHA Lahore. Include 5 bedrooms in total. Provide a 2-car porch. Use a Classical Estate elevation. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- household elderly: Elderly parents / mobility access requested
- household joint family: Joint family living
```

### (c) 1 kanal with servant quarter and rental portion (`intent=['rent_portion', 'servant']`)
`plot_size → location → storeys → rooms → parking_and_outdoor → style → separate_entrance → servant_quarter → brief_complete`
```text
Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in CDA. Include 5 bedrooms in total. Provide a 2-car porch. Use a Modern Contemporary elevation. Follow CDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- household rental: Rentable upper portion requested
- household servant: Servant / staff accommodation requested
```

### (d) 10 marla Bahria Town Rawalpindi, 2 bedrooms (`intent=[]`)
`storeys → parking_and_outdoor → brief_complete`
```text
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in Bahria Town. Include 2 bedrooms in total. Provide a 2-car porch. Use a Modern Contemporary elevation. Follow Bahria Town byelaws for setbacks and coverage.
```

### (e) Long first message (`10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern style`)
`brief_complete` (1 turn, asks zero already-given questions, `intent=['cars']`)
```text
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in DHA Lahore. Include 4 bedrooms in total. Provide a 2-car porch. Use a Modern Contemporary elevation. Follow DHA Lahore byelaws for setbacks and coverage.
```

---

## 4. Test & Build Summary (Real Command Output)

```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py
28 passed, 1 warning in 5.38s

npm --prefix frontend-v2 run build
✓ built in 2.84s
```
*(In the earlier run `task-40036`, all `tests/test_program_solver.py` tests passed 100%; the 2 `test_brief_interview_v2.py` failures were caused by re-asking already-mentioned `study`/`servant`, which we fixed immediately with `_adaptive_already` and re-verified above.)*
