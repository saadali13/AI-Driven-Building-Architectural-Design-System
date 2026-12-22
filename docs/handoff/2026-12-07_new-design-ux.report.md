# New Design UX Overhaul (`2026-12-07_new-design-ux.md`): report

Date: 7 Dec 2026 · Branch: `feature/dec-2026-speed-design-history` · No commit made (handoff rule).
Status: **report ready** (waiting for approval before starting Phase 4b).

## What changed
1. **3-step stepper + quota**: Replaced the single step badge in `frontend-v2/src/features/homeowner/NewDesignPage.tsx` with a horizontal `1 Describe -> 2 Review brief -> 3 Generate` stepper and moved `{designsToday}/{dailyLimit} today` next to the stepper.
2. **2-column Prompt workspace**:
   - **Left**: Method tabs (`Prompt` / `Guided form` / `AI interview`), 6-row resizable prompt box with helper copy, `Ctrl+Enter` shortcut, character counter, `Clear`, and `Improve with AI` secondary button inside the box; collapsed `Add plot image (optional)` secondary toggle below; example prompt cards; single primary lime CTA (`Prepare design brief`) with `"Takes about a minute. The floor plan appears first."` underneath.
   - **Right (`What we understood`, `aria-live="polite"`)**: Debounced 800ms live `readBrief` extraction (stale-request safe, `>= 20` chars) rendering color-coded chips (`Plot`, `City / Authority`, `Facing`, `Storeys`, `Bedrooms`, `Baths`, `Cars`, `Rooms`, `Style`) in green (found), amber (missing + inline `+ add it` input), or red (conflict + reason), plus `"Bylaws: <Authority> - setbacks will be checked"`, loading skeletons, and error retry.
3. **Role label fix**: Updated `frontend-v2/src/features/account/SettingsPage.tsx` to display `ROLE_LABELS[user.role]` (`Homeowner` instead of raw `"customer"`).

## Files modified / added
- **New**: `frontend-v2/src/features/homeowner/liveBriefChips.ts`
- **Modified**:
  - `frontend-v2/src/features/homeowner/NewDesignPage.tsx` (CRLF preserved: `1598` CRLF, `0` LF-only)
  - `frontend-v2/src/features/account/SettingsPage.tsx`
- **Backups**: `_backup_web1/new_design_ux/`

## Checks & Visual Evidence (Local SQLite, 3 seeded projects)
- `npm --prefix frontend-v2 run build` → **passed** (`tsc -b && vite build`, `3533` modules, 0 errors).
- `npm --prefix frontend-v2 run lint` → **passed** (`oxlint`, 0 errors).
- `npm --prefix frontend-v2 test -- --pool=threads` → **10/10 files, 38/38 tests passed**.
- **Playwright screenshots** (`docs/handoff/website-1/new-design/`, isolated local SQLite on `:8011` + Vite `:5175` with seeded `demo_homeowner@local.test` and 3 projects, never touching live DB):
  - `before_desktop.png`, `before_mobile.png`
  - `after_empty_desktop.png`, `after_desktop.png`, `after_mobile.png`
  - `settings_role_desktop.png` (confirms `Role: Homeowner`), `projects_3_seeded_desktop.png` (confirms 3 seeded projects)
  - **Console / Page / CSP errors**: `0` errors on all captured studio routes (`new_design_empty`, `new_design_live`, `settings_role`, `projects_seeded`).

## Known gaps
- `GuidedFormMethod.tsx` and `InterviewMethod.tsx` were kept intact without structural changes (both integrate into the new stepper and optional plot-image toggle).
- Ready to proceed to **Phase 4b (architect + contractor R1 pages)** once approved.
