# Task R13 Report — Colour Shades, Dead Ends & Cost Page Theme Tokens

## What Changed
1. **"Improve with AI" Panel Surface & Warning Tokens** ([PromptImproveBox.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/ui/PromptImproveBox.tsx)):
   - Replaced the light-only `bg-teal-50/40` / `bg-white` washes with theme tokens (`bg-[var(--surface-1)]`, `bg-[var(--surface-2)]`, `hover:bg-[var(--surface-3)]`, `border-line`, `text-ink-900`).
   - Updated warning rows to use `--tint-warning` background, `--edge-warning` border, and body-colour text (`text-ink-900`).
2. **Stale "Improve with AI" Detection** ([NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx), [PromptImproveBox.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/ui/PromptImproveBox.tsx), [PromptImprovePanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/PromptImprovePanel.tsx)):
   - Passed `stale={improveResult.original.trim() !== promptText.trim()}` so editing the brief after improving displays `"Brief changed — press Improve again"` in both the box and panel until re-run.
3. **"Defaults & Assumptions" & Clause-by-Clause Cards** ([PromptImprovePanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/PromptImprovePanel.tsx)):
   - Replaced light green/amber/red/cream washes (`bg-green-50/70`, `bg-teal-50/70`, `bg-[#FAF8F5]`, `bg-white`) with `bg-[var(--surface-2)]` + `border-line` and `border-l-2` status accents (`border-l-emerald-500` for Understood, `border-l-amber-500` for Partly, `border-l-red-500` for Not understood), with `text-ink-900` / `text-ink-700` body copy.
4. **"What We Understood" Storeys / Conflict Row** ([NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx)):
   - Replaced the truncated single-line `truncate` conflict span with a concise label (`"Too much on the ground floor"` for coverage deficits) and a non-truncated detail line underneath showing the full reason.
5. **"Decision Needed" Card** ([NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx)):
   - Styled with `--tint-warning` / `--edge-warning` and renders every `questions[].options[]` as a clickable choice button; when `options` is empty, renders an `"Edit brief"` button that returns to the prompt, scrolls to it, and selects the plot size.
6. **Billing "Not Available Yet" Disabled Buttons** ([BillingPlansPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/BillingPlansPage.tsx)):
   - Changed disabled `"Not available yet"` buttons from `variant="primary"` to `variant="secondary"` when `!configured` so they render with neutral muted styling rather than solid olive blocks.
7. **Cost Page ([DesignCostPanel.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/components/architectural/DesignCostPanel.tsx))**:
   - Already migrated to theme tokens (`bg-surface`, `bg-surface-2`, `border-line`, `text-ink-900`, `text-ink-700`, `text-warning`); verified in both dark and light themes (`cost_dark.png`, `cost_light.png`).

## Four Checks (`frontend-v2/`)
- `npx tsc -b` → **passed** (0 errors)
- `npx vitest run --pool=threads` → **passed** (26 test files, 102 tests passed)
- `npm run build` → **passed** (`✓ built in 22.27s`, built prior to all R13 screenshots)
- `npx oxlint src` → **passed** (0 errors, 118 pre-existing warnings)

## Screenshots (`docs/handoff/r13/`)
- `improve_panel_dark.png` — `"Improve with AI"` box and `"Prompt Improvement"` panel in dark theme (`CONSOLE_ERRORS: []`).
- `improve_panel_light.png` — `"Improve with AI"` box and `"Prompt Improvement"` panel in light theme.
- `understood_panel_dark.png` — `"What we understood"` live chips with `"Facing / corner: Corner plot"` on the 5 marla corner plot brief.
- `decision_options.png` — `"Decision needed"` card with clickable option button (`"Use the bylaw minimum setbacks..."`).
- `cost_dark.png` & `cost_light.png` — Design Cost & Market Comparison BOQ tables in dark and light themes.
- **Note on `billing_disabled.png`**: Billing routes are switched off by default per `remaining-frontend-work.md` (`BILLING_ENABLED=false` unless `VITE_BILLING_ENABLED=1` is set at build time), so `/app/homeowner/billing` is hidden in the default production build; `BillingPlansPage.tsx` was updated in code and verified with `billing_plans.test.tsx` (6/6 tests passed).
