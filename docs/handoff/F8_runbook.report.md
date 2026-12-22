# Task R8 Report — Viva & Demo Runbook (F8)

## What Changed
- Created [DEMO_RUNBOOK.md](file:///c:/Users/m/OneDrive/Desktop/New%20folder/docs/DEMO_RUNBOOK.md) covering:
  - Hosted Docker deployment health checks (`deploy/DEPLOY.md`, `docker compose ps`, `store.admin db-check`).
  - Demo accounts per role (`homeowner`, `architect`, `contractor`, `admin`) with zero passwords stored in the file.
  - 5 demo prompts (`5 Marla`, `7 Marla Spanish`, `10 Marla`, `1 Kanal`, `2 Kanal`) with expected generation times.
  - Local fallback instructions using `start_all.ps1` and pre-generated projects.
  - Gemini quota exhaustion mitigation (Guided mode deterministic solver, cached-only photoreal renders, Admin AI provider switch).

## Verification
- Verified referenced paths (`deploy/DEPLOY.md`, `start_all.ps1`, `/app/homeowner/new-design`, `/admin/ai`) match the current repository.
