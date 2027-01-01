# Repo Safety Fixes Report — ArchiCraft AI

**Date:** 2026-12-22  
**Actions taken:** Applied working-tree fixes from `docs/handoff/repository-safety-audit.report.md`. Did **not** commit, push, or delete any file. No key values were printed.

---

## 1. Replaced Real-Looking Keys in Working Tree
| File | Lines | Change (masked) | Line Endings |
|---|---|---|---|
| `tests/test_gemini_fallback.py` | 20, 21, 23, 30, 69 | `AQ.A****` / `AQ.T****` → `FAKE_KEY_FOR_UNIT_TEST_0001`..`0003` (+ prefix assertions updated to `FAKE`) | CRLF preserved |
| `tests/test_ai_key_pool.py` | 31–33, 39, 48 | `AQ.k****` → `FAKE_KEY_FOR_UNIT_TEST_0004`..`0006` (+ assertions updated to `FAKE_KEY_FOR_UNIT_TEST_0004` / `OK from FAKE_K`) | LF preserved |
| `tests/test_gemini_resilience.py` | — | File does not exist in the current working tree (only in older commit `398756779050`) | — |
| `config/gemini_config.py` | — | Already clean in the current working tree (0 matches; only in older commit `398756779050`) | — |

**Test verification (server stopped, `ARCHAI_LLM_OFF=1`, `ARCHAI_USE_SQLITE=1`):**
```text
python -m pytest -q tests/test_gemini_fallback.py tests/test_ai_key_pool.py
9 passed, 1 warning in 4.53s
```

---

## 2. `.gitignore` Updated (CRLF kept)
Added `!frontend-v2/public/**/*.webp` right below the `png`, `jpg`, and `svg` exceptions so all 56 gallery `.webp` images can be tracked for a fresh clone.

---

## 3. Created `.gitkeep` Files
Created `.gitkeep` in all 7 empty `deploy/Dockerfile.api` `COPY` folders and confirmed none are ignored (`git check-ignore -v`):
- `retrieval/.gitkeep` — OK (not ignored)
- `pipeline/.gitkeep` — OK (not ignored)
- `layout_engine/.gitkeep` — OK (not ignored)
- `three_d/.gitkeep` — OK (not ignored)
- `cad/.gitkeep` — OK (not ignored)
- `adapter/.gitkeep` — OK (not ignored)
- `dataset/.gitkeep` — OK (not ignored)

---

## 4. `deploy/Dockerfile.api` — `COPY tools ./tools`
Searched recursively across `api_server.py`, `generation/**/*.py`, `store/**/*.py`, and `config/**/*.py` for `from tools` / `import tools`: **0 matches**.  
Removed `COPY tools ./tools` from `deploy/Dockerfile.api` so `tools/` stays out of the repo and Docker build context.

---

## 5. Read-Only Check: `data/db/archicraft.sqlite`
- **Total tables:** `37`
- **Flagged user/session/email/password tables or columns:** **`[]` (none)**
- Contains reference knowledge data only:

| Table | Rows | Table | Rows |
|---|---|---|---|
| `_build_metadata` | 1 | `quantity_factors` | 64 |
| `boq_materials` | 25 | `reference_plans` | 45 |
| `cad_plans` | 38 | `regulation_clauses` | 1502 |
| `climate` | 10 | `room_norms` | 12 |
| `code_clauses` | 1423 | `rules` | 604 |
| `costs` | 82 | `rules_fts` (+5 FTS shadow tables) | 604 |
| `costs_fts` (+5 FTS shadow tables) | 82 | `secondary_cities` | 18 |
| `facades` | 18 | `seismic_zones` | 378 |
| `materials_spec` | 10 | `source_docs_fts` (+5 FTS shadow tables) | 1397 |
| `misc_guidelines` | 15 | `standards` | 9 |
| `pk_lexicon` | 75 | `textures` | 30 |

---

## 6. Commands for Saad to Untrack `data/rag_index/` Files
Run these (keeps your local files, removes them from the git index):
```powershell
git rm --cached data/rag_index/bm25_v2.json
git rm --cached data/rag_index/corpus.jsonl
```

---

## 7. Working-Tree Secret Scan Re-Run (Masked)
Strict regex scan across all tracked files in the working tree:
- **`AQ.` keys:** **0 hits**
- **`sk-`, `ghp_`, `github_pat_`, `xox`, `AKIA`, `PRIVATE KEY`:** **0 hits**
- **`AIza` test-pattern hits (7):** skipped by placeholder filter in the earlier scan (synthetic test strings containing `dummy`/`fake`/`test`):
  - `tests/test_gemini_profiles.py:54, 73, 78, 88, 102` — `AIza****`
  - `tests/test_prompt_improve_v2.py:380, 383` — `AIza****`
