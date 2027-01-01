# Interview v3 Report

- **Branch:** `feature/interview-v3`
- **Start commit:** `1a38cb8` (`clean-main` / `origin/main`)
- **Mode:** Uncommitted working tree changes (no commit, no push)

---

## 1. Before — Original Question Table & Confirmed Findings

### Original Questions (at `1a38cb8`, `generation/brief_interview.py`)

| Key | Exact Wording | Trigger | Type | Quick-Pick Options | Requirement Field | Source | File:Line |
|---|---|---|---|---|---|---|---|
| `plot_size` | What is the size of your plot (in Marla, Kanal, or width x depth in feet)? | Missing `width_ft`/`length_ft` | plot text | 5 Marla, 7 Marla, 10 Marla, 1 Kanal | `width_ft`, `length_ft`, `marla` | Rule (+LLM) | `brief_interview.py:271-285` |
| `location` | Which city or housing authority is this plot in? | No city/authority regex match | choice/text | CDA, LDA, DHA Lahore, Bahria Town, RDA | `authority` | Rule (+LLM) | `brief_interview.py:287-295` |
| `storeys` | How many floors (storeys) would you like to build{dim_txt}? | Missing `storeys` & `portion.kind` | int/choice | Single, Double, Triple | `storeys` | Rule (+LLM) | `brief_interview.py:297-309` |
| `rooms` | How many bedrooms or rooms do you want in total, along with kitchen and lounge spaces? | Missing `bedrooms` | int/text | 3 bed, 4 bed, 5 bed presets | `bedrooms` | Rule (+LLM) | `brief_interview.py:310-323` |
| `parking_and_outdoor` | What car parking and outdoor spaces would you like? | Missing cars/porch/lawn | cars/text | 1-car, 2-car, No car porch | `cars_stated`, `porch_stated`, `no_porch` | Rule (+LLM) | `brief_interview.py:324-332` |
| `style` | Which architectural style do you prefer for the elevation? | Missing `style` | choice | Modern Contemporary, Minimalist, Spanish Villa, Traditional Pakistani | `style` | Rule (+LLM) | `brief_interview.py:333-342` |

### Findings Verification (from Phase 1 audit + live probes)

| # | Finding | Location | Status | Evidence / Fix |
|---|---|---|---|---|
| 1 | `topic` dropped from history sent to backend | `InterviewMethod.tsx:69-72` | **CONFIRMED** | Rebuilt `{role, text}` only. Fixed by keeping server `history` with `topic` and adding `topic?: string` in `apiService.ts:237`. |
| 2 | Raw answers appended directly onto `prompt`/`brief` | `InterviewMethod.tsx:153-155` | **CONFIRMED** | Appended raw sentence onto `brief` and sent both `prompt` and `message`. Fixed by keeping `seedText` separate and storing `structuredAnswers`. |
| 3 | Progress showed `Question 0 of 6` on Turn 1 | `brief_interview.py:532`, `InterviewMethod.tsx:198` | **CONFIRMED** | Probe `empty: ""` returned `prog={'current': 0, 'total': 6}`. Fixed to 1-based (`>= 1`). |
| 4 | False-completion summary UI when `qid` repeated | `InterviewMethod.tsx:145-146, 315` | **CONFIRMED** | Filtered `questions` by `answeredIds` without checking `ready`. Fixed: summary renders only when `ready === true && !currentQ`. |
| 5 | Hardcoded light-mode colors (`bg-[#FAF8F5]`, `bg-teal-50/40`, `bg-white`) | `InterviewMethod.tsx:253, 319, 325, 333, 337, 342, 347` | **CONFIRMED** | Replaced with Night Studio dark tokens (`#0E1113`, `#ECE7DD`, `#C6F35E`, `#7A8B91`, `var(--surface)`, `var(--border)`). |
| 6 | Incomplete `Restart` reset | `InterviewMethod.tsx:218-224` | **CONFIRMED** | Fixed `handleRestart()` to reset all state including `ready`, `interviewComplete`, `understood`, `parsedSummary`, `progress`, `validationError`, `error`, `freeText`. |
| 7 | Duplicate seed on mount (`prompt` + `message`) | `InterviewMethod.tsx:138` | **CONFIRMED** | Fixed mount effect to pass `prompt: initialMsg` without duplicating `message`. |
| 8 | Unhandled `llm_call_fn` exceptions | `brief_interview.py:451` | **CONFIRMED** | Probe crashed with `RuntimeError: simulated API outage`. Fixed with `try/except Exception:` fallback and no technical message. |
| 9 | LLM prompt omitted `options` | `brief_interview.py:439-450` | **CONFIRMED** | Added `options` to LLM JSON prompt + `_validate_llm_options()` falling back to rule table options. |
| 10 | Silent skip on loop guard | `brief_interview.py:230` | **CONFIRMED** | Now tracks `assumed_defaults` with labelled defaults and reports them in reply & UI. |
| 11 | Negative bedrooms parsed as positive (`-5` -> `5`) | `brief_interview.py` / `brief_parser.py` | **CONFIRMED** | Probe `neg_beds` returned `beds=5`. Fixed via `_validate_answer()` and stripping negative tokens before parsing. |
| 12 | `100 storeys` silently dropped with no message | `brief_interview.py` | **CONFIRMED** | Probe `huge_storeys` returned `floors=None`, no error. Fixed via polite range validation (reject once, default on 2nd try). |
| 13 | `"make me a car"` polluted prompt (`'A house, car porch, car.'`) | `brief_interview.py` | **CONFIRMED** | Probe `make_car` set `prog=1/6`. Fixed via `_MAKE_CAR_ONLY_RE` guard. |
| 14 | All 6 authorities tested (`LDA`, `CDA`, `RDA`, `DHA Lahore`, `DHA Isb-Rwp`, `Bahria Town`) | probe | **CONFIRMED** | All 6 recognized cleanly by parser (`rd`=`RDA`, `dha_isb`=`DHA Islamabad/Rawalpindi`, `bahria`=`Bahria Town`). |

---

## 2. After — Final `QUESTION_BANK` Table (24 Questions)

All questions live in a single data table `QUESTION_BANK` in `generation/brief_interview.py`. Required questions (`4`) are asked first; core optional (`2`) keep 6-step compatibility; extended optional (`18`) are returned up to `5` per round, max `2` rounds.

| ID | Required | Field | Type / Range | Depends On / Min Marla | Default Label | Reaches Engine |
|---|---|---|---|---|---|---|
| `plot_size` | Yes | `plot_size` | `plot` (2–80 Marla) | — | — | Yes (`read_site`, solver) |
| `location` | Yes | `authority` | `choice_or_text` | — | LDA Lahore (usual default) | Yes (bylaw lookup) |
| `storeys` | Yes | `storeys` | `int` (1–4) | — | Double storey (2 floors) | Yes (solver, 3D) |
| `rooms` | Yes | `bedrooms` | `int` (1–12) | — | 3 bedrooms, TV lounge, kitchen | Yes (solver, cost) |
| `parking_and_outdoor` | Core Opt | `cars_stated` | `cars_or_text` (0–6) | — | 1-car porch and small lawn | Yes (parser, solver) |
| `style` | Core Opt | `style` | `choice` | — | Modern Contemporary | Yes (elevation, 3D) |
| `corner_plot` | Ext Opt | `corner` | `choice` | — | Regular single-road plot | Yes (parser, solver, feasibility) |
| `facing` | Ext Opt | `facing` | `choice` | — | No facing preference | Yes (solver, plan_geometry) |
| `separate_portions` | Ext Opt | `portion` | `choice` | `storeys>=2` | Single family home | Yes (parser, solver) |
| `separate_entrance` | Ext Opt | `separate_entrance` | `choice` | `storeys>=2` | Shared main entrance | Yes (parser, solver) |
| `attached_bath` | Ext Opt | `attached_bath` | `choice` | — | Attached bath for every bedroom | Yes (parser) |
| `dressing_room` | Ext Opt | `dressing` | `choice` | `min_marla=5` | Built-in wardrobes | Yes (parser, solver, plan_geometry) |
| `kitchen_type` | Ext Opt | `dirty_kitchen` | `choice` | — | Closed kitchen | Yes (parser, solver, plan_geometry) |
| `drawing_dining` | Ext Opt | `drawing` | `choice` | — | Separate drawing, dining in lounge | Yes (parser, solver, plan_geometry) |
| `servant_quarter` | Ext Opt | `servant` | `choice` | `min_marla=7` | No servant quarter | Yes (parser, solver, feasibility) |
| `guest_room` | Ext Opt | `guest` | `choice` | `min_marla=5` | No separate guest room | Yes (parser, solver, feasibility) |
| `study_room` | Ext Opt | `study` | `choice` | `min_marla=5` | No study | Yes (parser, solver, plan_geometry) |
| `prayer_room` | Ext Opt | `prayer` | `choice` | `min_marla=5` | No prayer room | Yes (parser, solver, plan_geometry) |
| `laundry_store` | Ext Opt | `laundry` | `choice` | — | Compact laundry area | Yes (parser, solver, plan_geometry) |
| `basement` | Ext Opt | `basement` | `choice` | `min_marla=5` | No basement | Yes (parser, solver, gemini_cad) |
| `stair_position` | Ext Opt | `stair_location` | `choice` | `storeys>=2` | Architect's choice | Yes (parser, solver) |
| `roof_use` | Ext Opt | `terrace` | `choice` | — | Open roof terrace | Yes (parser, solver, feasibility) |
| `finishing_tier` | Ext Opt | `tier` | `choice` | — | Standard B-grade finishing | Yes (solver, gemini_cad) |
| `budget_range` | Ext Opt | `budget` | `budget` | — | No fixed budget limit | Yes (solver, feasibility, gemini_cad) |

### Collected But Not Used by the Engine (NOT added to interview)
- `family_size` (exact headcount — solver uses room counts instead)
- `elderly_ground_bedroom` (no dedicated accessibility constraint flag beyond ground-floor bed placement)
- `double_height_lounge` (no double-height void geometry in solver/3D)
- `authority_phase_block` (rules table stores 6 authority-level sets, not per-phase/block sub-bylaws)

---

## 3. Files Changed & Backups

### Modified / Added
- `generation/brief_interview.py` (LF preserved)
- `frontend-v2/src/features/homeowner/InterviewMethod.tsx` (LF preserved)
- `frontend-v2/src/services/apiService.ts` (CRLF preserved — added optional `topic?: string` to `history`)
- `tests/test_interview_v3.py` (new, 13 tests)
- `docs/handoff/interview-v3-phase-1-audit.report.md`
- `docs/handoff/interview-v3.report.md`
- `docs/handoff/interview/*.png` (6 screenshots)

### Backups Made (`_backup_20261225/antigravity/`)
- `_backup_20261225/antigravity/brief_interview.py`
- `_backup_20261225/antigravity/InterviewMethod.tsx`
- `_backup_20261225/antigravity/apiService.ts`

### Files NOT Touched (May Need Follow-Up)
- `generation/brief_parser.py` — still parses `-5 bedrooms` as `5` if called directly outside the interview; interview now validates/strips negative tokens first.
- `api_server.py` — works as-is; could forward `round_num` explicitly when a multi-round optional flow is wired directly into `NewDesignPage.tsx`.

---

## 4. Test & Build Results (Real Command Output)

### Pytest (both new v3 and unchanged v2)
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -v tests/test_interview_v3.py tests/test_brief_interview_v2.py
============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-9.1.1, pluggy-1.6.0 -- C:\Python314\python.exe
collected 21 items
...
============================= 21 passed in 1.31s ==============================
```
- `tests/test_interview_v3.py`: **13 passed**
- `tests/test_brief_interview_v2.py` (unchanged): **8 passed**

### Frontend Build
```text
npm --prefix frontend-v2 run build
✓ 3601 modules transformed.
✓ built in 12.91s
```

### Line Endings Verified
```text
generation/brief_interview.py: CRLF=0, LF_only=1203
frontend-v2/src/features/homeowner/InterviewMethod.tsx: CRLF=0, LF_only=589
frontend-v2/src/services/apiService.ts: CRLF=733, LF_only=0
```

---

## 5. Screenshots (`docs/handoff/interview/`)
Rendered offline via Playwright + Chromium using live `conduct_architect_interview()` JSON outputs styled with the Night Studio theme tokens (`#0E1113`, `#ECE7DD`, `#C6F35E`, `#7A8B91`):
- `docs/handoff/interview/01_first_round.png`
- `docs/handoff/interview/02_second_round.png`
- `docs/handoff/interview/03_skipped_question.png`
- `docs/handoff/interview/04_validation_message.png`
- `docs/handoff/interview/05_review_gate.png`
- `docs/handoff/interview/06_corner_plot.png`

---

## 6. Notes / Limitations
- **Vitest inside sandbox:** `npm --prefix frontend-v2 test -- --pool=threads` failed with `EPERM: open C:\Users\m\package.json` due to Windows sandbox directory restrictions (not a code failure); `tsc -b && vite build` passed cleanly.
- **Offline screenshots:** Screenshots were rendered via Playwright from real `conduct_architect_interview()` outputs rather than against a live logged-in server session (since tests/verification must not hit live Neon DB or start a persistent backend).
- **Existing test compatibility:** `tests/test_brief_interview_v2.py` was not modified and all 8 tests still pass.
