# Repo Safety & Fresh-Clone Deployability Audit — ArchiCraft AI

**Date:** 2026-12-22  
**Branch audited:** `feature/dec-2026-speed-design-history` (`HEAD` = `eb2dd7b`)  
**Remote:** `https://github.com/saadali13/AI-Driven-Building-Architectural-Design-System.git` (**PUBLIC**)  
**Actions taken:** Read-only audit only. No files committed, pushed, deleted, or restored. No `.env` or secret values opened or printed.

---

## Verdict: **NOT SAFE** (to push as-is)

1. **Real-looking GCP/Gemini API keys exist in tracked test files and older git history** (including `f34cade`, which is already on the public remote `recovery-checkpoint-20261029-1835`), and GitHub Push Protection (`GH013`) already blocked pushing this branch because of `tests/test_gemini_fallback.py:21,30`.
2. **A fresh `git clone` will fail to build/render completely** because:
   - **56 `.webp` gallery assets** under `frontend-v2/public/gallery/` are untracked (ignored by `*.webp` in `.gitignore`).
   - **7 folders** referenced by `COPY` in `deploy/Dockerfile.api` (`retrieval/`, `pipeline/`, `layout_engine/`, `three_d/`, `cad/`, `adapter/`, `dataset/`) have 0 tracked files (only `__pycache__/` on disk), and `tools/` is git-ignored because it contains `viva_test_account.local.txt` and `create_tester.py`.
3. **`data/rag_index/bm25_v2.json` and `data/rag_index/corpus.jsonl`** remain tracked even though `data/rag_index/` is now in `.gitignore`.

---

## PART 1: Secret & Safety Findings

> Every token below is redacted to its first 4 characters + `****`. None of the flagged tokens match the SHA-256 hash of any value currently in your local `.env`, meaning they are either **older/rotated keys** or synthetic strings.

### 1.1 Findings Table (Working Tree & Full Git History)

| Path | Line(s) | Commit(s) | Type | Preview | Severity | Notes |
|---|---|---|---|---|---|---|
| `generation/gemini_cad_engine.py` | 46 | `f34cade5b7ac` | GCP/Gemini API Key (`AIza`, 39 chars) | `AIza****` | **CRITICAL** | In older commit on remote `recovery-checkpoint-20261029-1835`. **Compromised; rotate it** if not already revoked. |
| `config/gemini_config.py` | 78 | `398756779050` | GCP/Gemini `AQ.` Key (53 chars) | `AQ.A****` | **CRITICAL** | Real-length key format in history. **Compromised; rotate it** if not already revoked. |
| `tests/test_gemini_fallback.py` | 21, 30 | `WORKTREE`, `e565d149ea18`, `9a3c27e15966`, `2dc8b58fa866` | GCP/Gemini `AQ.` Key (53 chars) | `AQ.A****` | **CRITICAL** | Flagged by GitHub Push Protection (`GH013`). **Compromised; rotate it** if it was ever real. |
| `tests/test_gemini_resilience.py` | 54 | `398756779050` | GCP/Gemini `AQ.` Key (53 chars) | `AQ.A****` | **CRITICAL** | Real-length key format in history. **Compromised; rotate it** if not already revoked. |
| `tests/test_ai_key_pool.py` | 31, 32, 33 | `WORKTREE`, `edd670b1e7f0` | GCP/Gemini `AQ.` pattern (52 chars) | `AQ.k****` | **HIGH** | Check whether synthetic; replace with an obviously fake placeholder like `test-key-1`. |
| `tests/test_gemini_fallback.py` | 69 | `WORKTREE`, `e565d149ea18`, `9a3c27e15966` | `AQ.` test string (26 chars) | `AQ.T****` | **LOW** | Looks synthetic (`test_key`), still worth changing to `test-key-placeholder`. |
| `frontend-v2/src/__tests__/admin.test.tsx` | 376 | `a607626f60ac` | `sk-` pattern (45 chars) | `sk-a****` | **LOW** | Looks synthetic (test mock). |
| `tests/test_security_round3.py` | 69–72 | `WORKTREE`, `171a6abd693f` | DB URL with password | `post****` | **LOW** | Security regression test URLs (verify fake credentials only). |
| `tests/test_admin_fixes_v2.py` | 124 | `WORKTREE`, `22c3399b8cc9` | DB URL with password | `post****` | **LOW** | Test fixture URL (verify fake). |
| `tests/test_db_guard.py` | 11 | `WORKTREE`, `edd670b1e7f0` | DB URL with password | `post****` | **LOW** | Test fixture URL (verify fake). |
| `frontend-v2/src/__tests__/admin.test.tsx` | 41, 49 | `WORKTREE`, `2dc8b58fa866` | DB URL with password | `post****` | **LOW** | Test fixture URL (verify fake). |
| `tests/test_security_web1.py` | 25 | `WORKTREE`, `925673463cb0` | Secret literal pattern | `corr****` | **INFO** | Security test fixture (not a real secret). |
| `.agents/skills/brand/scripts/sync-brand-to-tokens.cjs` | 18–20 | `WORKTREE`, `7de8656f55ba` | Path literal regex match | `asse****`, `.cla****` | **INFO** | False positive (file path strings). |
| `.agents/skills/design-system/scripts/generate-slide.py` | 649 | `WORKTREE`, `7de8656f55ba` | Path literal regex match | `../.****` | **INFO** | False positive (file path string). |

No `.env`, `.pem`, `.ppk`, `id_rsa`, `xox*`, `ghp_*`, `github_pat_*`, `AKIA*`, or `-----BEGIN ... PRIVATE KEY-----` files/headers were found in tracked files or git history.

### 1.2 Tracked Sensitive / Large Files (> 5 MB)

| Path | Size | Status | Recommendation |
|---|---|---|---|
| `data/db/archicraft.sqlite` | **18.41 MB** | Tracked (`!data/db/archicraft.sqlite` in `.gitignore`) | Reference knowledge DB (rules, cost rates, norms, climate, seismic). Confirm it contains **no user/account rows** before keeping it public. |
| `data/rag_index/corpus.jsonl` | **7.94 MB** | Tracked (despite `data/rag_index/` in `.gitignore`) | Untrack with `git rm --cached` and transfer via `scp`. |
| `data/rag_index/bm25_v2.json` | **4.72 MB** | Tracked (despite `data/rag_index/` in `.gitignore`) | Untrack with `git rm --cached` and transfer via `scp`. |

### 1.3 `.gitignore` Coverage Check

All 13 required patterns are **present**: `.env`, `.env.*`, `*.pem`, `*.key`, `output/`, `data/rag_index/`, `instance/`, `*.db`, `*.sqlite`, `node_modules/`, `frontend-v2/dist/`, `__pycache__/`, `_backup_*/`.

**Gap found:** Lines 271–273 un-ignore `png`, `jpg`, and `svg` under `frontend-v2/public/`, but **NOT `webp`**. Add:
```gitignore
!frontend-v2/public/**/*.webp
```

---

## PART 2: Clean-Up Commands (For Saad to Run — Not Executed)

### What Saad Must Rotate
- **Every `AIza...` and `AQ.A...` key** that ever lived in:
  - `generation/gemini_cad_engine.py:46` (`f34cade5b7ac` — **this key is compromised; rotate it**)
  - `config/gemini_config.py:78` (`398756779050` — **this key is compromised; rotate it**)
  - `tests/test_gemini_fallback.py:21,30` (`e565d149ea18` / `2dc8b58fa866` — **this key is compromised; rotate it** if real)
  - `tests/test_gemini_resilience.py:54` (`398756779050` — **this key is compromised; rotate it** if real)

### Commands for Saad (in order)

1. **Untrack `data/rag_index/` files already in the index** (keeps your local files):
   ```powershell
   git rm --cached data/rag_index/bm25_v2.json
   git rm --cached data/rag_index/corpus.jsonl
   ```
2. **Allow `frontend-v2/public/**/*.webp` in `.gitignore`:**
   Append this line to `.gitignore`:
   ```gitignore
   !frontend-v2/public/**/*.webp
   ```
   Then stage the 56 gallery `.webp` images:
   ```powershell
   git add frontend-v2/public/gallery/
   ```
3. **Replace real-looking keys in test files** (`tests/test_gemini_fallback.py:21,30,69` and `tests/test_ai_key_pool.py:31-33`) with clearly fake placeholders like `"FAKE_KEY_FOR_UNIT_TEST_0001"`.
4. **Remove compromised secrets from git history** (after backing up the repo and installing `git-filter-repo`; requires coordinating a force-push to your branch / repo):
   ```powershell
   # Create a replacements.txt file locally (DO NOT commit it) mapping each old key to REMOVED_SECRET
   # Format per line: <old_secret_value>==>REMOVED_SECRET
   git filter-repo --replace-text replacements.txt --force
   ```
   *(Delete `replacements.txt` afterward and rotate every replaced key in Google Cloud Console.)*

---

## PART 3: Fresh-Clone Deployability

### 3.1 Required Deploy Files

| File | Exists on Disk | Tracked in Git |
|---|---|---|
| `deploy/docker-compose.yml` | Yes | **Yes** |
| `deploy/Caddyfile` | Yes | **Yes** |
| `deploy/Dockerfile.api` *(repo uses this, not root `Dockerfile`)* | Yes | **Yes** |
| `Dockerfile` (at repo root) | No | No |
| `deploy/DEPLOY.md` | Yes | **Yes** |
| `frontend-v2/package-lock.json` | Yes | **Yes** |

### 3.2 Frontend Assets (`frontend-v2/public` & `frontend-v2/src/assets`)
- **Case-sensitivity mismatches (Linux):** **0**
- **Untracked assets referenced by code:** **56 `.webp` files** under `frontend-v2/public/gallery/` (all exist on disk, all currently ignored by `*.webp`). Adding `!frontend-v2/public/**/*.webp` to `.gitignore` and committing them fixes all 27 code references (`LandingPage.tsx`, `siteFacts.ts`, `useGalleryManifest.ts`, `auth_ux.test.tsx`).

### 3.3 `deploy/Dockerfile.api` `COPY` Folders

| Folder | Status | Tracked Files | Action Needed |
|---|---|---|---|
| `retrieval/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `pipeline/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `layout_engine/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `three_d/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `cad/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `adapter/` | Only `__pycache__/` on disk | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `dataset/` | Only `schema/__pycache__/` and `__pycache__/` | 0 | Create `.gitkeep` (or remove `COPY` line) |
| `tools/` | Git-ignored (`create_tester.py`, `viva_test_account.local.txt`, etc.) | 0 | **MUST stay out of the repo.** Remove `COPY tools ./tools` from `deploy/Dockerfile.api` or create an empty placeholder directory on the server. |

Commands to create `.gitkeep` for the 7 empty folders (note: `.gitignore` currently ignores some empty dirs only if matched — add `!retrieval/.gitkeep` etc. if ignored, or verify with `git status`):
```powershell
foreach ($d in @("retrieval","pipeline","layout_engine","three_d","cad","adapter","dataset")) {
  New-Item -ItemType File -Path "$d\.gitkeep" -Force | Out-Null
}
```

### 3.4 Transferring `data/rag_index/` to the Server
A fresh clone will have everything needed **except** `.env` and `data/rag_index/` (`bm25_v2.json` 4.72 MB, `corpus.jsonl` 7.94 MB, `vector/` 48.65 MB; do not copy `vector_prev/`). Copy them securely after cloning:
```powershell
scp -r data/rag_index/bm25_v2.json data/rag_index/corpus.jsonl data/rag_index/vector user@your-server:/path/to/app/data/rag_index/
```
*(Or rebuild `data/rag_index/vector/` on the server with `python -m generation.rag.vector_store build`.)*
