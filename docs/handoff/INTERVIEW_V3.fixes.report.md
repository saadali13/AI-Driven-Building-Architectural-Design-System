# Interview v3 — Authority, Quality & Layout Options Report

- **Branch:** `feature/interview-v3` (no commit, no push)
- **Backups:** `_backup_20261226/antigravity/` (`gemini_cad_engine.py`, `brief_interview.py`, `BriefReviewGate.tsx`, `NewDesignPage.tsx`, `InterviewMethod.tsx`)

---

## A. Wrong Authority (`"LDA Lahore"` on Bahria Town Rawalpindi) — **FIXED**

### Root Cause
1. `generation/gemini_cad_engine.py::read_brief()` called `get_bylaw_context()`, which **correctly** returned `BAHRIA_RWP_ISB`, **but `read_brief()` omitted `authority`, `authority_name`, `authority_city`, and `authority_assumed` from its return JSON**.
2. `frontend-v2/src/features/homeowner/BriefReviewGate.tsx:324-327` fell back to a hardcoded `'LDA Lahore'` whenever `reading?.authority` was missing.
3. `get_bylaw_context()` also fell back silently to `'LDA'` for `Bahria Town Lahore` and `MDA Multan` (which have no separate rows in `data/db/archicraft.sqlite`).

### Fix Applied
- `generation/gemini_cad_engine.py` (`read_brief`, CRLF preserved): explicitly resolves the 6 SQLite-backed authorities (`CDA`, `LDA`, `DHA_LAHORE`, `DHA_ISB_RWP`, `BAHRIA_RWP_ISB`, `RDA`) and returns `authority`, `authority_name`, `authority_city`, `authority_assumed`. Unmapped authorities (including `Bahria Town Lahore`, `MDA Multan`) return `authority=None, authority_assumed=True` — **never assuming `LDA`**.
- `frontend-v2/src/features/homeowner/BriefReviewGate.tsx`: removed the hardcoded `'LDA Lahore'` fallback; when unconfirmed, displays **`"Authority not set — please confirm."`** and hides coverage/footprint numbers until confirmed.
- `generation/brief_interview.py`: updated `location` quick picks to match our exact SQLite-backed authorities (`CDA Islamabad`, `LDA Lahore`, `DHA Lahore`, `DHA Islamabad-Rawalpindi`, `Bahria Town Rawalpindi`, `RDA Rawalpindi`) and guarded `_extract_authority_text()` against mapping `Bahria Town Lahore` to `LDA`.

### Authority Audit Table

| Text Typed | `get_bylaw_context()` (before) | `read_brief()` (after) | Rules Source |
|---|---|---|---|
| `CDA Islamabad` | `CDA` | `CDA` (`assumed=False`) | SQLite `rules` (`345` rows) |
| `LDA Lahore` | `LDA` | `LDA` (`assumed=False`) | SQLite `rules` (`83` rows) |
| `DHA Lahore` / `DHA Phase 6 Lahore` | `DHA_LAHORE` | `DHA_LAHORE` (`assumed=False`) | SQLite `rules` (`52` rows) |
| `DHA Islamabad` / `DHA Rawalpindi` | `DHA_ISB_RWP` | `DHA_ISB_RWP` (`assumed=False`) | SQLite `rules` (`37` rows) |
| `Bahria Town Rawalpindi` / `Islamabad` | `BAHRIA_RWP_ISB` | `BAHRIA_RWP_ISB` (`assumed=False`) | SQLite `rules` (`57` rows) |
| `RDA Rawalpindi` | `RDA` | `RDA` (`assumed=False`) | SQLite `rules` (`30` rows) |
| `Bahria Town Lahore` | `LDA` *(wrong fallback)* | `None` (`assumed=True`) | **No separate rule set — ask user to confirm** |
| `MDA Multan` | `LDA` *(wrong fallback)* | `None` (`assumed=True`) | **No separate rule set — ask user to confirm** |

Added test: `tests/test_interview_v3.py::test_bahria_rawalpindi_authority_never_falls_back_to_lda` (checks exact Bahria Town Rawalpindi prompt + Bahria Town Lahore + MDA Multan).

---

## B. Interview Quality & UI Text

### Four Real Scripted Conversations
1. **(a) 5 marla small family:** `plot_size → location → storeys → rooms → parking_and_outdoor → style → brief_complete` (`intent=['small_plot']`)
   - Final prompt: `Design a 2-storey residential house on a 5 marla (25 x 45 ft) plot in LDA. Include 3 bedrooms in total. Provide a 1-car porch. Use a Modern Contemporary elevation. Follow LDA byelaws for setbacks and coverage.`
2. **(b) 10 marla joint family with elderly parents:** `plot_size → location → storeys → rooms → parking_and_outdoor → style → brief_complete` (`intent=['parents_elderly', 'joint_family']`)
   - Final prompt: `Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in DHA Lahore. Include 5 bedrooms in total. Provide a 2-car porch. Use a Classical Estate elevation. Follow DHA Lahore byelaws for setbacks and coverage.`
3. **(c) 1 kanal with servant quarter and rental portion:** `plot_size → location → storeys → rooms → parking_and_outdoor → style → brief_complete` (`intent=['rent_portion', 'servant']`)
   - Final prompt: `Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in CDA. Include 5 bedrooms in total. Provide a 2-car porch. Use a Modern Contemporary elevation. Follow CDA byelaws for setbacks and coverage.`
4. **(d) Long first message (`10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern style`):** completes immediately in 1 step (`brief_complete`, asks zero already-given questions, `intent=['cars']`).

### Quick-Pick Audit Highlights
- `location`: previously omitted `DHA Islamabad-Rawalpindi` — **added** so all 6 SQLite-backed authorities are selectable directly.
- `corner_plot`, `storeys`, `rooms`, `parking_and_outdoor`, `kitchen_type`, `style`, `finishing_tier`: all aligned with parser/solver expectations.
- **User-facing `"brief"` → `"prompt"`:** updated across `BriefReviewGate.tsx` (heading, subtitle, tab label, approval checkbox) and `NewDesignPage.tsx` (status/error/retry messages). Code identifiers, endpoints, and DB column `"brief"` kept unchanged.

---

## C. Layout Options Investigation (Read-Only, `generation/` untouched)

- **Request:** `POST /api/layout_options` (`NewDesignPage.tsx:450-468`)
- **Timeout:** `20000` ms (20 seconds)
- **Real timing on the Bahria Town Rawalpindi prompt (10 Marla, 2 storeys, 2 beds):**
```text
CONCEPT_ROTATION: ('classic', 'front_court', 'rear_court', 'twin_court')
layout_options took 24.80s, success=True, count=3
  opt: 0 classic      (Layout A)
  opt: 1 front_court  (Layout B)
  opt: 2 rear_court   (Layout C)
```
- **Cause:** Solving 3 distinct concepts took **`24.80s`**, exceeding the **`20s`** frontend timeout (so the UI showed `"Layout options are taking longer than usual — Retry"` even though the solver succeeds!). Also note `NewDesignPage.tsx:456` currently passes `floors: r?.storeys ? r.storeys + 1 : undefined` (`+1` floor bug — left untouched per instruction *"do not change variant behavior yet"*).
- **Auto-select copy:** `git grep -n -i "auto.select\|automatically pick\|best layout" -- frontend-v2/src/` returned zero matches (none present).
- **Concepts supported:** `4` concepts in `CONCEPT_ROTATION`: `classic`, `front_court`, `rear_court`, `twin_court`.

---

## Test & Build Summary (Real Command Output)

```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py
39 passed, 1 warning in 121.00s (0:02:01)

npm --prefix frontend-v2 run build
✓ built in 14.43s
```
