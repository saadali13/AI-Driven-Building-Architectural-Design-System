# R1b Report: Small Fixes After R1 Review

**Date:** 2026-12-07
**Task:** R1b from `docs/handoff/2026-12-07_frontend-remaining.md`
**Report:** `docs/handoff/2026-12-07_professional-work-security-fixes.report.md`
**Screenshots:** `docs/handoff/R1b_fixes/`

## What Changed

### Backend (`store/pro_work.py`)
1. **Milestone `update` guard & notification**:
   - Allowed `action == "update"` only while status is `pending` or `rejected` (returns **409** in `submitted`, `approved`, or `paid`).
   - Notifies the other party using `_role_link` when a milestone is updated.
2. **Consultation `requested_by` & state machine**:
   - Added `requested_by INTEGER NOT NULL DEFAULT 0` to `pro_consultations` in `_SCHEMA` and an `ALTER TABLE` migration in `init_pro_tables`.
   - Stored `requested_by = uid` on `request`.
   - Enforced: `confirm` only by the other party (`uid != requested_by`) and only from `requested`; `done` only by `pro_id` and only from `confirmed`; `cancel` by either party from `requested` or `confirmed`. Any other move returns **409**.
3. **Role-aware notification links**:
   - Added `_user_role` and `_role_link` so every `_notify` call generates `/app/architect/...`, `/app/contractor/...`, or `/app/homeowner/...` based on the receiver's role in `users`.

### Frontend
4. **Find Work unverified banner & disabled Submit Bid**:
   - `ArchitectFindWorkPage` (`frontend-v2/src/features/architect/ArchitectModulePages.tsx`) and `ContractorFindWorkPage` (`frontend-v2/src/features/contractor/ContractorModulePages.tsx`) now load `communityApi.getMyVerification()` on mount.
   - When unverified, they immediately show `"Get verified first to submit bids on open jobs."` with a `Get Verified` link, and disable `"Submit Bid"` with `"Get verified first"`.
5. **Readable job kind chips**:
   - Added `formatJobKind` in `frontend-v2/src/services/proWorkApi.ts` (`full_design` → `"Full design"`, `design_review` → `"Design review"`, etc.) and applied it to the job kind `<Badge>` in `ArchitectFindWorkPage` and `ContractorFindWorkPage`.

## Verification
- **Backend unit tests**: `python -m pytest tests/test_pro_work.py -v` — **9 passed in 6.52s** (including `test_milestone_update_and_consultation_state_machine` and contractor notification link assertion).
- **Build**: `npm --prefix frontend-v2 run build` (`tsc -b && vite build`) — **passed** (exit code 0).
- **Lint**: `npm --prefix frontend-v2 run lint` (`oxlint`) — **passed** (0 errors, 59 pre-existing warnings).
- **Vitest**: `npm --prefix frontend-v2 test -- --pool=threads` — **13 test files passed, 45 tests passed** (exited with code 1 in sandbox due to `EPERM: operation not permitted, open 'C:\Users\m\package.json'` when probing parent `package.json` outside the workspace).

## Screenshots (`docs/handoff/R1b_fixes/`)
- `find_work_unverified_laptop.png`, `find_work_unverified_phone.png` — Unverified architect sees `"Get verified first"` banner + `Get Verified` link on load, `"Full design"` chip, and disabled `"Submit Bid"` button.
- `consultations_laptop.png`, `consultations_phone.png` — Architect consultations schedule & weekly availability.
