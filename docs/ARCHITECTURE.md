# ArchiCraft AI Studio — Frontend Architecture (`frontend-v2`)

**Active App:** `C:\Users\m\OneDrive\Desktop\New folder\frontend-v2` (Vite dev server on `http://localhost:5174`)
**Read-Only Reference:** `C:\Users\m\OneDrive\Desktop\New folder\frontend` (kept untouched on `http://localhost:5173`; its `DashboardLayout` and `DashboardPage` are **deprecated** and not used in `frontend-v2`).

---

## 1. Folder Structure

```text
frontend-v2/src/
├── main.tsx                     # App entry
├── App.tsx                      # BrowserRouter + AuthProvider + all role routes
├── index.css                    # Tailwind v4 @theme tokens (ink-900, paper, line, accent, ...)
├── types/
│   └── index.ts                 # Shared domain types (User, UserRole incl. 'provider', Project)
├── auth/
│   ├── permissions.ts           # Single source of truth: PERMISSIONS & ROLE_PERMISSIONS
│   ├── authService.ts           # Reads/updates user via Dev Auth (switchable to /api/auth/* later)
│   ├── AuthProvider.tsx         # React context + dev role switcher
│   ├── ProtectedRoute.tsx       # Route guard (role + permissions → /403 or /login)
│   └── Can.tsx                  # Component-level <Can permission="..."> & usePermission()
├── domain/
│   ├── projectStatus.ts         # 14-state lifecycle machine, labels, badges, transitions per role
│   ├── units.ts                 # ft-in <-> decimal, Marla by society (225 default, configurable)
│   └── currency.ts              # PKR formatter with South Asian lakh/crore grouping
├── design-system/
│   ├── Button.tsx, Input.tsx, Select.tsx, Card.tsx, Badge.tsx
│   ├── Modal.tsx, ConfirmDialog.tsx, Tabs.tsx, Tooltip.tsx, Toast.tsx
│   ├── EmptyState.tsx, Skeleton.tsx, PageHeader.tsx, StatCard.tsx, Stepper.tsx
│   ├── DevDataBadge.tsx, DevAuthBadge.tsx
│   └── index.ts
├── layouts/
│   ├── PublicLayout.tsx         # Sticky nav, architectural grid motif, footer
│   ├── AuthLayout.tsx           # Split screen: form card + navy architectural panel
│   ├── RoleAppShell.tsx         # Shared 5-role shell (collapsible sidebar, topbar, DEV AUTH badge)
│   ├── HomeownerLayout.tsx      # Homeowner sidebar & shell
│   ├── ArchitectLayout.tsx      # Architect sidebar & shell
│   ├── ContractorLayout.tsx     # Contractor sidebar & shell
│   ├── ProviderLayout.tsx       # Marketplace Provider sidebar & shell
│   └── AdminLayout.tsx          # Administrator sidebar & shell
├── services/
│   └── apiService.ts            # Copied from frontend/src/services/apiService.ts
├── components/architectural/
│   ├── House3DViewer.tsx        # Copied from frontend (Three.js + walkthrough)
│   ├── DesignAssistantPanel.tsx # Copied from frontend
│   ├── DesignCostPanel.tsx      # Copied from frontend
│   └── RagTracePanel.tsx        # Copied from frontend
└── features/
    ├── landing/                 # LandingPage, ContactPage, Legal/Support stubs
    ├── auth/                    # LoginPage, SignUpPage (4-step), Forgot/Reset/Verify/Pending, 403, 404
    ├── homeowner/               # HomeownerDashboardPage (Phase 2), NewDesign/Projects (Phase 3)
    ├── architect/               # ArchitectDashboardPage (Phase 2), Review (Phase 5)
    ├── contractor/              # ContractorDashboardPage (Phase 2)
    ├── provider/                # ProviderDashboardPage (Phase 2)
    ├── admin/                   # AdminDashboardPage (Phase 2)
    └── shared/                  # PlannedPage (honest "Planned — Phase N" + GAP id)
```

---

## 2. Route Map

| Route Prefix | Layout | Guard | Notes |
| :--- | :--- | :--- | :--- |
| `/`, `/features`, `/how-it-works`, `/gallery`, `/templates`, `/marketplace`, `/about`, `/contact`, `/privacy`, `/terms`, `/support` | `PublicLayout` | Public | Landing & public info |
| `/login`, `/signup`, `/forgot-password`, `/reset-password`, `/verify-email` | `AuthLayout` | Public | Dev Auth UI |
| `/pending-verification` | `AuthLayout` | Authenticated | Pending professional status |
| `/403` | Minimal | Any | Access Denied + "Go to my dashboard" |
| `/app/homeowner/*` | `HomeownerLayout` | `role="customer"` | Homeowner workspace |
| `/app/architect/*` | `ArchitectLayout` | `role="architect"` | Architect workspace |
| `/app/contractor/*` | `ContractorLayout` | `role="contractor"` | Contractor workspace |
| `/app/provider/*` | `ProviderLayout` | `role="provider"` | Provider workspace |
| `/app/admin/*` | `AdminLayout` | `role="admin"` | Admin workspace |
| `/app/dashboard`, `/app/designs/new`, legacy `/app/*` | Redirect | Authenticated | Redirects to active role's equivalent |
| `*` | Minimal | Any | `404 Not Found` |

---

## 3. Backend Endpoint → Service Map (`api_server.py`)

| Endpoint | Method | Service Function (`apiService.ts`) | Used By (Phase) | Auth / Role Check |
| :--- | :--- | :--- | :--- | :--- |
| `/api/status` | GET | `getStatus()` | System status / New Design (Phase 3) | None |
| `/api/brief/read` | POST | `readBrief(prompt)` | Prompt Extraction panel (Phase 3) | None (GAP-003) |
| `/api/brief/interview` | POST | `interviewBrief(payload)` | AI Interview (Phase 3) | None (GAP-003) |
| `/api/generate_job` | POST | `startGenerateJob(payload)` | Brief Approval → Generate (Phase 3) | None (GAP-003) |
| `/api/generate_status` | GET | `getGenerateStatus(jobId)` | Generation Progress poller (Phase 3) | None (GAP-003) |
| `/api/generate` | POST | `generateDesign(payload)` | Sync fallback (Phase 3) | None (GAP-003) |
| `/api/regenerate` | POST | `regenerateDesign` / `regenerateWithImprovement` | `DesignAssistantPanel` (Phase 4) | None (GAP-003) |
| `/api/elevation` | GET | Planned wrapper in Phase 4 | Elevation style switcher (Phase 4) | None (GAP-003) |
| `/api/design/style` | POST | Planned wrapper in Phase 4 | Style swap (Phase 4) | None (GAP-003) |
| `/api/projects`, `/api/projects/save` | GET / POST | `getProjects()`, `saveProject()` | My Projects (Phase 3) | None (GAP-003) |
| `/api/projects/delete` | POST | Planned wrapper in Phase 3 | My Projects delete (Phase 3) | None (GAP-003) |
| `/api/templates` | GET | `getTemplates()` | Templates (Phase 5) | None |
| `/api/cost-estimation`, `/api/cost/estimate` | POST | `calculateCost()` | Cost Estimation (Phase 4) | None (GAP-003) |
| `/api/export/{dxf,svg,obj,pdf,png,blend}` | POST | `exportFile()` | Workspace exports (Phase 4) | None (GAP-003) |
| `/output/...` | GET | Direct URL | 2D / Elevation / `House3DViewer` (Phase 4) | None |

---

## 4. Authentication Approach

- **Current (Dev Auth — MVP Week):** `src/auth/authService.ts` wraps the `localStorage` dev session (`archicraft_v2_dev_auth`) and supports switching between the 5 demo accounts (Homeowner, Architect, Contractor, Provider, Admin) on `/login` and `/signup`. Every authenticated shell displays a visible amber **`DEV AUTH — no backend authentication`** badge.
- **Target (Post-MVP Backend Auth):** Swap `authService.ts` to call `/api/auth/login`, `/api/auth/signup`, `/api/auth/me`, and `/api/auth/refresh` (logged as **GAP-001** in `docs/BACKEND_GAPS.md`) without changing `ProtectedRoute`, `<Can>`, `permissions.ts`, or any role shell.
