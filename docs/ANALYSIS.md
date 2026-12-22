# ArchiCraft AI: Pipeline Analysis, Bylaw Traceability & Data Integration

**Document Version:** 1.0.0 (Phase 1 Analysis Deliverable)  
**Date:** 19 November 2026  
**Audience:** Architectural Computation Engineers, Software Architects, Academic Evaluators  

---

## 1. Executive Summary

This document presents a comprehensive, read-only architectural inspection of ArchiCraft AI's end-to-end design synthesis pipeline. The investigation traces an archetypal Pakistani residential request:
> **"10 Marla, 4 bedrooms, double storey with car porch in Lahore"**

It maps how data flows through prompt parsing, bylaw retrieval, ArchiScript compilation, Shapely 2D geometry resolution, NetworkX Quality Gate validation, 3D volumetric extrusion, facade rendering, and Bill of Quantities (BOQ) estimation.

### Key Discoveries:
1. **Bylaw Disconnect**: The current RAG (`generation/pakistan_rag.py`) reads 53 unverified summary entries from `knowledge/pakistan_bylaws.jsonl` using Gemini embeddings (`gemini-embedding-001`). It injects advisory prose into the prompt but does **not** feed binding numeric constraints into the CAD compiler or Quality Gate.
2. **Side Setback Blind Spot**: In Lahore Development Authority (LDA) regulations (Clause 2.2.1, p. 12), a 10 Marla plot ($35'\text{-}0'' \times 65'\text{-}0''$) mandates a **5 ft side setback on one side**, a **10 ft front setback**, and a **7 ft rear setback**. However, the current ArchiScript grammar only defines `SETBACKS front <ft> rear <ft>`. Side setbacks are not parsed, and the 2D Quality Gate (`plan_geometry_engine.py`) only evaluates $y$-axis setbacks. A 10 Marla plan spanning the full 35 ft width ($18' + 17' = 35'$) completely bypasses the Quality Gate with zero errors.
3. **Unused Goldmine in `data/`**: `data/` contains **604 structured rules** in `data/rules/rules_table.jsonl` (with exact clauses, PDF pages, verbatim quotes, and validation statuses), **4,654 BM25-indexed text chunks** in `data/rag_db/`, **82 construction cost rows** in `data/d4_costs/costs.jsonl`, **45 real Pakistani plan cards** in `data/plan_cards/`, and **18 architectural facade presets** in `data/d8_facades/`. Currently, **zero lines of code in the generation pipeline load or query `data/`**.

---

## 2. End-to-End Pipeline Trace: 10 Marla Lahore Residence

### 2.1 Request Entry & Brief Reading (`api_server.py` & `generation/brief_parser.py`)
1. **Entry Point**: A POST request arrives at `/api/generate` or `/api/regenerate` ([api_server.py:1358-1510](file:///c:/Users/m/OneDrive/Desktop/New%20folder/api_server.py#L1358-L1510)).
2. **Site Parsing (`read_site()`)**:
   - Matches `"10 marla"` via regex ([brief_parser.py:393](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py#L393)).
   - Hardcoded lookup: `_MARLA_TYPICAL[10]` returns width $W = 35.0'\text{ ft}$, length $L = 65.0'\text{ ft}$ ([brief_parser.py:352](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py#L352)).
   - Marla area factor: Hardcoded `MARLA_SQFT = 225.0` ([brief_parser.py:351](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py#L351)).
   - Setback extraction ([brief_parser.py:438-445](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py#L438-L445)): Only scans for `front` and `rear` setbacks in prompt text. Defaults to `0.0` ("architect_decides") if unstated. Side setback is completely ignored.
3. **Requirement Extraction (`parse_brief()`)**:
   - Detects `double storey` $\rightarrow$ `floors = 2` ([brief_parser.py:424-436](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/brief_parser.py#L424-L436)).
   - Identifies room counts: 4 bedrooms, car porch, lounge, drawing room, kitchen.

### 2.2 Legacy Bylaw RAG (`generation/pakistan_rag.py`)
1. **Invocation**: `build_planner_context(brief, plot_w=35.0, plot_l=65.0, floors=2)` ([pakistan_rag.py:209](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/pakistan_rag.py#L209)).
2. **Retrieval**:
   - Calls Google Gemini Embeddings API (`gemini-embedding-001`) via HTTP to create a 768-dim query vector ([pakistan_rag.py:73-88](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/pakistan_rag.py#L73-L88)).
   - Performs dot product against `knowledge/pakistan_bylaws_vectors.npz` (53 rows).
   - Combines vector similarity with metadata keyword affinity (`LDA`, `Lahore`, `10 marla`).
3. **Output**:
   - Returns un-cited prose lines prefixed with:
     `=== PAKISTAN ARCHITECTURAL & BYLAW PLANNER BRAIN (ADVISORY CONTEXT — NOT A STOPPER) ===`
   - Explicitly instructs the LLM: *"These are PLANNER REFERENCES, NOT hard blockers — ALWAYS honor the client's explicit requirements (such as custom setbacks, zero setbacks) first."* ([pakistan_rag.py:237-240](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/pakistan_rag.py#L237-L240)).
   - **Crucial Limitation**: No structured numeric limits (FAR, coverage, side setback, room minimums) are returned or passed to the compiler.

### 2.3 Synthesis & Staged LLM Generation (`generation/gemini_cad_engine.py`)
1. **Context Assembly (`prepare_design_context()`)**:
   - Checks `ctx["front_sb"]` and `ctx["rear_sb"]`. If not explicitly dictated in prompt, both become `0.0` ([gemini_cad_engine.py:1577](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/gemini_cad_engine.py#L1577)).
2. **Staged Synthesis (`_staged_synthesis()`)**:
   - Generates Ground Floor (LEVEL 0) first via Gemini.
   - Ground floor ArchiScript candidate is received and evaluated via `_evaluate_script()` ([gemini_cad_engine.py:1731-1798](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/gemini_cad_engine.py#L1731-L1798)).

### 2.4 ArchiScript Parsing (`generation/design_script.py`)
1. **Grammar Structure**:
   ```text
   PLOT 35 x 65
   SETBACKS front 10 rear 7
   LEVEL 0 "GROUND FLOOR"
   ROWS
     18 COLS
       18 | CAR PORCH | car_porch | door: STREET | gate
       17 | DRAWING ROOM | drawing | door: CAR PORCH
     ...
   ```
2. **Geometric Tree Building**:
   - Root `ROWS` bands sum to plot length: $\sum \text{depth} = 65.0'\text{ ft}$.
   - Child `COLS` slices sum to plot width: $\sum \text{width} = 35.0'\text{ ft}$.
   - The recursive spatial tree assigns bounding boxes: $(x, y, x + w, y + l)$.

### 2.5 2D CAD Validation & Quality Gate (`generation/plan_geometry_engine.py`)
1. **Geometric Partition Checks**:
   - `TILING_GAP`: Ensures $\text{Area}(\text{Plot}) - \text{Area}(\bigcup \text{Rooms}) \le 1.0\text{ sq ft}$ ([plan_geometry_engine.py:1450-1452](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1450-L1452)).
   - `OVERLAP`: Intersections between room boxes must be $\le 0.5\text{ sq ft}$ ([plan_geometry_engine.py:1455-1458](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1455-L1458)).
   - `OUTSIDE_PLOT`: No room may extend beyond plot polygon ([plan_geometry_engine.py:1459-1461](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1459-L1461)).
2. **Setback Validation**:
   - Evaluates `y1 < front_sb` $\rightarrow$ `SETBACK_FRONT` error ([plan_geometry_engine.py:1472](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1472)).
   - Evaluates `y2 > plot_l - rear_sb` $\rightarrow$ `SETBACK_REAR` error ([plan_geometry_engine.py:1476](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1476)).
   - **Side Setback Evaluation**: **NONE**. The code does not check $x$-coordinates against any side setback boundary.
3. **Circulation & Door Sweep Verification**:
   - `DOOR_NO_SHARED_WALL`: Checks that candidate door coordinates touch both spaces by at least 3.0 ft ([plan_geometry_engine.py:634](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L634)).
   - `DOOR_SWING_CLASH`: Computes $90^\circ$ swept arcs for all active door leaves. If two arcs intersect, triggers warning ([plan_geometry_engine.py:638](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L638)).
   - `UNREACHABLE`: Builds a NetworkX directed graph from `STREET` / `PORCH` through intermediate doors. Any space disconnected from circulation triggers error ([plan_geometry_engine.py:1512](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1512)).
   - `WALK_THROUGH_BEDROOM`: Flags if public circulation routes through private bedrooms ([plan_geometry_engine.py:1528](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1528)).
4. **Daylight & Ventilation**:
   - `LANDLOCKED`: Habitable bedrooms and lounges must touch an exterior boundary ($y \le \text{front\_sb}$, $y \ge L - \text{rear\_sb}$) or an internal `OTS` courtyard ([plan_geometry_engine.py:1561](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/plan_geometry_engine.py#L1561)).
5. **Quality Gate Failure Modes**:
   - Most frequent failures: `[DOOR_NO_SHARED_WALL]` (LLM attempts door between diagonal rooms), `[UNREACHABLE]` (cascade effect of broken door), and `[LANDLOCKED]` (bedroom placed in central band without OTS).

### 2.6 3D Volumetric Extrusion (`generation/massing_render.py`)
1. **Vertical Massing Generation**:
   - Ground floor: Extruded from plinth $z = 2.5'\text{ ft}$ (`PLINTH_H`) to $z = 13.5'\text{ ft}$ (hardcoded $11.0'\text{ ft}$ height, [massing_render.py:28, 53](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/massing_render.py#L28-L53)).
   - First floor: Extruded from $z = 13.5'\text{ ft}$ to $z = 24.0'\text{ ft}$ (hardcoded $10.5'\text{ ft}$ height, [massing_render.py:54](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/massing_render.py#L54)).
   - Parapet wall: Hardcoded `PARAPET_H = 3.0` ft ([massing_render.py:29](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/massing_render.py#L29)).
   - Mumty stair tower: Hardcoded `MUMTY_H = 8.5` ft ([massing_render.py:30](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/massing_render.py#L30)).
2. **Output**:
   - Produces `three_d_model.nodes` for Three.js WebGL rendering.
   - Renders 4 static axonometric isometric views (`view3d_front_right`, `view3d_front_left`, etc.).

### 2.7 Front Elevation Projection (`generation/massing_render.py`)
- Renders 4 architectural variations: Modern Contemporary, Classical Traditional, Minimalist Timber & Stone, Spanish Villa ([massing_render.py:480-820](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/massing_render.py#L480-L820)).
- Facade projections strictly align with ground floor porch plinths and upper balcony edges derived from the 2D layout.

### 2.8 Bill of Quantities & Cost Estimation (`api_server.py` & `gemini_cad_engine.py`)
1. **Area Aggregation**: Sums covered floor area:
   $$\text{Total Covered Area} = A_{\text{GF}} + A_{\text{FF}} \approx 3,350\text{ sq ft}$$
2. **Hardcoded Rates**:
   - In `gemini_cad_engine.py:2914-2925`:
     - Grey structure: **Rs. 3,400 / sq ft**
     - Finishing: **Rs. 3,100 / sq ft**
     - Cement bags: **0.45 bags / sq ft**
     - Steel: **0.004 tons (4 kg) / sq ft**
     - Bricks: **28 bricks / sq ft**
     - Sand: **1.8 cft / sq ft**
     - Crush: **1.4 cft / sq ft**
   - In `api_server.py:299-336` (`CostEstimator`):
     - Standard tier grey: Rs. 3,300 / sq ft, finishing: Rs. 2,700 / sq ft.
     - Steel rebar: 3.85 kg / sq ft, bricks: 26.5 / sq ft.
3. **Traceability**: Hardcoded string `"Verified 2026 Pakistan Construction Rates"` with **zero citation** of source publication, city index, or quotation date.

---

## 3. Analysis of Side Setbacks & ArchiScript Grammar

### 3.1 The 10 Marla Lahore Discrepancy
- **LDA Building & Zoning Regulations 2019 (Amended 2020)**:
  - **Clause 2.2.1 (p. 12)**:
    - *Plot Category*: Above 5 Marla up to 10 Marla.
    - *Front Setback*: **10 ft** (3.05 m)
    - *Rear Setback*: **7 ft** (2.13 m)
    - *Side Setback*: **5 ft** (1.52 m) on **one side**.
    - *Max Ground Coverage*: **70%** (Clause 2.2.3, p. 13).
- **Current Behavior in Engine**:
  - For 10 Marla ($35' \times 65'$), the sample script in `design_script.py` and generated plans allocate:
    - Band 1: `18 | CAR PORCH` + `17 | DRAWING ROOM` $= 35'\text{ ft}$.
    - Band 2: `24 | TV LOUNGE` + `11 | STAIR` $= 35'\text{ ft}$.
    - Band 3: `18 | MASTER BEDROOM` + `10 | BATH` + `7 | OTS` $= 35'\text{ ft}$.
  - The building footprint spans from $x = 0$ to $x = 35$ across its entire depth.
  - **Does the Quality Gate catch this?**
    **NO.** The Quality Gate has no concept of side setbacks. It verifies only that rooms fit within the $35\text{ ft}$ plot width (`OUTSIDE_PLOT`).
  - **Actual Coverage**: $35 \times (65 - 10 - 7) = 35 \times 48 = 1,680\text{ sq ft}$ ($73.8\%$ of plot area $2,275\text{ sq ft}$), which also **exceeds the 70% LDA ground coverage maximum** ($1,592.5\text{ sq ft}$) by $87.5\text{ sq ft}$!

### 3.2 Impact on ArchiScript Grammar
ArchiScript enforces strict conservation of width and depth:
$$\sum \text{Col Widths} = \text{Plot Width}$$
To represent a 5 ft side setback without breaking the grammar:
1. One outer column in each band must be designated as an open side passage/setback:
   ```text
   35 COLS -> 5 | SIDE PASSAGE | open | 30 ...
   ```
2. Or the ArchiScript header must support:
   ```text
   SETBACKS front 10 rear 7 side 5
   ```
   where the compiler validates that enclosed rooms do not occupy the side setback strip unless specifically authorized (e.g. car porch canopy under LDA 2.1.4).

---

## 4. Inventory of `data/`

The `data/` directory contains 488 files organized across 15 structured directories:

| Directory | Primary Files | Schema / Format | Row Count | Usable Pipeline Fields |
| :--- | :--- | :--- | :---: | :--- |
| **`data/rules/`** | `rules_table.jsonl`, `rules_table.csv` | Structured JSONL/CSV | **604 rows** | `rule_id`, `authority`, `city`, `plot_min_marla`, `plot_max_marla`, `parameter` (`front_setback_ft`, `rear_setback_ft`, `side_setback_ft`, `max_ground_coverage_pct`, `max_storeys`, `max_height_ft`, `min_habitable_room_area_sqft`, `min_kitchen_area_sqft`), `value`, `clause`, `pdf_page`, `quote`, `status`. |
| **`data/rag_db/`** | `docs.jsonl`, `bm25.json`, `index_info.json` | JSONL + Precomputed BM25 Inverted Index | **4,654 docs** (13,382 terms) | `id`, `collection` (`regulations`, `codes`, `rules`, `guidelines`, `examples`, `plan_cards`, `facades`), `text`, `meta` (`authority`, `city`, `doc_id`, `in_force`, `topics`), `citation` (`document`, `section`, `pdf_pages`). |
| **`data/d2_regulations/`** | `regulation_clauses.jsonl`, `documents.csv` | JSONL & CSV | **1,502 clauses**, 34 docs | Raw clause text from 17 bylaws, sections, sub-clauses, full statutory wording. |
| **`data/d3_standards/`** | `code_clauses.jsonl`, `seismic_zones.jsonl` | JSONL | **1,423 code clauses**, 378 tehsils | BCP-2016 Fire Code, BCP-2007 Seismic Code, seismic zones and PGA values per Pakistani tehsil. |
| **`data/d4_costs/`** | `costs.jsonl`, `schema.json` | JSONL | **82 cost items** | Verified market rates for Lahore, Islamabad, Karachi, Rawalpindi (dated Oct 2026). Grey structure & finishing rates per sq ft, labor, material unit costs with sources (PBS, Zameen, Avenir). |
| **`data/d5_boq/`** | `materials.jsonl`, `quantity_factors.jsonl` | JSONL | **25 materials**, 64 factors | Engineering material specifications (bricks, rebar grade 60, cement), structural consumption coefficients per sq ft with formulas. |
| **`data/plan_cards/`** | `plan_cards.jsonl` | JSONL | **45 plan cards** | Real Pakistani house plans (5, 7, 10 Marla, 1 Kanal) with room schedules, zoning coordinates, clear widths, road side. |
| **`data/d8_facades/`** | `facade_presets.jsonl` | JSONL | **18 facade presets** | Architectural styles (contemporary, classical, minimalist, traditional), color palettes (hex), material tags, window styles, 3D `render_params`. |
| **`data/d8_room_norms/`**| `room_norms.jsonl` | JSONL | **12 norms** | Minimum and typical areas and dimensions derived from Pakistani plan dataset (master bed, kitchen, bath, lounge). |
| **`data/source_docs/`** | `_text/*.jsonl` | 17 JSONL files | 17 documents | Full extracted text by PDF page for LDA 2019, CDA 2020/2023, RDA 2007, DHA Lahore 2014/2026, DHA IR 2022/2023, Bahria 2008, Fire Code 2016, Seismic Code 2007. |

### 4.1 Rules Table Status Breakdown (`data/rules/rules_table.jsonl`)
- `verified_quote`: **202 rows** (verbatim text found in official PDF)
- `verified_quote_ocr_needs_human_check`: **7 rows** (CDA 2020 OCR)
- `verified_quote_unofficial_copy`: **5 rows** (Bahria unofficial PDF)
- `read_from_page_image_needs_check`: **52 rows** (Bahria image tables)
- `secondary_copy_image_read_needs_check`: **257 rows** (CDA schedules from secondary source)
- `reference_only_superseded`: **81 rows** (CDA 1993, superseded by 2020)

---

## 5. Pipeline Gap Analysis

| Pipeline Component | What Component Needs | What `data/` Supplies | Identified Gap & Required Action |
| :--- | :--- | :--- | :--- |
| **Bylaw Ingestion** | Binding setbacks (front, rear, side), max coverage %, max storeys, FAR, min room dimensions. | 604 rows in `rules_table.jsonl` covering LDA, DHA Lahore, RDA, DHA Islamabad, Bahria, CDA with clause & page. | **Current code reads 0 rows from `data/`**. Replace `pakistan_rag.py` with deterministic `RuleRetriever` querying `rules_table.jsonl`. |
| **Regional Scope** | National coverage (Punjab, ICT, Sindh, KP, Balochistan). | Text PDFs for Punjab & ICT. **Zero** source PDFs for Karachi (SBCA), Peshawar, Quetta. | Implement **secondary fallback** for Karachi, Peshawar, Quetta from legacy `knowledge/` summaries, flagged as `source_quality: secondary`. |
| **ArchiScript Compiler** | Enforce side setback on 10 Marla and 1 Kanal plots. | LDA Clause 2.2.1 mandates 5 ft side setback on 10 Marla. DHA mandates 5 ft side space. | Extend ArchiScript parser to accept side setback or insert an automatic side passage column; validate total building width $\le W - \text{side\_sb}$. |
| **Quality Gate** | Enforce room area minimums, kitchen size, air-well dimensions, and side setbacks. | Clause 5.2.2: Min bed 100 sq ft (width $\ge 8'$), min kitchen 50 sq ft (width $\ge 6'$), air-well 50 sq ft (width $\ge 6'$). | Add bylaw validator checks to `plan_geometry_engine.py` quoting exact clauses upon failure. |
| **3D Extrusion** | Storey heights, parapet heights, mumty limits. | Clause 2.2.2(b): Min clear height 9.5 ft; Clause 5.1.10: Parapet/boundary rules; Facade presets `render_params`. | Parameterize `level_heights()` in `massing_render.py` to read storey height and parapet height from `BylawContext`. |
| **Elevation Styles** | Facade color palettes, materials, window/door styles. | 18 facade presets in `facade_presets.jsonl` with hex colors and material tags. | Connect `massing_render.render_all_elevation_styles()` to `facade_presets.jsonl` tokens. |
| **Cost Estimation** | Accurate 2026 market rates by city and material consumption coefficients. | 82 cost rows in `costs.jsonl` (Lahore, Islamabad, Rawalpindi, Karachi; Oct 2026); 64 quantity factors in `quantity_factors.jsonl`. | Replace hardcoded rates in `CostEstimator` and `gemini_cad_engine.py` with dynamic lookup from `costs.jsonl` citing date and source. |
| **Output Compliance** | Statutory compliance report with clause citations on blueprint sheets and BOQ. | Verbatim quotes, clauses, and pages in `rules_table.jsonl` and `docs.jsonl`. | Populate `bylaw_defaults` in `compliance_checklist()` with resolved `citations` list. |

---

## 6. Proposed Architecture for Phase 2: Hybrid Deterministic RAG

```mermaid
flowchart TD
    subgraph Input
        Q["Client Brief:\n'10 Marla, 4 beds in Lahore'"]
    end

    subgraph "Hybrid RAG Engine (generation/rag/)"
        Router["Query Router\n(Extract authority, city, plot size, storeys)"]
        
        subgraph "Layer 1: Deterministic Rule Engine"
            RT["data/rules/rules_table.jsonl"] --> RL["Exact Filter:\nauthority=LDA, plot=10 marla"]
            RL --> StatusPolicy{"Status Policy Check"}
            StatusPolicy -- "verified_quote" --> Binding["Binding BylawContext\n(Front: 10', Rear: 7', Side: 5', Coverage: 70%)"]
            StatusPolicy -- "needs_check" --> Warn["Unverified Value\n(Flagged with warning)"]
            StatusPolicy -- "superseded" --> Reject["Suppressed / Never Used"]
        end
        
        subgraph "Layer 2: Offline BM25 Engine"
            Docs["data/rag_db/docs.jsonl"]
            BM25["data/rag_db/bm25.json\n(13,382 terms pre-indexed)"] --> PureBM25["Pure Python Postings Scorer\n(0 external dependencies)"]
            PureBM25 --> TopK["Top-K Clauses & Guidelines\n(Fire code, seismic PGA, plan cards)"]
        end

        subgraph "Fallback Engine"
            KB["data/fallback/secondary_cities.jsonl\n(Karachi, Peshawar, Quetta)"] --> FallbackCtx["Secondary Fallback\n(source_quality: secondary)"]
        end
    end

    subgraph Pipeline Consumers
        Binding --> AST["ArchiScript Compiler\n(Setbacks & coverage constraints)"]
        Binding --> QG["Quality Gate Validator\n(Min room sizes & side setback checks)"]
        Binding --> M3D["3D Massing Engine\n(Storey clear height: 9.5')"]
        TopK --> Prompts["LLM Prompt Few-Shot Context\n(Plan card layout reference)"]
        Binding --> Compliance["Blueprint Sheet Compliance Block\n(Exact clause & page citations)"]
    end

    Q --> Router
    Router --> RL
    Router --> PureBM25
    Router -- "City == Karachi / Quetta" --> FallbackCtx
```

### 6.1 Strict Status Policy
1. **`verified_quote` (202 rows)**: Fully authoritative. Used as binding geometric constraints in compiler and quality gate.
2. **`verified_quote_ocr_needs_human_check` / `secondary_copy_image_read_needs_check` (316 rows)**: Returned with status flag `unverified = True` and a logged warning.
3. **`reference_only_superseded` (81 rows)**: **Never returned** for active compliance calculation. Suppressed by default.
4. **Conflict Resolution**: If two in-force documents conflict, the newest edition is selected (`in_force == "yes_latest_available"`), and the conflict is recorded in `BylawContext.conflicts`.

---

## 7. Conclusion & Next Steps (Transition to Phase 2)

This analysis confirms all assertions in the task brief:
- The existing RAG reads unverified summaries from `knowledge/` and has zero influence over geometric enforcement.
- Side setbacks mandated by LDA for 10 Marla houses are currently neither compiled nor checked.
- `data/` contains rich, high-quality, verified data capable of providing full traceability down to the clause and page number across all design outputs.

**Next Immediate Action (Phase 2)**:
Implement the hybrid `RuleRetriever` and `BM25Retriever` in a new package `generation/rag/` that loads `data/rules/rules_table.jsonl` and `data/rag_db/`, outputs a strongly typed `BylawContext`, and establishes offline deterministic retrieval.
