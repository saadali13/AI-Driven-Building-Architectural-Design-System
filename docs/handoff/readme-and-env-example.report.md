# README & .env.example Report

## Files Created / Updated
- `README.md` (repo root) — full GitHub-flavoured Markdown documentation with centred header, badges, real gallery images, Mermaid pipeline & architecture diagrams, role features, tech stack, structure, setup, env table, deployment, security, knowledge base stats, roadmap, team, and license.
- `.env.example` (repo root) — placeholder-only template (`YOUR_VALUE_HERE`) covering every verified environment variable read by the codebase, with comments. No `.env` file was opened or printed.
- `docs/handoff/readme-and-env-example.report.md` (this report).

No code files, `generation/`, `data/`, or `output/` were modified. Nothing was committed or pushed.

## Facts Verified Directly from the Repo

| Claim | Source Checked | Verified Value |
|---|---|---|
| Python runtime | `deploy/Dockerfile.api`, `python --version` | Docker: `python:3.12-slim`; local dev: `3.14.4` |
| Frontend versions | `frontend-v2/package.json` | React `^19.3.1`, TypeScript `~7.0.2`, Vite `^8.3.5`, Tailwind `^4.3.3`, Three.js `^0.172.0`, Recharts `^3.11.3`, Vitest `^5.1.2` |
| Backend deps | `requirements.txt`, `deploy/requirements-server.txt` | Pydantic, Shapely, ezdxf, Matplotlib, NetworkX, NumPy, Pillow, `google-genai`, `psycopg[binary]`, `fastembed` |
| Total bylaw rules | `data/db/archicraft.sqlite` (`rules` table, read-only) | `604` rules |
| Verified-quote rules | `data/db/archicraft.sqlite` (`rules.status`) | `202` `verified_quote` (+ `7` `ocr_needs_human_check`, `5` `unofficial_copy`, `52` `read_from_page_image_needs_check`, `257` `secondary_copy_image_read_needs_check`, `81` `reference_only_superseded`) |
| Authorities breakdown | `data/db/archicraft.sqlite` (`GROUP BY authority`) | `CDA`: 345, `LDA`: 83, `BAHRIA_RWP_ISB`: 57, `DHA_LAHORE`: 52, `DHA_ISB_RWP`: 37, `RDA`: 30 |
| Other reference tables | `data/db/archicraft.sqlite` (read-only) | `regulation_clauses`: 1,502; `code_clauses`: 1,423; `source_docs_fts`: 1,397; `seismic_zones`: 378; `costs`: 82; `quantity_factors`: 64; `reference_plans`: 45; `cad_plans`: 38; `boq_materials`: 25; `facades`: 18 |
| Real gallery images | `frontend-v2/public/gallery/manifest.json` & filesystem | Hero: `10m/photo_3d.webp`; Gallery table: `5m/photo_3d.webp`, `7m/photo_3d.webp`, `1k/photo_3d.webp` |
| Role routes | `frontend-v2/src/App.tsx` | Homeowner, Architect, Contractor, Administrator (plus retired Provider redirect) |
| Deployment stack | `deploy/docker-compose.yml`, `deploy/Caddyfile`, `deploy/DEPLOY.md` | Azure VM, Docker Compose (`api` + `caddy:2`), `archi_output`/`archi_instance` volumes, Neon Postgres, `data/rag_index/` excluded from Git |
| Security controls | `store/websec.py`, `store/security.py`, `generation/ai_provider.py` | `HttpOnly` `archai_session`, `Secure` default, double-submit `X-CSRF-Token`, strict Origin/CORS (no `*`), CSP, RFC 6238 TOTP 2FA (`ARCHAI_ADMIN_2FA=1`), sliding-window rate limits, optional HIBP (`ARCHAI_HIBP`), key pool & masking |
| Hybrid RAG files | `generation/rag/` | `bm25_retriever.py`, `bylaw_context.py`, `fallback_retriever.py`, `hybrid_rag.py`, `retrieval_v2.py`, `rule_retriever.py`, `vector_store.py` |
| Env variable names | Regex scan across `api_server.py`, `store/`, `generation/`, `config/`, `frontend-v2/src/` | All scanned `ARCHAI_*`, `GEMINI_*`, `GOOGLE_*`, `ANTHROPIC_*`, `GITHUB_*`, `FACEBOOK_*`, `SAFEPAY_*`, `DATABASE_URL`, `VITE_BILLING_ENABLED` |

## Open Questions / Discrepancies Found
1. **`LICENSE` file already exists**: The root `LICENSE` file contains the **MIT License** (`Copyright (c) 2026 Saad Ali`). Because the prompt instructed to write *"Academic final year project. All rights reserved."* only *if no LICENSE file exists*, `README.md` accurately cites the existing MIT `LICENSE` and notes the academic FYP context. Confirm if you want to keep MIT or replace `LICENSE`.
2. **`.env.example` is currently git-ignored**: `git check-ignore -v .env.example` matched `.gitignore:15:.env.*`. If you want to commit `.env.example`, add `!.env.example` to `.gitignore` (not edited in this task).
