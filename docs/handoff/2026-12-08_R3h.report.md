# Task R3h Report — "Rules applied" Panel & Cross-Check Links

## Files Changed
- `frontend-v2/src/services/apiService.ts` (CRLF preserved):
  - Added `getDesignRules(projectId)` calling `GET /api/design/rules?project_id=<id>`.
- `frontend-v2/src/features/workspace/RulesAppliedPanel.tsx` (new):
  - Built `RulesAppliedPanel` rendering `Rule`, `Required`, `In this design`, `Met` (green tick / red cross), and `Source` (rule ID, document, clause, page, `Verified` / `Needs check` / `Engineering default` badge, expandable `Show quote`, `Official document` and `Search online` links, and `Open in admin console` link for admins -> `/admin/regulations?q=<rule_id>&authority=<authority>`).
  - Renders `note` and `warnings` in an amber callout below the table, never hiding unverified lines, with skeleton loading and `Try again` error recovery.
- `frontend-v2/src/features/workspace/DesignWorkspacePage.tsx`:
  - Added `rulesReport` loading (`design.rules_applied` or `apiService.getDesignRules`), header chip `<Authority> rules - X of Y verified` next to the `Authority:` badge that opens `"How This Design Was Made"`, and `<RulesAppliedPanel>` inside `"How This Design Was Made"`.
- `frontend-v2/src/features/architect/ArchitectModulePages.tsx`:
  - Updated `ArchitectRegulationsPage` (`Bylaw tools / Regulations`) with a client-design `<select>` picker (`apiService.getProjects()`), `ErrorBanner` retry, and read-only `<RulesAppliedPanel>`.
- `frontend-v2/src/features/admin/pages/AdminRegulationsPage.tsx`:
  - Verified `useUrlQueryState` already reads `q` and `authority` from the URL and pre-fills the search box on load.
- `frontend-v2/src/__tests__/rules_applied.test.tsx` (new):
  - Added Vitest unit test verifying verified, needs-check, and engineering default lines render with badges, quotes, official/search links, admin link, and warnings.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 74 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r3h_shots.py"`: **passed** (exit 0), capturing 3 screenshots into `docs/handoff/r3h/`.

## Screenshots (`docs/handoff/r3h/`)
- `cda_1kanal_rules.png` — 1 Kanal design (`archi_50x90_modern_con_0adf02`) showing `Rules applied` table, header chip, and amber warning bar.
- `lda_10marla_rules.png` — 10 Marla design (`archi_35x65_modern_con_0137e5`) showing verified + engineering default lines.
- `admin_regulations_from_rule.png` — `/admin/regulations?q=R0189&authority=DHA_ISB_RWP` opened from the `"Open in admin console"` link with `R0189` pre-filled in the search box.

## Known Gaps / Decisions Needed
- In `admin_regulations_from_rule.png`, the admin test user did not have TOTP 2FA enrolled, so `AdminStateGate` showed the R3g 2FA prompt below the pre-filled `R0189` search bar.
