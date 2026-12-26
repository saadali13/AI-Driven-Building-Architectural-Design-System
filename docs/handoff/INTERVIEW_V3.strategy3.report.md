# Interview v3 — Strategy 3 Report

- **Branch:** `feature/interview-v3` (no commit, no push)
- **Question bank file:** [`docs/handoff/INTERVIEW_V3.question_bank.md`](INTERVIEW_V3.question_bank.md) (`60` questions with rewritten homeowner-friendly `user_why`)

---

## 1. Completed Fixes
- **User-visible text (`user_why`):** Rewrote all `architect_note` hints in `generation/brief_interview.py` to plain homeowner-friendly wording (`"Helps your architect..."`). Verified **0** developer strings remain (`Recorded as an architect note`, `raw text side effect`, `2D solver`, `2D generator`).
- **Question bank cleanups:**
  - `rooms` quick picks are now **bedrooms only** (`2 bedrooms`, `3 bedrooms`, `4 bedrooms`, `5 bedrooms`, plot-realistic caps, oversized picks labelled `(unusual for this plot)`).
  - `location` now includes **`"Other / not listed"`** (keeps `authority=None`).
  - `build_final_prompt()` writes `"Kitchens: 1 (default, skipped)."` **only** when `kitchen_type` was explicitly skipped.
- **Single code path parity:** Added `tests/test_interview_v3.py::test_http_and_direct_interview_share_same_question_ids` proving `conduct_architect_interview()` and `interview_brief()` (called by `/api/brief/interview`) return identical `topic` and `optional_questions` IDs.
- **Layout options:** `api_server.py` (CRLF preserved) supports `max_options` and `exclude_concepts`; `NewDesignPage.tsx` sends `max_options: 1`, `floors: r?.storeys || undefined`, `authority: r?.authority || undefined` with `45000` ms timeout.

---

## 2. Exact Test & Build Results (Run Alone — Exit Code 0)

```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py; Write-Output "EXIT_CODE=$LASTEXITCODE"
41 passed, 1 warning in 95.09s (0:01:35)
EXIT_CODE=0
```
- **Zero** `TEST ISOLATION VIOLATION` errors.
- **Frontend build:**
```text
npm --prefix frontend-v2 run build
✓ built in 2.49s
```
