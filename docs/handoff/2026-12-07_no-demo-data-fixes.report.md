# No-Demo-Data Fixes Report

**Date:** 2026-12-07
**Report:** `docs/handoff/2026-12-07_no-demo-data-fixes.report.md`
**Screenshots:** `docs/handoff/no-demo-data-fixes/`

## Changes Made
1. **Gallery blank cards (`1kc`, `2k`)**: Removed `loading="lazy"` from gallery card images in `GalleryPage` (`frontend-v2/src/features/landing/PublicInfoPages.tsx`) and `HouseGallery` (`frontend-v2/src/features/landing/LandingSections.tsx`), keeping the `photo3d` → `view3d` fallback. In the screenshot script, scrolled to bottom and awaited `img.complete && img.naturalWidth > 0` plus `img.decode()` so all 8 cards render cleanly in full-page captures.
2. **Duplicate `"1 Kanal"` filter chip**: Built filter chips in `GalleryPage` from unique `item.plot` values (`Set`), and filtered cards by `item.plot === plotFilter`, so `"1 Kanal"` appears once and displays both 1 Kanal houses (`1k` and `1kc`).
3. **Hard-coded gallery prices**: Removed `GALLERY_COST` from `GalleryPage` and `HouseGallery`. Cards now render `formatCrore(Number(cost_pkr))` only when `cost_pkr` is present on the manifest item, and nothing otherwise.
4. **Gallery subtitle**: Updated subtitle in both `GalleryPage` and `HouseGallery` to:
   `"5 Marla to 2 Kanal designs straight from the engine: floor plans, front elevation, 3D views and AI visualisations."`
5. **User-facing empty-state wording**: Removed `"endpoint"`, `"API"`, and `"backend"` phrasing from empty states in:
   - `ArchitectRegulationsPage` (`frontend-v2/src/features/architect/ArchitectModulePages.tsx`): `"Bylaw tables are coming soon. Open a client design to see its authority check."`
   - `ArchitectValidationPage` (`frontend-v2/src/features/architect/ArchitectModulePages.tsx`): `"Validation reports are coming soon. Open a client design in 2D Plans to check its geometry, OTS, and setbacks."`
   - `BillingPlansPage` (`frontend-v2/src/features/homeowner/HomeownerModulePages.tsx`): `"Safepay checkout (cards, JazzCash, Easypaisa) is coming soon."`
   - Verified `ArchitectDocumentsPage` and `ContractorDocumentsPage` already had clean user-facing empty states.

## Verification
- **Build**: `npm --prefix frontend-v2 run build` (`tsc -b && vite build`) — **passed** (exit code 0).
- **Lint**: `npm --prefix frontend-v2 run lint` (`oxlint`) — **passed** (0 errors, 59 pre-existing warnings).
- **Vitest**: `npm --prefix frontend-v2 test -- --pool=threads` — **13 test files passed, 45 tests passed** (note: Vitest exited with code 1 in the sandbox due to `EPERM: operation not permitted, open 'C:\Users\m\package.json'` while probing parent `package.json` outside the workspace, after all 13 test files and 45 tests passed).

## Screenshots (`docs/handoff/no-demo-data-fixes/`)
- `gallery_all.png` — `/gallery` full-page with all 8 cards loaded (including `1kc` and `2k`), deduplicated `"1 Kanal"` chip, updated subtitle, no hard-coded prices.
- `gallery_1_kanal.png` — `/gallery` with `"1 Kanal"` selected, showing both 1 Kanal designs.
- `architect_regulations.png` — Regulations empty state.
- `architect_validation.png` — Validation empty state.
- `architect_documents.png` — Architect Documents empty state.
- `contractor_documents.png` — Contractor Documents empty state.
- `homeowner_billing.png` — Homeowner Billing & Plans empty state.
