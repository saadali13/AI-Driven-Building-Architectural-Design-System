# Interview v3 — Strategy 4 Report

- **Branch:** `feature/interview-v3` (start commit `1a38cb8`, current HEAD `c98d88b`)
- **Committed / pushed:** No (uncommitted working tree changes as requested)
- **Backups:** `_backup_20261226/antigravity/`

## Checklist Table (Items 1, 2, 5, 6, 7)

| Item | Status | Proof (real output or `file:line`) |
|---|---|---|
| **1. Flow order** | DONE | `generation/brief_interview.py:918-996` orders: `plot_size` -> `location` -> `storeys` -> `rooms` -> `kitchen_type` -> `family_members` -> `small_children` -> intent follow-ups (`elderly_person`, `separate_portions`) -> `parking_and_outdoor` -> services (`servant_quarter`, `study_room`) -> `style`. Case (b) real HTTP order: `kitchen_type -> family_members -> small_children -> elderly_person -> separate_portions -> parking_and_outdoor -> style`. |
| **2. `kitchen_type` in core** | DONE | `generation/brief_interview.py:931-939` asks `kitchen_type` right after `rooms` unless already stated in the prompt/answers/skipped. Confirmed in both HTTP transcripts (turn 1). |
| **5. Merges & society gating** | DONE | `wfh` merged into `study_room`; `separate_entrance` merged into `separate_portions` (removed lingering refs in `generation/brief_interview.py`); `roof_tank` merged into `underground_tank` (water storage); `authority_phase_block` gated on `\b(dha|bahria)\b` (`generation/brief_interview.py:658`). Updated `docs/handoff/INTERVIEW_V3.question_bank.md` (57 questions). |
| **6. Full HTTP transcripts & parity test** | PARTIAL (see note) | Full non-truncated HTTP transcripts for (b) and (c) run via `api_server.ArchitecturalRequestHandler` on temp SQLite DB (`ProxyHandler({})`). Parity test `tests/test_interview_v3.py::test_http_and_direct_interview_share_same_question_ids` extended to compare full question ID sequences for (b) and (c) across direct and wrapped paths — **PASS**. **Honest note on (c):** because the prompt text itself explicitly contains `"with servant quarter and rentable upper portion"`, `_adaptive_already` skips re-asking `servant_quarter` and `separate_portions` (avoiding duplicate questions). Both facts are still preserved in `notes_for_architect` and the final prompt. |
| **7. UI layouts** | DONE | Initial call requests `max_options: 1` (`NewDesignPage.tsx:468`), no `"best"`/`"auto"` wording. `LayoutOptionsPicker.tsx:5-10` renders plain labels (`Classic`, `Front courtyard`, `Rear courtyard`, `Twin courtyard`). `NewDesignPage.tsx:450-505` and `1600-1655` / `1845-1885` send `exclude_concepts` on **Show more layout concepts**, **Refine**, and **New variant**, never repeat a type, display `"All 4 layout concepts have been shown (Classic, Front courtyard, Rear courtyard, Twin courtyard)."` when exhausted, and **Retry** clears `layoutOptionsPromptRef.current = ''` and re-sends. |

---

## Item 6 — Full HTTP Transcripts (`POST /api/brief/interview`)

Environment: `ARCHAI_USE_SQLITE=1`, temp SQLite DB, `ARCHAI_LLM_OFF=1`, `ARCHAI_REQUIRE_AUTH=0`, `urllib.request.ProxyHandler({})`.
Note: `generation/gemini_cad_engine.py:3622` (`interview_brief`) does not check `ARCHAI_LLM_OFF=1`, so sandbox outbound calls returned `403` and cleanly fell back to the rule engine with zero Gemini credits spent.

### Case (b): 10 marla joint family with elderly parents

Question order: `kitchen_type -> family_members -> small_children -> elderly_person -> separate_portions -> parking_and_outdoor -> style`

- **Turn 1** (`HTTP 200`): `{"prompt":"10 marla 35x65 Bahria Town Rawalpindi 2 storeys 4 bedrooms joint family with elderly parents","history":[],"answers":{...},"round":1}`
  - Response: `id=kitchen_type_1`, `topic=kitchen_type`, text=`"How many kitchens and what kitchen layout do you prefer?"`, options=`["1 closed kitchen", "1 open kitchen", "Closed + dirty kitchen", "Kitchen with pantry", "2 kitchens (one per floor)"]`
- **Turn 2** (`HTTP 200`): user answered `"Closed + dirty kitchen"`
  - Response: `id=family_members_2`, `topic=family_members`, text=`"How many family members will live in the house (and rough ages)?"`, options=`["2 to 4 members", "5 to 7 members", "8+ members"]`
- **Turn 3** (`HTTP 200`): user answered `"5 to 7 members"`
  - Response: `id=small_children_3`, `topic=small_children`, text=`"Are there small children who need safe stairs and balcony railings?"`, options=`["Yes", "No"]`
- **Turn 4** (`HTTP 200`): user answered `"Yes"`
  - Response: `id=elderly_person_4`, `topic=elderly_person`, text=`"Will elderly family members need a step-free ground-floor bedroom?"`, options=`["Yes, needed", "Not needed"]`
- **Turn 5** (`HTTP 200`): user answered `"Yes, needed"`
  - Response: `id=separate_portions_5`, `topic=separate_portions`, text=`"Should the upper floor be a separate rentable portion (with separate entrance and kitchen) or one family home?"`, options=`["One family home", "Rentable upper portion (separate entrance & kitchen)", "Joint family (two kitchens)"]`
- **Turn 6** (`HTTP 200`): user answered `"Joint family (two kitchens)"`
  - Response: `id=parking_and_outdoor_6`, `topic=parking_and_outdoor`, text=`"What car parking and outdoor spaces would you like?"`, options=`["1-car porch, small lawn", "2-car porch, lawn & rooftop terrace", "No car porch"]`
- **Turn 7** (`HTTP 200`): user answered `"2-car porch, lawn & rooftop terrace"`
  - Response: `id=style_7`, `topic=style`, text=`"Which architectural style do you prefer for the elevation?"`, options=`["Modern Contemporary", "Minimalist", "Spanish Villa", "Traditional Pakistani", "No preference"]`
- **Turn 8** (`HTTP 200`): user answered `"Modern Contemporary"`
  - Response: `topic=brief_complete`, `interview_complete=true`, text=`"Thanks, I have everything I need. Review your prompt below and press Prepare Design Prompt."`

Final prompt:
```text
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in Bahria Town Rawalpindi. Include 4 bedrooms in total. Kitchens: Closed + dirty kitchen. Use a Modern Contemporary elevation. Follow Bahria Town Rawalpindi byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- family members: 5 to 7 members
- small children: Yes
- elderly person: Yes, needed
- separate portions: Joint family (two kitchens)
- household elderly: Elderly parents / mobility access requested
- household joint family: Joint family living
```

### Case (c): 1 kanal with servant quarter and rental portion

Question order: `kitchen_type -> family_members -> small_children -> parking_and_outdoor -> style`

- **Turn 1** (`HTTP 200`): `{"prompt":"1 kanal 50x90 DHA Lahore 2 storeys 5 bedrooms with servant quarter and rentable upper portion","history":[],"answers":{...},"round":1}`
  - Response: `id=kitchen_type_1`, `topic=kitchen_type`, text=`"How many kitchens and what kitchen layout do you prefer?"`, options=`["1 closed kitchen", "1 open kitchen", "Closed + dirty kitchen", "Kitchen with pantry", "2 kitchens (one per floor)"]`
- **Turn 2** (`HTTP 200`): user answered `"2 kitchens (one per floor)"`
  - Response: `id=family_members_2`, `topic=family_members`, text=`"How many family members will live in the house (and rough ages)?"`, options=`["2 to 4 members", "5 to 7 members", "8+ members"]`
- **Turn 3** (`HTTP 200`): user answered `"5 to 7 members"`
  - Response: `id=small_children_3`, `topic=small_children`, text=`"Are there small children who need safe stairs and balcony railings?"`, options=`["Yes", "No"]`
- **Turn 4** (`HTTP 200`): user answered `"No"`
  - Response: `id=parking_and_outdoor_4`, `topic=parking_and_outdoor`, text=`"What car parking and outdoor spaces would you like?"`, options=`["1-car porch, small lawn", "2-car porch, lawn & rooftop terrace", "No car porch"]`
- **Turn 5** (`HTTP 200`): user answered `"2-car porch, lawn & rooftop terrace"`
  - Response: `id=style_5`, `topic=style`, text=`"Which architectural style do you prefer for the elevation?"`, options=`["Modern Contemporary", "Minimalist", "Spanish Villa", "Traditional Pakistani", "No preference"]`
- **Turn 6** (`HTTP 200`): user answered `"Modern Contemporary"`
  - Response: `topic=brief_complete`, `interview_complete=true`

Final prompt:
```text
Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in DHA Lahore. Include 5 bedrooms in total. Kitchens: 2 kitchens (one per floor). Use a Modern Contemporary elevation. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- family members: 5 to 7 members
- small children: No
- household rental: Rentable upper portion requested
- household servant: Servant / staff accommodation requested
```

Full turn-by-turn JSON (including every request `history` array) is saved at `C:\Users\m\.gemini\antigravity\brain\dab466b2-5e56-41ad-a0fc-9d8f4eaf06c0\scratch\strategy4_http_transcripts.json`.

---

## Item 7 — UI Layout Options Payloads & Label Lines

Label mapping (`frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx:5-10`):
- `classic: 'Classic'`
- `front_court: 'Front courtyard'`
- `rear_court: 'Rear courtyard'`
- `twin_court: 'Twin courtyard'`

Exact JSON payloads sent by `NewDesignPage.tsx`:
- **First call** (review/result load):
  ```json
  { "prompt": "...", "plot_width": 35, "plot_length": 65, "floors": 2, "authority": "BAHRIA_RWP_ISB", "style": "Modern Contemporary", "max_options": 1 }
  ```
- **Show more / Refine / New variant**:
  ```json
  { "prompt": "...", "plot_width": 35, "plot_length": 65, "floors": 2, "authority": "BAHRIA_RWP_ISB", "style": "Modern Contemporary", "max_options": 3, "exclude_concepts": ["classic"] }
  ```
- **Retry**: clears `layoutOptionsPromptRef.current = ''` and re-sends `fetchLayoutOptionsForPrompt(...)`.

---

## Tests & Frontend Build

Command run alone (no server, no Vite, no other process):
```powershell
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py; Write-Output "EXIT_CODE=$LASTEXITCODE"
```
Result:
```text
7 failed, 34 passed, 1 warning in 95.55s (0:01:35)
EXIT_CODE=1
```
Failures (zero `TEST ISOLATION VIOLATION`):
- `tests/test_interview_v3.py::test_skip_stores_labelled_default` — prompt does not include `kitchen_type`, `family_members`, or `small_children` in `skipped`, so new core order rightly returns `interview_complete=False`.
- 6 unchanged `tests/test_brief_interview_v2.py` tests (`test_interview_roman_urdu_multi_turn_completes_without_loop`, `test_interview_all_at_once_completes_immediately`, `test_interview_skip_run_counts_progress_to_6_of_6`, `test_interview_negation_english_and_roman_urdu`, `test_interview_ek_kanal_das_marla_aadha_kanal_and_no_false_completion`, `test_interview_correction_cleanup_and_gibberish_skipped`) — **not edited** per ground rules; they assume only the legacy 6 topics are asked before completion, whereas strategy4 intentionally asks `kitchen_type`, `family_members`, and `small_children` before `interview_complete=True`.
- `tests/test_program_solver.py`: all tests passed.

Frontend build:
```powershell
npm --prefix frontend-v2 run build
```
Result: `Command exited with code 0` (`✓ 3601 modules transformed`, `✓ built in 2.65s`).

## Line Endings Verification
- `generation/brief_interview.py`: CRLF
- `generation/gemini_cad_engine.py`: CRLF
- `api_server.py`: CRLF
- `frontend-v2/src/services/apiService.ts`: CRLF
- `frontend-v2/src/features/homeowner/NewDesignPage.tsx`: CRLF
- `frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx`: LF
- `tests/test_interview_v3.py`: LF

## Known Gaps / Decisions Needed
1. `tests/test_brief_interview_v2.py` (6 tests) and `test_interview_v3.py::test_skip_stores_labelled_default` expect the legacy 6-topic completion rule. Confirm whether `kitchen_type`/`family_members`/`small_children` should stay required before `interview_complete=True` (and update v2/v3 skip tests) or remain optional rounds only.
2. `generation/gemini_cad_engine.py:interview_brief()` does not check `ARCHAI_LLM_OFF=1` before attempting Gemini (safe fallback on error, but should respect `ARCHAI_LLM_OFF=1` offline).
3. In Case (c), `"with servant quarter and rentable upper portion"` in the initial prompt triggered `_adaptive_already` so `servant_quarter` and `separate_portions` were not re-asked; confirm if you want them re-asked for details (e.g. rooftop vs ground servant quarter, separate entrance/kitchen) even when mentioned in the opening sentence.
