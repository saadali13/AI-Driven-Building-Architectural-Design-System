# Task R21c Report — Layout A / B / C Options & Variant Selection (Frontend)

## What Changed
1. **Layout Options API Client** ([frontend-v2/src/services/apiService.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/apiService.ts)):
   - Added `LayoutOptionItem` interface and `apiService.getLayoutOptions(payload)` calling `POST /api/layout_options` (preserved CRLF line endings).
2. **Layout Options Picker & Plain-English Concept Labels** ([frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/LayoutOptionsPicker.tsx)):
   - Created `LayoutOptionsPicker` rendering `"Layout A"`, `"Layout B"`, `"Layout C"` cards in a responsive 3-column / 1-column (`390px` mobile) grid using Night Studio theme tokens (`bg-surface`, `bg-surface-2`, `border-line`, `text-ink-900`, `text-accent`).
   - Added `MiniPlanThumbnail` SVG derived strictly from the real `rooms_fingerprint` returned by `/api/layout_options` (plus `room_count` and `porch` metadata).
   - Added `formatConceptLabel(...)` mapping backend concept IDs to plain English (`classic` → `Classic band plan`, `front_court` → `Front courtyard`, `rear_court` → `Rear courtyard`, `twin_court` → `Courtyard house`) so raw snake_case IDs like `front_court` are never displayed.
3. **Brief Review & Result Integration** ([frontend-v2/src/features/homeowner/BriefReviewGate.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BriefReviewGate.tsx), [frontend-v2/src/features/homeowner/NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx)):
   - `NewDesignPage` loads `apiService.getLayoutOptions(...)` when entering `brief_review` or `result`, passes `variant_index` (`0..2`) into `apiService.startGenerateJob(...)`, and renders `LayoutOptionsPicker` on both the Brief Review gate and the Result card.
   - Selecting any option on the Result card generates that `variant_index` while preserving the existing `"New variation"` button and displaying the active concept badge in plain English (`Front courtyard`).
4. **Unit & Integration Tests** ([frontend-v2/src/__tests__/layout_options_r21c.test.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/__tests__/layout_options_r21c.test.tsx)):
   - Verified plain-English concept formatting (never `front_court`), `LayoutOptionsPicker` thumbnail rendering & click selection, and `NewDesignPage` sending `variant_index: 1` to `startGenerateJob`.

## Verification (Four Checks)
- `npx tsc -b` (in `frontend-v2/`): **passed** (0 errors).
- `npx oxlint src` (in `frontend-v2/`): **passed** (0 errors, 120 pre-existing warnings).
- `npx vitest run --pool=threads` (in `frontend-v2/`): **27 test files passed, 105 tests passed** (including 3/3 in `layout_options_r21c.test.tsx`; sandbox vitest process exited 1 due to `EPERM` on `C:\Users\m\package.json` outside workspace during module probe).
- `npm --prefix frontend-v2 run build`: **passed** (`tsc -b && vite build` built in `3.32s`).

## Screenshots (`docs/handoff/r21c/`)
Captured via Playwright against `frontend-v2/dist` + offline backend (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`):
- [review_layout_options_dark.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r21c/review_layout_options_dark.png) — Brief Review step in dark theme showing Layout A / B / C cards with schematic thumbnails.
- [review_layout_options_light.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r21c/review_layout_options_light.png) — Brief Review step in light theme.
- [mobile_390_options.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r21c/mobile_390_options.png) — `390px` mobile viewport stacking cleanly in a single column.
- [result_variant_b.png](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/handoff/r21c/result_variant_b.png) — Generated Result for Layout B (`Front courtyard` badge + `Layout B` selected + `"New variation"` button intact).

## Known Gaps
- `MiniPlanThumbnail` renders a schematic band diagram from `rooms_fingerprint` tokens rather than full scaled CAD wall geometry (which is generated only once a variant is selected).
