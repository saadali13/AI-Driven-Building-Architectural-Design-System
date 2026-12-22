# ArchiCraft AI — Viva & Demo Runbook

## 1. Check the Hosted Site (Docker on Oracle / Azure)
1. Open the hosted HTTPS URL (e.g. `https://<your-domain>.duckdns.org`) and confirm the padlock icon is present and `/api/config/public` returns `200 OK`.
2. Over SSH on the VM (`deploy/DEPLOY.md`), verify both containers are running:
   ```bash
   cd ~/archicraft
   docker compose -f deploy/docker-compose.yml ps
   docker compose -f deploy/docker-compose.yml logs --tail=30 api
   ```
3. Confirm database connectivity on the server:
   ```bash
   docker compose -f deploy/docker-compose.yml exec api python -m store.admin db-check
   ```

## 2. Demo Accounts (No Passwords Stored Here)
Use the pre-seeded demo accounts for each role (retrieve passwords from your password manager / `.env` notes, never commit them):
- **Homeowner**: `ayesha.khan@home.pk` (or `demo-homeowner@archicraft.local`) — New Design, 2D/Elevation/3D Workspace, Budget Planner, Document Vault, Construction Tracker, Billing & Plans.
- **Architect (PCATP Verified)**: `tariq.architect@studio.pk` — Find Work, Clients & Contracts, Design Reviews, Validation Reports, Technical Documents, Bylaw Tools.
- **Contractor (PEC Verified)**: `usman.builder@build.pk` — Find Work, Sites & Site Reports, Team & Equipment, Material & Labour Prices, Quotations / BOQ.
- **Admin (Super Admin + 2FA)**: `admin@archicraft.local` — Overview & Needs Attention, Architect/Contractor Verification Queue, Project Monitoring (`Jobs & Bids`), Building Regulations, AI Services, Audit Logs.

## 3. Five Demo Prompts & Expected Times
Run these in **New Design** (`/app/homeowner/new-design`) using the **Prompt** or **Guided** flow:

| # | Plot & Style | Sample Prompt | Expected Time |
|---|---|---|---|
| 1 | **5 Marla (25×45)** Modern | `5 marla 25x45 modern house in LDA Lahore, 3 bedrooms with attached baths, car porch, drawing room, TV lounge, kitchen, mumty` | ~25–40 s |
| 2 | **7 Marla (30×55)** Spanish | `7 marla 30x55 Spanish style house in Bahria Town, 4 bedrooms, double height porch, open kitchen, rear lawn, terrace` | ~30–45 s |
| 3 | **10 Marla (35×65)** Modern | `10 marla 35x65 modern corner plot in DHA Lahore, 4 bedrooms, dirty kitchen, double car porch, servant quarter, rear lawn` | ~35–50 s |
| 4 | **1 Kanal (50×90)** Modern | `1 kanal 50x90 modern house in CDA Islamabad, 5 bedrooms, double kitchen with dirty kitchen and pantry, lounge, formal dining, 2 car porch` | ~40–60 s |
| 5 | **2 Kanal (75×120)** Classical | `2 kanal 75x120 classical villa in DHA, 6 bedrooms, grand foyer, double kitchen, study, terrace, servant block, landscaped front lawn` | ~45–65 s |

## 4. Fallback: Run Locally with `start_all.ps1`
If the cloud VM is unreachable or slow during the viva:
1. Open PowerShell in the project root (`C:\Users\m\OneDrive\Desktop\New folder`).
2. Run:
   ```powershell
   .\start_all.ps1
   ```
3. Open `http://localhost:5173` (or `http://localhost:5174`) in Chrome.
4. Keep 2–3 pre-generated designs in **My Projects** (`/app/homeowner/projects`) ready to open immediately for 2D, Elevation, 3D Walkthrough, Rules Applied, and Cost & BOQ demos.

## 5. If Gemini Quota Runs Out During the Viva
1. **Brief & Layout Generation**: The deterministic bylaw & geometric spatial solver still works without Gemini — switch to **Guided** mode on New Design (plot size, authority, rooms) or open a pre-generated design in **My Projects**.
2. **AI Visualisation (Photoreal)**: Cached AI renders load instantly (`cached_only: true`) without spending quota; avoid clicking `Try again` (`regenerate: true`) on pre-rendered designs.
3. **Admin AI Switch**: If you have a backup Anthropic/Claude or secondary Gemini key configured in `.env`, open **Admin → AI Services** (`/admin/ai`) to switch the active brief-reading provider or test connection latency live.
