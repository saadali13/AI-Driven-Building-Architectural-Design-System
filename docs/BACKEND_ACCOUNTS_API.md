# Backend API: accounts, persistent jobs, server-side projects and versions

Added 26 Nov 2026. Standard library only (SQLite + JSON files), so no new packages are needed.

## Switches (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `ARCHAI_REQUIRE_AUTH` | `0` | `1` in production: every design/project endpoint needs a login, and each user sees only their own projects |
| `ARCHAI_INSTANCE_DIR` | `<repo>/instance` | Where the database and version files live (git-ignored; back this folder up daily) |
| `ARCHAI_DESIGN_WORKERS` | `2` | Designs that run at the same time; later requests wait in a queue |
| `ARCHAI_DAILY_DESIGN_LIMIT` | `20` | New designs per user per day (admins are not limited) |
| `ARCHAI_MAX_BODY_BYTES` | `2097152` | Larger requests get HTTP 413 |
| `ARCHAI_ALLOWED_ORIGIN` | `*` | Set it to the site's address in production, e.g. `https://archicraft.pk` |
| `ARCHAI_HOST` | `127.0.0.1` | Keep it at 127.0.0.1 behind nginx/Caddy (HTTPS) |

With `ARCHAI_REQUIRE_AUTH=0` (local development) everything works as before, signed in or not.

## Accounts

Every request carries the token as `Authorization: Bearer <token>`.

| Endpoint | Body | Answer |
|---|---|---|
| `POST /api/auth/register` | `{email, password (min 8), name, role: homeowner\|architect\|contractor}` | 201 `{success, user, token, expires_in_days}`; 409 if the email exists; 400 for bad input |
| `POST /api/auth/login` | `{email, password}` | `{success, token, user, expires_in_days: 30}`; 401 on a wrong email or password |
| `POST /api/auth/logout` | none (uses the header) | `{success}` |
| `GET /api/auth/me` | none | `{success, user, designs_today, daily_limit}`; 401 when not logged in |

- `user` is `{id, email, name, role}`.
- Admins are created only on the server: `python -m store.admin create-admin you@example.com`.
- Any endpoint may answer 401 `{auth_required: true}`. The frontend then goes to the login page and keeps the user's draft.

## Generation jobs (they now survive a server restart)

- **`POST /api/generate_job`:** same body as before. The answer is 202 `{success, job_id, status: "queued"}`. When the user's daily limit is used up, the answer is 429 `{quota_exceeded: true, error}`; show `error` as it is.
- **`GET /api/generate_status?job_id=`:** same fields as before, plus `queue_position`.
  - `status` is one of `queued`, `running`, `completed` or `failed`.
  - While queued, `stage` reads "Waiting in the design queue (N ahead of you)".
  - After a server restart, the job answers `failed` with `error` = "The design server restarted and this design was interrupted. Please press Retry: your brief is kept." (no more 404).

## Server-side projects and versions

Every complete design is now kept on the server as the next version of its project. Questions and refusals are not kept.

The design response has two new fields:
- `root_project_id`: the project, which stays the same across versions;
- `version_saved: true`.

`version` is now the server's number, so it stays correct across devices. `project_id` is still the id of this version's drawings folder.

| Endpoint | Answer |
|---|---|
| `GET /api/projects` | The user's projects (newest first). Each card has `project_id` (= root), `design_id` (latest version's folder), `title`, `prompt`, `status`, `version`, `versions_count`, `plot`, `floors`, `style`, `images`, `front_elevation`, `scene3d_url`, `design_cost`, `total_cost_pkr`, `covered_area_sqft`, `updated_at`, `server_saved: true`. In dev mode the old saved list is merged in. |
| `GET /api/project?project_id=<root or any version's id>[&version=N]` | `{success, project (card), versions:[{version, design_id, status, source, summary, created_at}], version, design}`. `design` is the complete response of that version, exactly as generated: images, scene3d_url, design_cost, reports. Answers 404 if it isn't the user's project. |
| `GET /api/project/versions?project_id=` | `{success, project_id, versions}` |
| `POST /api/regenerate` | As before. Send `plan_id` = the root, or the id of the version on screen, plus `base_version` = the version on screen. The server edits exactly that version, and the result becomes the next version. Another user's project answers 404. |
| `POST /api/projects/save` | Only renames the project now (`{project_id, title}`); the design itself is already saved. |
| `POST /api/projects/delete` | Hides the project for the user. The files are kept. |

`source` in the version list is one of `generate`, `edit_in_place`, `fix_error`, `site_choice`, `alternative`, `regenerate_variant`, `refine_requirements` or `redesign_with_change`. Use it for labels such as "Edited", "New layout" or "Your choice applied".

## What the frontend should change (next frontend phase)

1. Replace DEV AUTH with the real login, register and logout endpoints. Keep the token in memory plus `localStorage`, send it on every call, and on a 401 go to the login page while keeping the draft.
2. Open the workspace with `GET /api/project?project_id=…`, not `sessionStorage`. Version History comes from `versions`, and picking one loads `&version=N`.
3. Stop calling `/api/projects/save` after a design (the server already keeps it). Call it only to rename.
4. Show `queue_position` while a job is queued, and the 429 quota message as it is.

## Known limits (not fixed yet)

- **Drawing files can be fetched by anyone who knows the address.** Files under `/output/web_generated/<id>/` are served without a login check. The ids are random, but they aren't secret. Before public launch, the reverse proxy (or the server) must check the session for `/output/`.
- **Rendering is single-file.** Two designs can be solved at the same time, but drawing (matplotlib) still runs one at a time inside the process. A separate worker process per design is the next step when more users arrive.
- **Accounts have no email verification or password reset yet.**
