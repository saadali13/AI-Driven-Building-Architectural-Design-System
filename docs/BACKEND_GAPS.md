# ArchiCraft AI Studio — Backend Gap Register

All gaps are tracked against `C:\Users\m\OneDrive\Desktop\New folder\api_server.py` (audited 2026-11-25).

---

## Security Gaps (Authentication & Role Enforcement)

### GAP-001 — Authentication Endpoints (`/auth/login`, `/auth/signup`, `/auth/me`, `/auth/refresh`)
Priority: P0 (blocks production auth)   Type: SECURITY
Needed by: `src/auth/authService.ts`, `src/features/auth/LoginPage.tsx`, `src/features/auth/SignUpPage.tsx`
Proposed contract:
  POST /api/auth/login              body { email, password } → { access_token, user } (or httpOnly cookie)
  POST /api/auth/signup             body { name, email, phone, password, role, city, credentials? } → { user, verification_required }
  GET  /api/auth/me                 → { id, name, email, role, status, pcatp_number?, verified }
  POST /api/auth/refresh            → { access_token }
Frontend status: DEV AUTH active (`authService.ts` reads `localStorage` dev session; visible amber `DEV AUTH` badge rendered in all shells).

### GAP-002 — Password Reset & Email Verification Endpoints
Priority: P1   Type: SECURITY
Needed by: `src/features/auth/ForgotPasswordPage.tsx`, `ResetPasswordPage.tsx`, `VerifyEmailPage.tsx`
Proposed contract:
  POST /api/auth/forgot-password    body { email } → { ok: true }
  POST /api/auth/reset-password     body { token, new_password } → { ok: true }
  POST /api/auth/verify-email       body { token } → { verified: true }
  POST /api/auth/resend-verification body { email } → { ok: true }
Frontend status: Pages built with honest "Requires backend" state; no fake "email sent" message.

### GAP-003 — Missing Role & Ownership Enforcement on All Existing `api_server.py` Endpoints
Priority: P0   Type: SECURITY
Needed by: All authenticated endpoints in `src/services/apiService.ts`
Current state in `api_server.py`:
  - `GET /api/projects`, `POST /api/projects/save`, `POST /api/projects/delete`: No token check, no owner/assigned-user filtering.
  - `POST /api/generate`, `POST /api/generate_job`, `POST /api/regenerate`: No role check (anyone can trigger).
  - `POST /api/config/api-key`: No admin-only check.
  - `GET /api/templates`, `POST /api/cost-estimation`, `POST /api/export/*`, `GET /output/*`: No auth or project-access verification.
Proposed contract:
  Validate bearer/cookie session on every `/api/*` route (except `/api/status`, `/api/templates` public preview, and `/api/auth/*`) and enforce `ROLE_PERMISSIONS` + project ownership/assignment.
Frontend status: Frontend guards routes with `<ProtectedRoute>` and `<Can>`, but cannot enforce server security.

---

## Feature Gaps (MVP & Full Platform)

### GAP-004 — Generation Job Cancellation
Priority: P1   Type: FEATURE
Needed by: `src/features/new-design/` (Phase 3)
Proposed contract:
  POST /api/generate_cancel         body { job_id } → { cancelled: true }
Frontend status: Cancel button hidden/disabled with tooltip "Requires backend: POST /api/generate_cancel".

### GAP-005 — Save & Resume AI Interview Session
Priority: P1 (blocks AI Interview resume)   Type: FEATURE
Needed by: `src/features/new-design/interview` (Phase 3)
Proposed contract:
  POST  /api/briefs/interviews      → { interviewId }
  PATCH /api/briefs/interviews/{id} body { answers, currentQuestionId }
  GET   /api/briefs/interviews/{id} → { answers, progress, status }
Frontend status: Planned for Phase 3; currently interview runs in-memory only.

### GAP-006 — Design Brief Persistence & Approval Audit Record
Priority: P1   Type: FEATURE
Needed by: `src/features/brief-review/` (Phase 3)
Proposed contract:
  POST /api/projects/{id}/brief     body { raw_input, interview_answers, sections, compiled_prompt, approved_at }
  GET  /api/projects/{id}/brief     → { brief, status }
Frontend status: Interface planned for Phase 3; approval gate enforced in UI before calling `/api/generate_job`.

### GAP-007 — Architect Review, Pin Comments & Approval Workflow
Priority: P1   Type: FEATURE
Needed by: `src/features/architect/DesignReviewPage.tsx` (Phase 5)
Proposed contract:
  GET  /api/architect/reviews
  POST /api/projects/{id}/versions/{v}/review  body { decision: 'approve'|'request_changes'|'reject', summary, comments[] }
Frontend status: Planned for Phase 5 (local review comments labelled `DEV DATA`).

### GAP-008 — Contractor Construction Progress & BOQ Persistence
Priority: P2   Type: FEATURE
Needed by: `src/features/contractor/` (Phase 5+)
Proposed contract:
  GET  /api/contractor/projects
  POST /api/projects/{id}/progress  body { stage, percent, notes, attachments[] }
  POST /api/projects/{id}/change-requests body { reason, details }
Frontend status: Contractor shell shows "Planned" state with GAP-008 reference.

### GAP-009 — Professional Marketplace & Provider Listings
Priority: P2   Type: FEATURE
Needed by: `src/features/marketplace/`, `src/features/provider/`
Proposed contract:
  GET  /api/marketplace/professionals?category=&city=&q=
  GET  /api/marketplace/professionals/{id}
  POST /api/marketplace/requests    body { professional_id, project_id, scope, budget_pkr }
  POST /api/marketplace/quotations  body { request_id, items[], total_pkr, valid_until }
  POST /api/marketplace/consultations
Frontend status: Provider shell and Marketplace route show honest "Planned" state citing GAP-009.

### GAP-010 — Real-Time Messaging & Attachments
Priority: P2   Type: FEATURE
Needed by: `src/features/messages/`
Proposed contract:
  GET  /api/messages/conversations
  GET  /api/messages/conversations/{id}
  POST /api/messages/conversations/{id}/send  body { content, attachment? }
  WS   /ws/messages
Frontend status: Messaging nav links open honest "Planned" state citing GAP-010 (never fakes delivery).

### GAP-011 — Notifications Feed
Priority: P2   Type: FEATURE
Needed by: `src/features/notifications/`
Proposed contract:
  GET  /api/notifications
  POST /api/notifications/mark-read body { ids[] | 'all' }
Frontend status: Top-bar bell shows honest empty/planned state citing GAP-011.

### GAP-012 — Admin User Management, Verification Queue, Datasets, Regulations, AI Status & Audit Logs
Priority: P2   Type: FEATURE
Needed by: `src/features/admin/`
Proposed contract:
  GET  /api/admin/users, POST /api/admin/users/{id}/verify, POST /api/admin/users/{id}/status
  GET/POST /api/admin/templates, /api/admin/datasets, /api/admin/regulations, /api/admin/rates
  GET  /api/admin/ai-status, GET /api/admin/audit-logs, GET /api/admin/moderation
Frontend status: Admin shell built with "Planned" state pages citing GAP-012.

### GAP-013 — Public Statistics & Contact Form Submission
Priority: P3   Type: FEATURE
Needed by: `src/features/landing/` (`/`, `/contact`)
Proposed contract:
  GET  /api/public/stats            → { projects_count, templates_count, architects_count }
  POST /api/public/contact          body { name, email, phone, subject, message }
Frontend status: Statistics section hidden on Landing Page; Contact form submit disabled with "Requires backend: POST /api/public/contact".
