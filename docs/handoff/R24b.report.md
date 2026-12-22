# Task R24b Report — Rules Applied Card & Non-Standard Plot Note on Brief Review

## What Changed
1. **"Rules applied" Card & Non-Standard Plot Note** ([frontend-v2/src/features/homeowner/BriefReviewGate.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BriefReviewGate.tsx)):
   - Extended `BriefReading` with `rules_applied`, `non_standard_note`, and `feasibility` fields.
   - Added a **"Rules applied"** card on the Brief Review step displaying each rule's plain-English `rule`, `value`, and `source_clause` (falling back to plain-English `feasibility` summary rows when `rules_applied` is absent), with zero internal field names.
   - Displays the highlighted **"Non-standard plot"** note banner when present in `reading.non_standard_note` or `reading.assumptions`.
   - Built with Night Studio theme tokens (`bg-surface`, `bg-surface-2`, `border-line`, `text-ink-900`, `text-accent`) and responsive stacking for `390px` mobile.
2. **Unit Tests** ([frontend-v2/src/__tests__/rules_applied_r24b.test.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/__tests__/rules_applied_r24b.test.tsx)):
   - Verified plain-English `rule`, `value`, and `source_clause` rendering, `"Non-standard plot"` banner presence/omission, and absence of internal field names (`front_setback_ft`, `max_ground_coverage_pct`).

## Verification (Four Checks)
- `npx tsc -b` (in `frontend-v2/`): **passed** (0 errors).
- `npx oxlint src` (in `frontend-v2/`): **passed** (0 errors, 120 pre-existing warnings).
- `npx vitest run --pool=threads` (in `frontend-v2/`): **28 test files passed, 107 tests passed** (including 2/2 in `rules_applied_r24b.test.tsx`).
- `npm --prefix frontend-v2 run build`: **passed** (`tsc -b && vite build` built in `5.36s`).

## Screenshots (`docs/handoff/r24b/`)
Captured via Playwright against `frontend-v2/dist`:
- [brief_rules_dark.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r24b/brief_rules_dark.png) — Brief Review "Rules applied" card and "Non-standard plot" note in dark theme.
- [brief_rules_light.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r24b/brief_rules_light.png) — Brief Review "Rules applied" card and "Non-standard plot" note in light theme.
- [brief_rules_mobile_390.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r24b/brief_rules_mobile_390.png) — `390px` mobile viewport stacking cleanly without overflow.

## Known Gaps
- `read_brief` on the backend currently returns `feasibility` and `assumptions`; once `/api/brief/read` also attaches `rules_applied` from `rules_applied.report(...)`, the card will automatically show the full clause-by-clause list without further frontend changes.
