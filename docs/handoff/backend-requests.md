# Backend Requests (Missing Endpoints)

The following pages previously displayed demo data and now show empty states or real project/contract data until these backend endpoints are added:

1. **`GET /api/pro/validation_reports`**
   - **Used by**: `ArchitectValidationPage` (`/app/architect/validation`)
   - **Needed shape**: `{ success: true, items: [{ id, project_id, project_title, authority, result, summary, checked_at }] }`
2. **`GET /api/bylaws`**
   - **Used by**: `ArchitectRegulationsPage` (`/app/architect/regulations`)
   - **Needed shape**: `{ success: true, items: [{ id, authority, plot_band, front_ft, rear_ft, side_ft, max_height_ft, source }] }`
3. **`GET /api/pro/documents`**
   - **Used by**: `ArchitectDocumentsPage` (`/app/architect/documents`), `ContractorDocumentsPage` (`/app/contractor/documents`)
   - **Needed shape**: `{ success: true, items: [{ id, name, kind, size_bytes, url, updated_at }] }`
4. **`GET /api/admin/pro_jobs`** - DONE by Claude 10 Dec 2026 (store/admin_api.py pro_jobs_list, tests/test_admin_pro_jobs.py). Filters: status, q, page, page_size. Also returns lowest_bid, owner_email_masked, status_counts.
   - **Used by**: `AdminProjectsPage` (`/admin/projects?tab=pro_jobs`)
   - **Needed shape**: `{ success: true, items: [{ id, title, kind, city, plot_size, budget_min, budget_max, status, owner_name, bids_count, bids: [...], created_at }] }` (currently falls back to `GET /api/pro/jobs`, which returns open jobs only).
