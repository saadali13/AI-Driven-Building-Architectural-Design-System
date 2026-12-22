# Task Report: F3 — AI Visualisation Button

## What Changed
- **`frontend-v2/src/features/workspace/AiVisualisationCard.tsx`**:
  - Added `AiVisualisationCard` calling `POST /api/design/photoreal` via `secureFetch` (`{"project_id", "kind": "elevation" | "3d", "regenerate": boolean}`).
  - Automatically triggers once per `projectId + kind` when opening the Elevation or 3D tab, and also on `"AI visualisation"` / `"Try again"` (`regenerate: true`).
  - Displays a `<Skeleton>` with `"Creating a realistic picture, 10-40 seconds"` while waiting.
  - On success: renders the permanent chip `"AI visualisation - for ideas only; the drawings are the design"`, a before/after comparison slider (when `beforeImageUrl` is provided), `"Download"`, and `"Try again"`.
  - Error handling: shows the server's `error` text; when `quota_problem === true` or `key_problem === true`, shows `"AI pictures are not available right now"` to normal users and the real server `error` message to `admin` users.
- **`frontend-v2/src/features/workspace/ElevationWorkspacePanel.tsx`** & **`frontend-v2/src/features/workspace/DesignWorkspacePage.tsx`**:
  - Wired `AiVisualisationCard` into the Front Elevation tab (`kind="elevation"`, passing `elevationUrl` for the before/after slider) and the 3D tab (`kind="3d"`).
- **`frontend-v2/src/__tests__/ai_visualisation.test.tsx`**:
  - Added Vitest tests covering auto-trigger + loading skeleton, success chip/slider/download/`regenerate: true` retry, and `quota_problem=true` message masking for normal users vs. full error text for admins.

## Commands & Test Results
- `npm --prefix frontend-v2 run build` -> **passed**
- `npm --prefix frontend-v2 run lint` -> **passed** (0 errors, 56 pre-existing warnings)
- `npm --prefix frontend-v2 test -- --pool=threads` -> **12 test files passed (44 tests)**
