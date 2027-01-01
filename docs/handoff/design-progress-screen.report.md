# Task R4 (F4) Report — Generation Progress Screen

## Files Changed
- `frontend-v2/src/features/homeowner/GenerationProgressCard.tsx` (new):
  - Added `GENERATION_STAGES` in order: `Reading brief`, `Checking bylaws`, `Planning layouts`, `Drawing plans`, `Elevation and 3D`, `Cost`.
  - Added `resolveGenerationStageIndex(status)` mapping `/api/generate_status` (`status`, `events`, `stage`, `progress`) to the active stage index (`0..5`, or `6` when `completed`).
  - Added `GenerationProgressCard` showing the 6 ordered stages (`Done` / `In progress` with live detail text / `Pending`), `Elapsed <time>`, overall progress bar, refresh-safe note, and disabled `Cancel` button (replacing the single spinner).
- `frontend-v2/src/features/homeowner/NewDesignPage.tsx` (CRLF preserved, 1574 CRLF):
  - Wired `jobStageIndex` (monotonic `Math.max` per poll, reset on job start/resume) and replaced the single-spinner generating card with `GenerationProgressCard`.
  - Removed unused `Tooltip` import.
  - Did **not** add a "Flip plan" button (backend `POST /api/design/flip` does not exist).
- `frontend-v2/src/__tests__/generation_progress.test.tsx` (new):
  - Added 2 Vitest unit tests covering `/api/generate_status` stage mapping and ordered stage rendering + elapsed time + absence of Flip button.

## Commands Run & Test Results
- `npm --prefix frontend-v2 run build` (`tsc -b && vite build`): **passed** (exit 0).
- `npm --prefix frontend-v2 run lint` (`oxlint`): **passed** (0 errors, 70 pre-existing warnings).
- `npm --prefix frontend-v2 test -- --pool=threads` (unsandboxed): **passed** (14 test files, 47 tests, exit 0).
- `python "...\scratch\take_f4_shot.py"`: **passed** (exit 0), capturing `docs/handoff/f4-progress/progress_screen.png`.

## Screenshots (`docs/handoff/f4-progress/`)
- `progress_screen.png`: `NewDesignPage` generating state with `/api/generate_status` mocked at `room_zoning` (45%, `Elapsed 00:24`).

## Known Gaps / Decisions Needed
- None. `POST /api/design/flip` is not present in the backend, so no Flip plan button was added per F4 instructions.
