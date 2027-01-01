# Task R21 Report — Floor Plan Layout Variety Investigation

**Mode:** Read-only investigation (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, server stopped). No code modified.

---

## 1. Seed / Variant / Layout Option Parameter Flow
- **Frontend (`GenerateDesignPayload`)**: [apiService.ts](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/services/apiService.ts#L23-L41) declares `seed?: number` (line 36) and `variant_index?: number` (line 38).
- **Initial Generation (`NewDesignPage.tsx` → `api_server.py`)**:
  - `NewDesignPage.tsx` never sets `seed` or `variant_index` in `payload` when calling `startGenerateJob(payload)` (lines 440–446).
  - Even if sent, `api_server.py` **drops both** on `/api/generate` (`prompt_only`: [api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py#L2942-L2944); form flow: [api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py#L2997-L3008)) and `/api/generate_job` ([api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py#L2887)). Every new design runs with `variant_index = 0` and no `seed`.
- **Backend Solver (`gemini_cad_engine.py` → `program_solver.py`)**:
  - [gemini_cad_engine.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/gemini_cad_engine.py#L2501-L2504) forwards `variant_index=int(kwargs.get("variant_index") or 0)` into `program_solver.solve(...)`, which has **no `seed` parameter** ([program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py#L2126-L2133)).

## 2. Solver Determinism & Ranking
- `program_solver.solve()` ([program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py#L2212-L2432)) is **100% deterministic**: it enumerates `passage_sides = ["right", "left"]`, `plan_bands(...)`, and `distribute(...)` with zero randomness.
- Valid candidates are sorted by score descending ([program_solver.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/program_solver.py#L2418)), reordered by `_diverse_order(best)` (line 2430), and indexed via `idx = variant_index % len(best)` (line 2431).
- When `variant_index == 0`, it **always** returns `best[0]` (the single highest-scoring classic band plan).
- When `variant_index > 0`, `solve()` rotates through `CONCEPT_ROTATION` (`front_court`, `rear_court`, `twin_court`, `classic`) at lines 2137–2163 before falling back to `best[idx]`.

## 3. RAG Reference Plan Retrieval
- [pakistan_rag.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/pakistan_rag.py#L109-L114) calls `retrieve_example_plans(bylaw_ctx.plot_marla, top_k=1)` and injects only `examples[0]`.
- Because `top_k=1` and retrieval is deterministic by Marla size, the **exact same single reference card** is returned every time for a given plot size, with zero diversity.

## 4. LLM Temperature & Prompt-Hash Caching
- `call_gemini_json` ([gemini_cad_engine.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/gemini_cad_engine.py#L144-L158)) defaults to a low fixed `temperature: float = 0.3`.
- `layout_intent.py` ([layout_intent.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/layout_intent.py#L204-L230)) uses `temperature=0.2` AND caches the JSON response on disk by prompt hash (`output/llm_cache/intent_<key>.json`), so repeated or similar prompts reuse the exact cached intent.

## 5. "Regenerate" / "New Variation" Button in the Frontend
- `RefineDesignDrawer` (`"New variation"`, [RefineDesignDrawer.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/workspace/RefineDesignDrawer.tsx#L41)) wired in [NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx#L1703-L1709) sends `mode: 'REGENERATE_COMPLETE'` with `base_version: prevVer` (no `seed`).
- On `/api/regenerate` ([api_server.py](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py#L2529)), `variant_index = int(payload.get("variant_index", base_version))` **is** passed to `_synth(variant_index=variant_index)` (line 2726), which produces genuinely different layouts for versions 2, 3, 4 — but only *after* the user has already generated v1 and clicks "New variation".

## 6. Which Inputs Change vs. Ignore the Layout
- **Change layout**: plot width/length & aspect ratio (determines bands and courtyard eligibility), bedroom/car/drawing-room counts, explicit `"front_court"` / `"rear_court"` / `"L-shaped"` concept keywords (when the plot fits), and `variant_index` (via `/api/regenerate`).
- **Ignored by room geometry**: `facing` (North/South/East/West only rotates the 3D sun/compass, not room orientation), `style` (Modern/Spanish only changes facade/elevation/roofs), `seed` (never forwarded), and subtle phrasing variations that normalize to the same `Programme`.

---

## Offline Experiment (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, server stopped)

### A. Same Brief (`10 marla 35x65, CDA, 2 storey, 4 beds, drawing, TV lounge, kitchen, car porch`) × 5 `variant_index` values
| Run | `variant_index` | Status | Concept | Ground-Floor Room Order (Fingerprint) |
|---|---|---|---|---|
| 0 | 0 | PASS | `classic` | `SIDE PASSAGE -> REAR LAWN -> TV LOUNGE -> STAIRWELL -> KITCHEN -> DRAWING ROOM -> CAR PORCH -> FRONT LAWN -> DRIVEWAY -> BEDROOM 1 -> DRESSING -> BATH 1 -> BEDROOM 2 -> DRESSING -> BATH 2` |
| 1 | 1 | PASS | `front_court` | `... -> TV LOUNGE -> STAIRWELL -> KITCHEN -> COURTYARD LAWN -> CAR PORCH -> DRAWING ROOM -> ... -> BEDROOM 2 -> BATH 2 -> DRESSING` *(porch/drawing swapped + courtyard)* |
| 2 | 2 | PASS | `rear_court` | `... -> DRAWING ROOM -> CAR PORCH -> ... -> BEDROOM 1 -> DRESSING -> BATH 1 -> REAR COURTYARD LAWN` *(rear courtyard replaces 2nd GF bed)* |
| 3 | 3 | PASS | `classic` *(twin_court fallback)* | `... -> DRAWING ROOM -> CAR PORCH -> ... -> CORRIDOR -> BEDROOM 1 -> BATH 1 -> BEDROOM 2 -> BATH 2` *(adds corridor, drops dressing)* |
| 4 | 4 | PASS | `classic` | **Identical to Run 0** |

### B. 5 Different Briefs on Same `35x65` Plot (`variant_index = 0`)
| Tag | Brief Difference | Status | Concept | Ground-Floor Fingerprint vs. `B1_standard` |
|---|---|---|---|---|
| `B1_standard` | Standard 10 Marla 4-bed | PASS | `classic` | Baseline |
| `B2_north_spanish` | `+ north facing, Spanish style` | PASS | `classic` | **100% identical to `B1_standard`** |
| `B3_west_dirty_kitchen` | `+ west facing, dining, dirty kitchen, 2-car` | `NO_VALID_DESIGN` | — | Dining table clearance failed |
| `B4_corner_guest` | `corner plot, separate guest drawing` | `NO_VALID_DESIGN` | — | `1 bedroom(s) do not fit on 2 storey(s)` |
| `B5_courtyard_keyword` | `"courtyard house"` | PASS | `classic` | **100% identical to `B1_standard`** *(courtyard fell back to classic at `variant_index=0`)* |

---

## Verdict
**Variety exists in the solver, but is NOT wired into initial generation.**
`program_solver.solve()` already generates multiple distinct valid layouts (`classic`, `front_court`, `rear_court`, `twin_court` fallback, corridor/dressing variations) via `variant_index`, and `/api/regenerate` uses it — **but `/api/generate` and `/api/generate_job` drop `seed`/`variant_index` and always pass `variant_index=0`**, while `pakistan_rag.py` (`top_k=1`) and `layout_intent.py` (`temperature=0.2` + prompt-hash cache) lock initial runs to the exact same `best[0]` plan.

### Smallest Fix for 3 Different Valid Layouts per Brief
1. In `api_server.py` (`/api/generate`, `/api/generate_job`), forward `variant_index = int(payload.get("variant_index") or 0)` (or accept `seed` mapped to `variant_index`) to `synthesize_from_prompt` / `synthesize_design` instead of hardcoding `0`.
2. In `program_solver.solve()`, add a small helper (or `variants=3` option) that returns `best[0..2]` across `CONCEPT_ROTATION` (`classic`, `front_court`, `rear_court`) — or have `NewDesignPage` offer a 3-option layout picker (`variant_index: 0, 1, 2`) right on Stage 2/Result without needing a separate "New variation" cycle.
