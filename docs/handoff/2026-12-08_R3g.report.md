# Task R3g Report — Admin 2FA Message, Workspace Export Menu & Pro Earnings

## Files Changed
- `frontend-v2/src/features/admin/adminApi.ts`:
  - Added `twoFactorRequired?: boolean` to `AdminApiError` and populated it from `body?.two_factor_required` on `403` responses.
- `frontend-v2/src/features/admin/components/NotEnabledState.tsx`:
  - Added `TwoFactorRequiredState` and rendered it in `AdminStateGate` when `query.error?.twoFactorRequired` is true (instead of "Access denied"). Displays: `"Two-step sign-in needed: administrators must sign in with an authenticator code. Set it up in Settings > Security, then sign out and sign in again."` with a button linking to `/admin/security`.
- `frontend-v2/src/features/account/SettingsPage.tsx` & `frontend-v2/src/App.tsx`:
  - Added optional `defaultTab` prop to `SettingsPage` and wired `<Route path="security" element={<SettingsPage defaultTab="security" />} />` under `/admin`.
- `frontend-v2/src/layouts/WorkspaceLayout.tsx`:
  - Updated `EXPORT_FORMATS` labels to: `Drawing set (PDF)`, `Plan sheet (PNG)`, `Vector plans (SVG)`, `AutoCAD plans + front elevation (DXF)`, `3D model (OBJ, zip)`, and `3D model for Blender (zip)`; widened desktop dropdown to `w-72`.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 71 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (14 test files, 47 tests, exit 0).
- `python "...\scratch\take_r3g_shots.py"`: **passed** (exit 0).

## Export Verification (1 Kanal & 5 Marla)
- **1 Kanal (`archi_50x90_modern_con_0adf02`)**:
  - PDF (`archi_50x90_modern_con_0adf02_drawings.pdf`): `3,526,648` bytes
  - PNG (`archi_50x90_modern_con_0adf02_plans.png`): `867,353` bytes
  - SVG (`archi_50x90_modern_con_0adf02_plans.svg`): `2,283,802` bytes
  - DXF (`archi_50x90_modern_con_0adf02_plans.dxf`): `253,777` bytes
  - OBJ (`archi_50x90_modern_con_0adf02_3d_obj.zip`): `70,766` bytes
  - BLEND (`archi_50x90_modern_con_0adf02_3d_blend.zip`): `71,205` bytes
- **5 Marla (`archi_25x45_modern_con_561840`)**:
  - PDF (`archi_25x45_modern_con_561840_drawings.pdf`): `3,143,638` bytes
  - PNG (`archi_25x45_modern_con_561840_plans.png`): `617,740` bytes
  - SVG (`archi_25x45_modern_con_561840_plans.svg`): `1,056,223` bytes
  - DXF (`archi_25x45_modern_con_561840_plans.dxf`): `168,085` bytes
  - OBJ (`archi_25x45_modern_con_561840_3d_obj.zip`): `36,052` bytes
  - BLEND (`archi_25x45_modern_con_561840_3d_blend.zip`): `36,497` bytes

## Screenshots (`docs/handoff/r3g/`)
- `export_menu_1kanal.png`, `export_notice_1kanal.png` — Export dropdown labels and post-download size banner.
- `admin_2fa_required.png` — Admin 403 (`two_factor_required: true`) showing 2FA setup guidance and `/admin/security` button.
- `architect_overview.png`, `architect_earnings.png`, `contractor_overview.png`, `contractor_earnings.png` — Clean render on local SQLite with zero 500 errors.

## Known Gaps / Decisions Needed
- Architect/Contractor Overview & Earnings were verified against a temporary local SQLite database per the ground rule ("Never run tests against Neon"); please re-check those two pages once on live Neon if needed.
