# Task R9c Report — Architect Pages (Validation Reports & Technical Documents)

## What Was Changed
- **Validation Reports (`frontend-v2/src/features/architect/ArchitectValidationPage.tsx`)**:
  - Built `/app/architect/validation` backed by `GET /api/r2/validation?filter=all|failed|unverified` with filter tabs (`All`, `Has a failed rule`, `Has unverified rules`).
  - Table shows design, authority/city, `"x of y met"`, verified count, failed rule names in red, and `"Download PDF"` button (existing `/api/export/pdf` export). Rows with `available: false` display their `reason` in grey.
  - Clicking an available row opens the existing R3h `RulesAppliedPanel` component (`frontend-v2/src/features/workspace/RulesAppliedPanel.tsx`) for that design.
- **Technical Documents (`frontend-v2/src/features/architect/ArchitectDocumentsPage.tsx`)**:
  - Built `/app/architect/documents` backed by `GET /api/r2/designs` and `GET /api/r2/vault?project_id=`.
  - Each design card provides `PDF set`, `DXF`, `SVG`, `PNG`, and `OBJ` export buttons (calling `/api/export/<fmt>` by `project_id`) plus vault file list (preview/icon, `Open`, `Delete` for own uploads) and file upload defaulting `kind` to `"drawing"` (`POST /api/r2/vault/upload`).
- **Sidebar & Exports (`frontend-v2/src/features/architect/ArchitectModulePages.tsx`, `frontend-v2/src/layouts/ArchitectLayout.tsx`)**:
  - Re-exported `ArchitectValidationPage` and `ArchitectDocumentsPage` from `ArchitectModulePages.tsx`.
  - Removed `comingSoon: true` from the `Validation Reports` / `Technical Documents` sidebar group in `ArchitectLayout.tsx` (renamed to `Reports & Documents`).

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 80 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (15 test files, 48 tests, exit 0).
- `python "...\scratch\take_r9c_shots.py"` (temporary local SQLite): **passed** (exit 0).

## Screenshots (`docs/handoff/r9c/`)
- `validation_reports.png` — Architect Validation Reports table (with `available=false` grey reason and `available=true` shared design) + expanded `RulesAppliedPanel`.
- `technical_documents.png` — Architect Technical Documents showing export buttons (`PDF set`, `DXF`, `SVG`, `PNG`, `OBJ`) and uploaded `lda_10marla_rules.png` (`drawing`).
- `homeowner_sees_architect_upload.png` — Homeowner Document Vault showing the `lda_10marla_rules.png` file uploaded by the architect (with `mine=false`, no delete button).

## Known Gaps / Decisions Needed
- None. No commit was made per instructions.
