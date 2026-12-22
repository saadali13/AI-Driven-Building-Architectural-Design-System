# ArchiCraft AI: Unified RAG Architecture & Data Integration Design

## 1. Architectural Overview & Design Philosophy

ArchiCraft AI uses a **deterministic, geometry-first CAD engine** tailored for Pakistani residential architecture. The pipeline enforces a strict separation between:
1. **Statutory Building Bylaws & Quality Gates** (100% deterministic, zero hallucination, clause-level legal provenance).
2. **Generative LLM Spatial Synthesis** (Gemini 3 models via `google-genai` SDK producing declarative ArchiScript).
3. **Parametric CAD Geometry & Validation Engines** (Shapely, NetworkX, Matplotlib Agg, ezdxf, Three.js 3D extrusion).

```mermaid
flowchart TD
    UserPrompt["User Architectural Brief"] --> BriefParser["Brief Parser & Classifier"]
    BriefParser --> Feasibility["Feasibility Engine\n(Frontage & Density Solver)"]
    Feasibility --> RAG["Unified Hybrid RAG\n(archicraft.sqlite)"]
    
    subgraph DataAssets ["data/db/archicraft.sqlite & data/"]
        RulesTable["rules & rules_fts (604 rows)"]
        SourceDocs["source_docs_fts (1,397 pages)"]
        RoomNorms["room_norms (12 empirical)"]
        CostsTable["costs & costs_fts (82 rates)"]
        BOQFactors["quantity_factors (64 factors)"]
        ClimateData["climate (10 zones)"]
        SeismicZones["seismic_zones (378 tehsils)"]
        FacadeStyles["facades (18 styles)"]
    end

    RAG --> BylawCtx["Parametric BylawContext"]
    BylawCtx --> Gemini["Gemini CAD Engine\n(gemini-3.6-flash)"]
    Gemini --> ArchiScript["ArchiScript CAD DSL"]
    ArchiScript --> GeomEngine["Shapely Plan Geometry Engine"]
    GeomEngine --> QualityGates["Quality Gates\n(Geometry, Structure, Bylaws, Stairs)"]
    QualityGates -->|PASS| Output["2D Blueprint Sheets / 3D Model / BOQ Cost"]
    QualityGates -->|FAIL| UIReview["UI CAD Audit Report & Red FAIL Notification"]
```

### 1.1 Retrieval Mechanism: BM25 Lexical Inverted Index (Zero Vector / Dense Embedding Dependencies)
The system uses **BM25 lexical search over pre-computed inverted index postings (`data/rag_db/bm25.json` and `docs.jsonl`)** and **Deterministic Rule Lookups (`data/rules/rules_table.jsonl`)**.
* **Active Runtime Engine**: `generation/rag/bm25_retriever.py` loads `data/rag_db/bm25.json` and `data/rag_db/docs.jsonl` directly in pure Python (0 external dependencies, <5ms retrieval). `generation/rag/rule_retriever.py` queries `data/rules/rules_table.jsonl` for deterministic numerical limits.
* **Offline SQLite FTS5 Tables**: `data/db/archicraft.sqlite` contains compiled FTS5 virtual tables (`source_docs_fts`, `rules_fts`, `costs_fts`) created by `scripts/build_data_db.py`. These serve as offline validation repositories and query audit assets, but are NOT accessed during the active generation loop.
* **No Vector Database**: There is no vector database (e.g. Chroma, FAISS, Pinecone) and no embedding model in the active generation pipeline.
* **Why BM25 is used**: Municipal regulations require exact verbatim clause and numerical matching (e.g., *"Clause 6.4.1"*, *"tread 10 inches"*, *"Schedule-2"*). Dense vector embeddings introduce cosine similarity drift that frequently retrieves the wrong municipal authority or hallucinated dimensions.
* **Accurate Mapping to RAG Architecture**:
  1. *Unstructured Branch*: BM25 lexical keyword / clause search via `data/rag_db/bm25.json` -> Verbatim Statutory Citations.
  2. *Structured Branch*: Deterministic rule lookups from `data/rules/rules_table.jsonl` via `RuleRetriever` & envelope math (`setbacks`, `coverage`, `FAR`).
  3. *Core LLM*: Receives user brief + Statutory Room Budget Table + Verbatim Legal Citations.
  4. *Verification Gates*: Deterministic geometric CAD and BCP-2007 structural quality gates before rendering.

---

## 2. Unified SQLite Database Schema (`data/db/archicraft.sqlite`)

The unified SQLite database compiles all curated datasets into indexed relational and FTS5 virtual tables:

| Table Name | Primary Key | Total Records | Indexing & FTS5 | Role & Trust Level |
| :--- | :--- | :--- | :--- | :--- |
| `rules` | `rule_id` | 604 | `(authority, parameter)`, `(authority, plot_size_min_marla, plot_size_max_marla)` | **Statutory Rules**: Primary municipal regulations (LDA, CDA, RDA, DHA, Bahria). |
| `rules_fts` | virtual | 604 | Porter Unicode tokenizer | Full-text search over rule parameters, quotes, and clauses. |
| `source_docs_fts`| virtual | 1,397 | Porter Unicode tokenizer | Full-text search over 1,397 raw text pages from official gazette PDFs. |
| `room_norms` | `norm_id` | 12 | `norm_id` | **Empirical**: Typical sizes from 5 Marla plans; strictly non-binding, labelled `typical (unverified)`. |
| `costs` | `cost_id` | 82 | `(city, category, quality_tier)` | **Costing**: City and tier-specific composite rates; marked `source_not_checked`. |
| `costs_fts` | virtual | 82 | Porter Unicode tokenizer | Full-text search over cost descriptions and sources. |
| `quantity_factors`| `factor_id` | 64 | `factor_id` | **BOQ**: Material consumption formulas per sq ft of covered area. |
| `climate` | `zone_id` | 10 | `zone_id` | **Climate**: Regional weather extremes, rainfall, and insulation guidelines. |
| `standards` | `std_id` | 9 | `std_id` | **Building Standards**: Structural rules-of-thumb; labelled `engineering_default_unverified`. |
| `seismic_zones` | `loc_id` | 378 | `(tehsil)` | **Seismic Provisions**: BCP-2007 seismic hazard zones for 378 tehsils. |
| `facades` | `preset_id` | 18 | `preset_id` | **Facade Styling**: Architectural exterior color schemes and fenestration styles. |
| `reference_plans`| `card_id` | 45 | `card_id` | **Reference Examples**: Traced reference plans; labelled `reference example (unverified, third-party source)`. |

---

## 3. Data Governance & Trust Level Classification

ArchiCraft strictly enforces transparent trust labeling:
1. **Verified Statutory (`verified_quote`)**:
   Must have a primary gazette source document, clause number, verified PDF page number, and exact verbatim quote.
2. **Empirical Typical (`typical (unverified)`)**:
   Room dimension norms derived from real-world 5 Marla housing layouts. Used only to populate initial room budget recommendations, never enforced as municipal minimums.
3. **Engineering Defaults (`engineering default, unverified`)**:
   Structural spans (16/18 ft slab span, 20/24 ft beam span, 4.5 ft cantilever), soft-storey thresholds (60%), and stair headroom (7.0 ft).
4. **Secondary Fallback / Unchecked (`source_not_checked` / `needs_engineer_review`)**:
   Construction cost rates citing secondary published guides or contractor surveys where external URLs were not live-scraped. If a requested city is absent, the system flags `needs_engineer_review` and discloses the national min-max rate range.
5. **Reference Examples (`reference example (unverified, third-party source)`)**:
   All 38 reference plans from third-party CAD repositories are strictly kept out of generation paths and exportable sheets.
