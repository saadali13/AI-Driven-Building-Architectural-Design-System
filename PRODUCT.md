# ArchiCraft AI Studio — Product Context (`PRODUCT.md`)

## 1. Product Purpose & Core Job
ArchiCraft AI Studio is a residential architecture planning and cost-estimation platform tailored to Pakistani housing plots (Marla and Kanal dimensions such as 5 Marla `25' × 45'`, 7 Marla `30' × 55'`, 10 Marla `35' × 65'`, and 1 Kanal `50' × 90'`).

**Core workflow:**
1. **Requirements Brief** — Homeowners describe their home via Free-form Prompt (with AI Prompt Improve and Plot Image reading), Guided Form, or AI Interview.
2. **Mandatory Brief Review Gate** — Users inspect extracted plot dimensions, setbacks, room counts, and authority assumptions before generation.
3. **Synchronised Architectural Outputs** — Backend generates and serves:
   - **2D Technical Drawing Sheet** (`/api/design/plan-sheet` vector SVG with room overlays, furniture toggle, text scaling, and CAD SVG/PNG export)
   - **Front Elevation** (style variants)
   - **3D Model & Walkthrough** (`House3DViewer` via Three.js)
   - **PKR Cost & BOQ Breakdown** (grey structure materials, labour, finishing, contingency, and front-works allowance)
4. **Iterative Refinement & Collaboration** — Users refine existing versions (`EDIT_CURRENT`), generate new layout variations (`REGENERATE_COMPLETE`), browse version history, and share read-only workspaces with architects, contractors, or family members.

## 2. Target Users & Roles
| Role | Route Prefix | Primary Jobs |
| --- | --- | --- |
| **Homeowner** (`customer` / `homeowner`) | `/app/homeowner` | Create designs, inspect 2D/3D/elevation/cost outputs, refine layouts, share projects, hire verified professionals |
| **Architect** (`architect`) | `/app/architect` | Review shared homeowner plans, manage PCATP verification, publish marketplace listings, respond to client requests |
| **Contractor / Builder** (`contractor`) | `/app/contractor` | Inspect shared drawings, BOQs, materials, and labour estimates; manage verification and listings |
| **Marketplace Provider** (`provider`) | `/app/provider` | Offer residential services, handle client inquiries, maintain verification |
| **Administrator** (`admin`) | `/admin` | Monitor users, roles, projects, analytics, reports, templates, datasets, regulations, costs, AI telemetry, verifications, marketplace, moderation, and complaints |

## 3. Domain Constraints & Non-Negotiables
- **Concept Designs Only**: All generated floor plans, elevations, 3D models, and cost estimates are **concept designs for planning and discussion, not construction drawings**. They must be reviewed, adapted to site soil/structural conditions, and signed by a PCATP-registered architect or licensed engineer before construction.
- **Pakistani By-Laws & Units**: Plots and setbacks follow Pakistani residential authorities (LDA, CDA, DHA, Bahria) in feet/inches (`'-"`), square feet, Marla/Kanal, and PKR (`Rs`, `Lakh`, `Crore`).
- **Urdu & English Users**: User inputs, project titles, messages, and names may contain Urdu/Unicode text or long strings; UI must handle them cleanly without layout breakage or XSS (`dangerouslySetInnerHTML` on user/server text is forbidden).
- **Mobile & Desktop**: Must work smoothly on mobile (`390×844` with no horizontal overflow and ≥ 44px tap targets) as well as laptop (`1366×768`) and desktop (`1920×1080`).
- **Calm Data Screens**: Analytical and technical views (2D plan viewer, tables, BOQ/cost breakdowns, admin consoles) stay calm with zero decorative motion, respecting `prefers-reduced-motion`.
- **Security & Privacy**: Never expose secrets (`service_role`, API keys, DB URLs) in client source or `dist/`. Handle `401` by clearing session and redirecting to `/login`, `429` with retry countdowns, `503` with non-destructive retry banners, and `5xx` with clear error messaging.
