# Interview v3 — Strategy 2 Report

- **Branch:** `feature/interview-v3` (no commit, no push)
- **Question Bank File:** [`docs/handoff/INTERVIEW_V3.question_bank.md`](INTERVIEW_V3.question_bank.md) (all `60` questions with audit column)

---

## 1. Fixes Completed
- **Kitchens sentence:** `build_final_prompt()` now always includes a `Kitchens:` sentence (`"Kitchens: 1 (default, skipped)."` when omitted/skipped).
- **Household phase for everyone:** `_select_optional_questions()` prioritizes `family_members` and `small_children` first in optional rounds even when no intent keyword is detected.
- **Full authority names preserved:** `_AUTH_RE` and `raw_text` source in `_extract_requirements_fields()` preserve full `"Bahria Town Rawalpindi"` / `"CDA Islamabad"` instead of shortening to `"Bahria Town"`. Plain `"Bahria Town"` without city asks `location` and keeps `authority=None`.
  - Added `tests/test_interview_v3.py::test_bahria_rawalpindi_not_shortened_and_roundtrips` verifying `final_prompt -> read_brief() -> BAHRIA_RWP_ISB`.
- **Layout options (`api_server.py`, `apiService.ts`, `NewDesignPage.tsx`):**
  - `api_server.py` (CRLF preserved) supports optional `max_options` and `exclude_concepts` without editing `generation/program_solver.py`.
  - `NewDesignPage.tsx` passes `max_options: 1`, `floors: r?.storeys || undefined` (fixed `+1` bug), `authority: r?.authority || undefined`, and raises timeout to `45000` ms.
  - Real measured timings (4 workers): **1 layout = `4.75s`**, **3 layouts = `14.04s`** (`24.80s` earlier under contention).

---

## 2. Live HTTP `/api/brief/interview` Transcripts (`task-40073`)

All turns returned **`HTTP 200`** via `api_server.ArchitecturalRequestHandler` on a temporary SQLite DB (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, `ARCHAI_REQUIRE_AUTH=0`):

- **(b) 10 marla joint family + elderly:** `plot_size → location → storeys → rooms → parking_and_outdoor → style → elderly_person → ...`
- **(c) 1 kanal servant + rental:** `plot_size → location → storeys → rooms → parking_and_outdoor → style → separate_entrance → brief_complete`
  - Final prompt returned over HTTP:
```text
Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in CDA Islamabad. Include 5 bedrooms in total. Kitchens: 1 (default, skipped). Provide a 2-car porch. Use a Modern Contemporary elevation. Follow CDA Islamabad byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- household rental: Rentable upper portion requested
- household servant: Servant / staff accommodation requested
```

---

## 3. Test & Build Summary

- **Pytest (`task-40074`):** All **40/40** test cases passed (`........................................ [100%]`).
  - *Note:* `tests/conftest.py` reported `TEST ISOLATION VIOLATION: Appended log lines: {'gemini_calls_default.jsonl': 34}` at session teardown because our parallel live HTTP transcript run (`task-40073`) ran concurrently against the same working directory and logged its Gemini-fallback attempts.
- **Frontend build (`task-40075`):**
```text
npm --prefix frontend-v2 run build
✓ built in 2.90s
```
