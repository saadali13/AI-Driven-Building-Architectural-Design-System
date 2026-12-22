# ArchiCraft AI — how a prompt becomes a design (RAG architecture)

This describes the code as it is on 26 Nov 2026. File names are given so every step can be checked.

## In one sentence

The user's words are read into structured requirements, the system **retrieves** the bylaws, Pakistani layouts and room norms that apply, an **LLM plans the layout from what was retrieved** (JSON that must pass validation, citing only verified rules), and a **deterministic solver** draws a plan that passes geometry, structural and bylaw checks. The plan then drives the front, the 3D model and the cost.

## The pipeline

| # | Step | What happens | Code |
|---|---|---|---|
| 1 | **Read the brief** | Plot size (W×L, Marla, Kanal), storeys, rooms per floor, Roman Urdu ("2 manzil", "neeche 2 kamray"), site wishes, style words. With a Gemini key, an LLM reading is merged in. | `brief_parser.py`, `gemini_cad_engine.read_brief` |
| 2 | **Is it valid?** | Not a house brief, no plot size, or a plot too narrow → a clear message (HTTP 400). Conflicting site wishes → **questions with options** (`NEEDS_USER_CHOICE`). | `gemini_cad_engine`, `site_planner.py` |
| 3 | **Rule layer (bylaws)** | Authority and city from the brief (e.g. DHA Lahore, LDA, CDA; Bahria Town Lahore → LDA, with a notice). Setbacks, coverage and heights come from `data/rules/rules_table` (604 rows; only the **202 `verified_quote`** rows can be cited). Assumptions are shown to the user as `notices`. | `rag/hybrid_rag.py`, `rag/rule_retriever.py` |
| 4 | **Retrieval (the "R" in RAG)** | Three queries: the rules for this authority and plot, **Pakistani house plans of this size**, and room-size and daylight norms. Corpus: `data/rag_db/docs.jsonl`, 4,654 documents. 3,814 are indexed; Q&A pairs, evaluation sets and synthetic data are never indexed. **Hybrid search**: dense vectors (fastembed `bge-small-en-v1.5`, or an offline LSA model) and BM25 keyword search, merged by **Reciprocal Rank Fusion (k = 60)**. | `rag/vector_store.py`, `layout_intent.design_context` |
| 5 | **LLM layout intent (the "G" in RAG)** | The brief, the structured requirements and the retrieved rules, plans and norms go to Gemini, which answers in a fixed JSON schema: storeys, bedrooms per floor, porch side, stair position, air-well, and the rule ids it relied on. The answer is **validated** (pydantic). Citations not in the retrieved verified rules are dropped. Results are cached. Without a key, an offline intent is built from the retrieved plan cards. | `layout_intent.py` (`plan_layout`, `_validate`) |
| 6 | **Program solver** | Turns the intent into rooms on the plot using a band model (front: porch and drawing room; middle: kitchen, lounge, stair; rear: bedrooms) with several variants. Every candidate is checked: room sizes, doors and access (shapely + networkx), structure (spans, columns), bylaws. If nothing fits → **checked alternatives** (e.g. "5 bedrooms on 5 Marla: build 3 storeys or 4 bedrooms"). | `program_solver.py`, `plan_geometry_engine.py`, `structural_gate.py` |
| 7 | **Drawings** | Furnished floor plans and rooftop and slab plans. | `gemini_cad_engine.render_design_package` |
| 8 | **Front + 3D + cost from one spec** | `front_compose` picks the style from the brief (20 styles) and the composition from the plan, the plot width and the brief's words. That one spec draws the front elevation, the two 3D views and the walkthrough scene, feeds the cost, and is checked plan ↔ elevation ↔ 3D. | `front_compose.py`, `plan_elevation.py`, `massing_render.py`, `scene3d.py`, `design_cost.py` |
| 9 | **Changes later** | Edit a room, fix an error, regenerate another layout, switch the front. Each result is a new **version** of the project on the server. | `layout_editor.py`, `error_fixer.py`, `api_server.apply_front_choice`, `store/` |

## Why this is "hybrid RAG"

1. **Retrieval conditions the generation.** The LLM never designs from memory. It is given the rules, plans and norms retrieved for *this* brief and plot, and it may only cite rules it was shown.
2. **Hybrid retrieval.** Dense semantic vectors plus keyword (BM25) search, fused with RRF, so exact clause words ("setback", "10 marla") and paraphrases both match.
3. **Hybrid generation.** The LLM decides the *intent* (what goes where at a high level). Deterministic code decides the *geometry* and checks it. An LLM answer that breaks a rule cannot reach the drawings.
4. **Grounded numbers.** Every design number comes from the rule layer, or is labelled "engineering default, unverified". Every price comes from the cost table with its source and date, or is labelled as an allowance.

## What happens with different prompts

| User writes | System answers |
|---|---|
| A normal house brief ("10 marla, 2 storey, 4 bedrooms, DHA Lahore") | Designs it, reports each requirement as met or not, and lists the notices |
| Something impossible ("5 marla, 5 bedrooms, 2 storeys") | `NO_VALID_DESIGN` with checked options that do fit |
| Conflicting site wishes ("1 marla lawn but 10 ft setback") | A question with options |
| Not a house ("make me a car") or no plot size | A clear message asking for what is missing |
| Things the engine cannot build yet (pool, basement, lift, shops) | Designs the house and says plainly "not in this design" |

## Honest limits

- The LLM step needs a Gemini key. Without one, the offline intent from plan cards is used, and the system says so in `llm_rag.source`.
- Bylaws are verified only for the authorities in the rule table (LDA, DHA Lahore, CDA, RDA, DHA Islamabad/Rawalpindi, Bahria Rawalpindi/Islamabad).
- Front works such as gates, cladding and tiles have no sourced unit prices yet. They are an allowance, kept separate from the sourced total.
