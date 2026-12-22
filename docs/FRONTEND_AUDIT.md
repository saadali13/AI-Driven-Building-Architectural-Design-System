# ArchiCraft AI Studio — Frontend & Backend Contract Audit (Phase 1)

**Audit Date:** 2026-11-25
**Workspace:** `C:\Users\m\OneDrive\Desktop\New folder`
**Active Frontend:** `C:\Users\m\OneDrive\Desktop\New folder\frontend`
**Backend Server:** `C:\Users\m\OneDrive\Desktop\New folder\api_server.py` (`ThreadingHTTPServer` on `http://127.0.0.1:8000`)

---

## 1. Frontend Workspace Verification & Tooling

- **Active Frontend Confirmation:** `C:\Users\m\OneDrive\Desktop\New folder\frontend` is the only active frontend in the workspace.
  - `web/` directory exists in workspace root but is empty.
  - No `archai_frontend` folder exists on Desktop or inside `New folder`.
- **Vite Proxy (`frontend/vite.config.ts`):** Proxies `/api`, `/references`, `/generate_from_reference`, `/regenerate`, `/undo`, `/redo`, `/designs`, `/export`, `/output`, `/outputs` to `http://127.0.0.1:8000`.
- **Package Stack (`frontend/package.json`):**
  - React `^19.3.1`, React DOM `^19.3.1`, React Router DOM `^7.18.4`
  - Vite `^8.3.5`, TypeScript `~7.0.2`, Tailwind CSS `^4.3.3` (`@tailwindcss/vite`)
  - `three` `^0.172.0` (`@types/three` `^0.172.0`)
  - `lucide-react` `^1.62.0`
  - `@supabase/supabase-js` `^2.118.0`
  - Linter: `oxlint` `^1.89.0`
  - **Missing from `package.json`:** No test runner (`vitest`, `@testing-library/react`, `playwright`), no `recharts`, no `react-hook-form` / `zod`, no `@tanstack/react-query`.

---

## 2. Git Status & Pre-Existing Uncommitted Changes

Running `git status --short` in `C:\Users\m\OneDrive\Desktop\New folder` shows uncommitted modifications and untracked files across both backend and frontend:
- **Modified frontend files:** `frontend/package.json`, `frontend/src/App.tsx`, `frontend/src/components/architectural/workspace/ArchitecturalCanvas.tsx`, `FloorPlanWorkspace.tsx`, `types.ts`, `frontend/src/pages/cost/CostEstimationPage.tsx`, `DesignDetailsPage.tsx`, `NewDesignPage.tsx`, `frontend/src/services/apiService.ts`, `costEstimatorService.ts`, `frontend/src/types/index.ts`.
- **Untracked frontend files:**
  - Reusable backend-connected components (added by recent backend integration): `House3DViewer.tsx`, `DesignAssistantPanel.tsx`, `DesignCostPanel.tsx`, `RagTracePanel.tsx`, `WorkspacePreviewPage.tsx`.
  - Earlier Nov 20 draft files (not yet wired into `App.tsx`): `src/components/architectural/input/{PromptBasedInput,ConversationalInterview,MandatoryPromptCompiler}.tsx`, `src/context/{ChatContext,MarketplaceContext}.tsx`, `src/services/{chatService,marketplaceService,savedDesignsService}.ts`.

**Recommendation:** Commit or create a backup branch before starting Phase 2.

---

## 3. Baseline Build & Lint Output

### `npm run build` (`tsc -b && vite build`) — **PASSED**
- 2056 modules transformed, built in 14.74s.
- Output: `dist/assets/index-BS1fZeNP.css` (80.49 kB), `dist/assets/index-BkDMoSBq.js` (1,623.50 kB).

### `npm run lint` (`oxlint`) — **FAILED (2 errors, 291 warnings)**
- **2 Errors** in `src/pages/public/WorkspacePreviewPage.tsx`:
  - Line 13: `react-hooks(rules-of-hooks)`: `useState` called conditionally.
  - Line 15: `react-hooks(rules-of-hooks)`: `useEffect` called conditionally.
- **291 Warnings** across `costEstimatorService.ts`, `NewDesignPage.tsx`, etc. (`no-unused-vars`, `exhaustive-deps`, `set-state-in-effect`).

---

## 4. Existing Routes, Roles & Components

### Existing User Roles (`src/types/index.ts`, `src/context/AuthContext.tsx`)
- 4 roles defined: `'customer' | 'architect' | 'admin' | 'contractor'`.
- **Missing role:** `'provider'` (Marketplace Service Provider) is not yet defined.
- **Security gap:** `AuthContext.tsx` uses `localStorage` (`archicraft_user_auth`) and `INITIAL_USERS` from `mockData.ts`. There is no backend `/auth/me`, `/auth/login`, or `/auth/signup` endpoint.
- **Shell separation gap:** All 4 roles currently share `DashboardLayout.tsx` and `DashboardPage.tsx` (which branches on `currentUser?.role`), rather than 5 independent role shells and `/app/{role}/...` route prefixes.

### Existing Reusable Architectural Components (`src/components/architectural/`)
1. `House3DViewer.tsx` — Three.js 3D model + WASD/stair walkthrough built from backend `scene3d_url`.
2. `DesignAssistantPanel.tsx` — "Change this design" panel wired to `/api/regenerate` (`{ plan_id, choice }` and free-text edits/error reports).
3. `DesignCostPanel.tsx` — Renders `design_cost` from backend (`summary`, `boq[]` with `rate_source`, `cross_check`).
4. `RagTracePanel.tsx` — Renders `layout_intent`, `rag_context`, `llm_rag` ("How this design was made").
5. `FloorPlanViewer.tsx`, `ElevationViewer.tsx`, `GuidedInterview.tsx`, `DesignScriptPanel.tsx`, `ArchitecturalPlanCanvas.tsx`.
6. `workspace/` (`FloorPlanWorkspace.tsx`, `ArchitecturalCanvas.tsx`, `LeftToolPanel.tsx`, `PropertiesPanel.tsx`, `WorkspaceToolbar.tsx`, `FloorSelector.tsx`, `StatusBar.tsx`).

---

## 5. Backend Endpoint Map (`api_server.py`)

Inspected `do_GET` (lines 1408–1599+) and `do_POST` (lines 1644–2400+) in `C:\Users\m\OneDrive\Desktop\New folder\api_server.py`. **There is no OpenAPI/Swagger endpoint.**

| Endpoint | Method | Purpose in `api_server.py` | Called in `apiService.ts`? | Auth / Role Check |
| :--- | :--- | :--- | :--- | :--- |
| `/api/status` | GET | Backend health, Blender & CAD readiness | Yes (`getStatus`) | None |
| `/api/templates` | GET | Architectural templates list | Yes (`getTemplates`) | None |
| `/api/projects` | GET | Load saved projects (`saved_projects.json`) | Yes (`getProjects`) | None |
| `/api/projects/save` | POST | Save project to `saved_projects.json` | Yes (`saveProject`) | None |
| `/api/projects/delete` | POST | Delete saved project | **No** (missing in `apiService.ts`) | None |
| `/api/brief/read` | POST | Parse prompt → plot, storeys, rooms, conflicts | Yes (`readBrief`) | None |
| `/api/brief/interview` | POST | Conversational architect interview | Yes (`interviewBrief`) | None |
| `/api/generate_job` | POST | Start async generation → `{job_id}` | Yes (`startGenerateJob`) | None |
| `/api/generate_status` | GET | Poll job status (`?job_id=`) | Yes (`getGenerateStatus`) | None |
| `/api/generate` | POST | Synchronous generation (fallback) | Yes (`generateDesign`) | None |
| `/api/regenerate` | POST | Edit current / answer choice / new layout | Yes (`regenerateDesign`, `regenerateWithImprovement`) | None |
| `/api/elevation` | GET | Front elevation in another style (`?project_id=&style=`) | **No** (missing in `apiService.ts`) | None |
| `/api/design/style` | POST | Swap facade/3D style without changing plan | **No** (missing in `apiService.ts`) | None |
| `/api/explain_rule` | GET | Explain a retrieved bylaw/design rule | **No** | None |
| `/api/cost/estimate` | POST | Cost estimation | Yes (`/api/cost-estimation` used) | None |
| `/api/cost-estimation` | POST | Cost estimation (BOQ) | Yes (`calculateCost`) | None |
| `/api/gemini/market-rates` | POST | Fetch market material rates | Yes (`fetchGeminiMarketRates`) | None |
| `/api/config/api-key` | POST | Save Gemini API key | Yes (`saveApiKey`) | None |
| `/api/script/run`, `/api/script/converse` | POST | ArchiScript execution & chat | Yes (`runDesignScript`, `converseDesignScript`) | None |
| `/api/export/{dxf,svg,obj,pdf,png,blend}` | POST | Export CAD/3D/image files | Yes (`exportFile`) | None |
| `/api/export/status` | GET | Check export file readiness | **No** | None |
| `/output/...` | GET | Serve generated 2D/3D/elevation files | Yes (image/scene URLs) | None |

---

## 6. Key Gaps Identified for MVP & Full Spec

1. **Auth & Security (P0 — `SECURITY`):** No `/auth/login`, `/auth/signup`, `/auth/me`, or role enforcement in `api_server.py`. Frontend must use `DEV AUTH` badge + centralized `src/auth/permissions.ts` + `ProtectedRoute` + `Can`.
2. **Design System Tokens:** `src/index.css` currently uses `#23483D` / `#F7F7F2` instead of Part 4.1 tokens (`#0F1B2D` ink-900, `#FAF8F4` paper, `#0E7C86` accent, `#E5E2DC` line).
3. **5 Separate Role Shells:** Need `HomeownerLayout`, `ArchitectLayout`, `ContractorLayout`, `ProviderLayout`, `AdminLayout` with `/app/{role}/...` routes and `403`/`404` handling.
4. **Workspace Integration:** `NewDesignPage.tsx` (166 KB monolith) handles generation; need clean `WorkspaceLayout` and `DesignBrief` approval gate before calling `/api/generate_job`.
5. **Missing Backend Domains (to document in `docs/BACKEND_GAPS.md`):** Auth endpoints, Marketplace, Real-time Messaging, Contractor Construction Progress, Admin Datasets/Regulations/Audit persistence, Interview session save/resume endpoint.
