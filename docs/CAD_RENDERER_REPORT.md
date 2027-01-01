# Architectural CAD Drawing Model & High-Detail Renderer Report

**Date**: November 21, 2026  
**Status**: COMPLETE & VERIFIED  
**Test Suite**: 140/140 PASSED (100%) in 59.79s  
**Reference Target**: Project `archi_35x65_modern_con_e0f863` (35'-0" x 65'-0", 10 Marla, DHA_LAHORE, 3 Storeys)  
**Output Directory**: `output/preview/render_v2/`  

---

## Executive Summary
This milestone transforms ArchiCraft AI's floor plan drafting from rudimentary block outlines into high-precision, publication-grade architectural CAD drawings in **both** the exported CAD sheets (PNG 300 DPI, layered AutoCAD DXF, vector SVG, and presentation PDF) and the interactive workspace canvas (`ArchitecturalCanvas.tsx`).

### Core Accomplishments
1. **Canonical Drawing Model (`generation/drawing_model.py`)**: A single unified intermediate representation (IR) that compiles floor plan geometry into discrete drafting primitives (solid wall poche polygons with cutouts, doors with 90° swept arcs and tag badges, windows with 3-line glazing and sills, scaled furniture instances, material hatches, 4-sided dimension chains with 45° ticks, structural grid bubbles, and room labels with text halo).
2. **Zero Mutation Guarantee**: Proven via SHA-256 hash immutability testing (`tests/test_drawing_model.py::test_layout_hash_immutability`). The input layout JSON remains 100% byte-identical before and after rendering.
3. **Realistic Furniture & Fixtures Catalog (`generation/furniture_catalog.py`)**: Dimensioned strictly from *Neufert Architects' Data 4th Edition* and *Architectural Graphic Standards 12th Edition*. Every dimension is marked `"engineering default, unverified"`. Includes a deterministic placement engine ensuring zero collisions with door swings (2.5 ft clear approach corridors) and room boundaries.
4. **Resolution of Image 2 Deficiencies**:
   - **Unified Side Setback**: Fragmented passage rooms are unified into one continuous open strip with boundary walls and a single clear label.
   - **Open Exterior Convention**: Lawns and car porches are rendered as open exterior spaces with dashed boundary lines instead of heavy interior partition cuts.
   - **Elimination of White Label Boxes**: Replaced clumsy opaque white bounding boxes with professional SVG/Matplotlib text halos (`stroke="white" strokeWidth="3.5" paintOrder="stroke fill"`), ensuring zero occlusion of underlying drawing details.
5. **Multi-Format CAD Export Pipeline (`generation/drawing_renderer.py`)**:
   - **PNG**: 300 DPI full-bleed blueprint sheets with line-weight hierarchy.
   - **AutoCAD DXF**: Standard AIA layered format (`A-WALL`, `A-DOOR`, `A-GLAZ`, `A-FURN`, `A-DIMS`, `A-GRID`, `A-TEXT`).
   - **SVG**: Clean, responsive vector graphics.
   - **PDF**: Architect's presentation vector sheets.
6. **12 Diverse Plans Rendered**: Rendered across micro (1 Marla), 3 Marla, 5 Marla, 7 Marla, 10 Marla, and 1 Kanal plot sizes.

---

## Part 0: Closed Review Items (Evidence-Based)

### (a) AST Arithmetic Hardcoding Elimination
- **Finding**: Arithmetic literals (`225.0`, `35.0`, `65.0`, `65.0`) were identified in `generation/gemini_cad_engine.py`, `generation/plan_geometry_engine.py`, and `generation/rag/hybrid_rag.py`.
- **Resolution**:
  - Replaced with canonical constants in `generation/engineering_defaults.py`: `DEFAULT_MARLA_SQFT = 225.0`, `CDA_MARLA_SQFT = 250.0`, `DEFAULT_CAD_VIEWPORT_REFERENCE_DIM_FT = 35.0`, and `DEFAULT_MIN_DINING_AREA_SQFT = 65.0`.
  - Added statutory `RuleRetriever.get_authority_marla_sqft(authority)` in `generation/rag/rule_retriever.py` to query statutory `marla_sqft` column directly from `data/rules/rules_table.jsonl`.
  - Extended AST scanner in `tests/test_parameterized_matrix.py` to visit `ast.BinOp` operations with plot, area, and marla variables.
  - **Evidence**: `C:\Python314\python.exe -m pytest tests/test_parameterized_matrix.py` -> **20/20 PASSED (0 violations)**.

### (b) Structural Continuity & Upper Wall Load Path Checks
- **Finding**: Spanning an upper wall across open ground or an open porch is structurally unfeasible, whereas spanning an upper wall over an enclosed ground-floor room requires a transfer beam designed by a licensed engineer.
- **Resolution**:
  - Updated `StructuralQualityGate._check_upper_wall_load_paths()` in `generation/structural_gate.py`:
    - Midpoint wall bearing evaluation against lower walls (`DEFAULT_WALL_BEARING_TOLERANCE_FT = 0.75`).
    - Upper wall spanning over an open porch or lawn flags `FLOATING_UPPER_WALL` error.
    - Upper wall spanning over an enclosed room (span $\le 20\text{ ft}$) emits a `TRANSFER_BEAM` advisory warning with mandatory licensed engineer disclaimer: *"Preliminary automated check. Final structural design must be done and signed by a licensed structural engineer."*
    - Upper wall spanning $> 20\text{ ft}$ without ground-floor support flags `FLOATING_UPPER_WALL`.
  - Added real layout continuity tests and negative tests in `tests/test_structural_gate_continuity.py`.
  - **Evidence**: `C:\Python314\python.exe -m pytest tests/test_structural_gate_continuity.py` -> **6/6 PASSED (100%)**.

### (c) Runtime Retrieval Documentation
- Updated `docs/RAG_DESIGN.md` and `docs/SYSTEM_VERIFICATION_REPORT_2026-11-20.md` to state clearly that active runtime retrieval executes via `data/rag_db/bm25.json` postings and `data/rules/rules_table.jsonl`, while SQLite FTS5 in `data/db/archicraft.sqlite` is an offline asset.

---

## Part 1: Renderer Audit Comparison

| Feature / Drafting Element | Previous Workspace Canvas (Image 2) | Previous CAD Sheet Renderer (Image 3) | New Canonical Drawing Model (V2) |
| :--- | :--- | :--- | :--- |
| **Wall Representation** | Double outlines with patterned fill; no true cutouts | Solid black poche; shared wall cutouts | Solid dark slate poche (`#1E293B`, 9" ext, 4.5" int) with true geometric cutouts |
| **Door Presentation** | Segmented straight leaf + arc | Straight leaf + dashed arc | Scaled leaf line + 90° swept arc + tag circle (D1..Dn) |
| **Window Fenestration** | Rectangular wall cutouts | 2-line openings with glass line | True 3-line glazing (exterior sill, center glass `#0284C7`, interior casing) + tag (W1..Wn) |
| **Furniture Details** | Generic bounding boxes | Procedural lines/arcs | Scaled architectural vector symbols (*Neufert* standards) with internal detail lines/rects |
| **Side Setbacks** | Fragmented broken strips with multiple labels | Open margin | Unified continuous open strip with boundary wall and single clean label |
| **Room Labels** | Opaque white boxes blocking drawings | Plain text with bbox | Dual-tier text with clean white halo (`paintOrder: stroke fill`), zero occlusion |
| **Dimensions** | 2-sided overall plot dimensions | 4-sided dimension chains | 4-sided dimension chains with 45° architectural ticks and witness lines |
| **Structural Grids** | None | Circular bubbles | Grid bubbles (1..N along X, A..G along Y) with dashdot centerlines |
| **Material Hatches** | OTS hatch only | Hardcoded hatches | Material-specific hatches: lawn stipple, ceramic tile grid, OTS cross-hatch, paver joints |
| **Export Formats** | Viewport SVG only | Matplotlib PNG only | PNG (300 DPI), layered AutoCAD DXF (R2010), vector SVG, presentation PDF |

---

## Part 2: Furniture & Fixtures Catalog Standards

All furniture dimensions and placement clearances are defined in [`generation/furniture_catalog.py`](file:///c:/Users/m/OneDrive/Desktop/New%20folder/generation/furniture_catalog.py). Every item is marked `"engineering default, unverified"`:

| Item Identifier | Name | Footprint ($W \times L$) | Statutory / Design Source | Clearance Rules |
| :--- | :--- | :--- | :--- | :--- |
| `bed_king` | King Size Bed with Headboard | $6.50'\times 6.75'$ | *Neufert Architects' Data 4th Ed. p. 257* | 2.5 ft side aisle, 3.0 ft approach corridor |
| `bed_queen` | Queen Size Bed with Headboard | $5.00'\times 6.50'$ | *Neufert Architects' Data 4th Ed. p. 257* | 2.5 ft side aisle, 3.0 ft approach corridor |
| `bed_single` | Single Bed with Headboard | $3.50'\times 6.50'$ | *Neufert Architects' Data 4th Ed. p. 257* | 2.0 ft side aisle |
| `bedside_table` | Bedside Nightstand | $1.50'\times 1.50'$ | *Architectural Graphic Standards 12th Ed.* | Adjacent to bed headboard |
| `wardrobe` | Built-in Bedroom Wardrobe | $2.00'\times 6.00'$ | *Neufert Architects' Data 4th Ed. p. 258* | 3.0 ft pull-out door clearance |
| `vanity_unit` | Bathroom Basin & Vanity Unit | $2.75'\times 1.75'$ | *Neufert Architects' Data 4th Ed. p. 272* | 2.5 ft front standing space |
| `water_closet` | Water Closet (WC) with Cistern | $1.33'\times 2.25'$ | *Neufert Architects' Data 4th Ed. p. 271* | 2.5 ft legroom clearance |
| `shower_tray` | Walk-in Shower Enclosure | $3.25'\times 3.25'$ | *Neufert Architects' Data 4th Ed. p. 273* | Enclosed corner placement |
| `kitchen_counter_base` | Kitchen Working Base Counter | Run $\times 2.00'$ | *Neufert Architects' Data 4th Ed. p. 268* | 3.5 ft corridor to opposite counter |
| `kitchen_sink_double` | Stainless Steel Double Sink | $3.25'\times 1.75'$ | *Architectural Graphic Standards 12th Ed.* | Integrated in base counter run |
| `cooking_hob_4burner` | 4-Burner Built-in Gas Hob | $2.25'\times 1.75'$ | *Architectural Graphic Standards 12th Ed.* | Integrated in base counter run |
| `refrigerator` | Double-Door Refrigerator | $2.75'\times 2.50'$ | *Architectural Graphic Standards 12th Ed.* | 3.0 ft door swing clearance |
| `sofa_3seater` | 3-Seater Living Room Sofa | $6.75'\times 3.00'$ | *Neufert Architects' Data 4th Ed. p. 262* | 3.0 ft circulation clearance |
| `sofa_1seater` | 1-Seater Living Armchair | $3.00'\times 2.75'$ | *Neufert Architects' Data 4th Ed. p. 262* | 2.5 ft circulation clearance |
| `coffee_table` | Central Coffee Table | $3.50'\times 2.00'$ | *Neufert Architects' Data 4th Ed. p. 262* | 1.5 ft clearance to sofas |
| `dining_table_6seat` | 6-Seater Dining Table & Chairs | $5.50'\times 3.25'$ | *Neufert Architects' Data 4th Ed. p. 261* | 3.0 ft pull-out chair clearance |
| `car_sedan` | Full-size Executive Sedan | $5.80'\times 15.00'$ | *Neufert Architects' Data 4th Ed. p. 434* | 2.5 ft door opening clearance |

---

## Part 3: Visual Proof & Rendered Plan Suite

The 12 reference plans were compiled and rendered to [`output/preview/render_v2/`](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/):

1. **`01_e0f863_ground_10M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/01_e0f863_ground_10M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/01_e0f863_ground_10M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/01_e0f863_ground_10M.pdf)
2. **`02_e0f863_first_10M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/02_e0f863_first_10M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/02_e0f863_first_10M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/02_e0f863_first_10M.pdf)
3. **`03_e0f863_rooftop_10M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/03_e0f863_rooftop_10M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/03_e0f863_rooftop_10M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/03_e0f863_rooftop_10M.pdf)
4. **`04_12x14_micro_1M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/04_12x14_micro_1M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/04_12x14_micro_1M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/04_12x14_micro_1M.pdf)
5. **`05_20x34_modern_3M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/05_20x34_modern_3M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/05_20x34_modern_3M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/05_20x34_modern_3M.pdf)
6. **`06_25x45_modern_5M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/06_25x45_modern_5M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/06_25x45_modern_5M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/06_25x45_modern_5M.pdf)
7. **`07_25x45_spanish_5M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/07_25x45_spanish_5M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/07_25x45_spanish_5M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/07_25x45_spanish_5M.pdf)
8. **`08_30x52_modern_7M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/08_30x52_modern_7M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/08_30x52_modern_7M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/08_30x52_modern_7M.pdf)
9. **`09_30x55_modern_7M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/09_30x55_modern_7M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/09_30x55_modern_7M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/09_30x55_modern_7M.pdf)
10. **`10_35x65_spanish_10M`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/10_35x65_spanish_10M.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/10_35x65_spanish_10M.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/10_35x65_spanish_10M.pdf)
11. **`11_50x90_modern_1K`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/11_50x90_modern_1K.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/11_50x90_modern_1K.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/11_50x90_modern_1K.pdf)
12. **`12_50x90_classical_1K`**: [PNG CAD Sheet](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/12_50x90_classical_1K.png) | [AutoCAD DXF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/12_50x90_classical_1K.dxf) | [Presentation PDF](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/12_50x90_classical_1K.pdf)

### Composite Contact Sheet
The visual comparison contact sheet is compiled at [`output/preview/render_v2/contact_sheet.png`](file:///c:/Users/m/OneDrive/Desktop/New%20folder/output/preview/render_v2/contact_sheet.png).

---

## Part 4: Automated Test Results

Full verification test command:
`C:\Python314\python.exe -m pytest tests/`

```text
============================= test session starts =============================
platform win32 -- Python 3.14.4, pytest-9.1.1, pluggy-1.6.0
rootdir: C:\Users\m\OneDrive\Desktop\New folder
plugins: anyio-4.13.0, Faker-40.23.0
collected 140 items

tests\test_all_plots_matrix.py ......................................    [ 27%]
tests\test_architectural_quality_gates.py .....                          [ 30%]
tests\test_bylaws_rag.py ..........                                      [ 37%]
tests\test_defect_regression.py ...                                      [ 40%]
tests\test_drawing_model.py .....                                        [ 43%]
tests\test_dual_mode_routing.py .....                                    [ 47%]
tests\test_e2e_dual_mode.py ......                                       [ 51%]
tests\test_gemini_fallback.py ....                                       [ 54%]
tests\test_parameterized_matrix.py ....................                  [ 68%]
tests\test_plan_geometry_engine.py ..................................... [ 95%]
.                                                                        [ 95%]
tests\test_structural_gate_continuity.py ......                          [100%]

======================= 140 passed, 1 warning in 59.79s =======================
```

### Specific Drawing Model Tests (`tests/test_drawing_model.py`)
- `test_layout_hash_immutability`: **PASSED**. Confirmed SHA-256 before `compile_floor_model` matches SHA-256 after.
- `test_drawing_model_schema_and_completeness`: **PASSED**. Validated all primitives (`walls`, `doors`, `windows`, `furniture`, `hatches`, `dimensions`, `grids`, `labels`, `schedules`, `title_block`).
- `test_furniture_clearances_and_zero_collision`: **PASSED**. Confirmed 0 furniture items collide with door swing arcs or approach corridors.
- `test_label_collision_and_halo_check`: **PASSED**. Confirmed non-zero halo radii and pairwise separation $> 1.0\text{ ft}$.
- `test_multiformat_cad_exports`: **PASSED**. Verified PNG, DXF (layers `A-WALL`, `A-DOOR`, `A-GLAZ`, etc.), SVG, and PDF.

---

## Part 5: Remaining Limitations & Next Recommended Step
- **Packages 3 and 4 Status**: Facade-driven 3D massing and elevation details remain strictly on hold per the operating rules until user review of this rendering milestone.
- **Recommended Next Step**: User inspection of the contact sheet and exported DXF/PDF drawings to approve proceeding with Package 3 (facade-driven 3D alignment) or request specific drafting adjustments.
