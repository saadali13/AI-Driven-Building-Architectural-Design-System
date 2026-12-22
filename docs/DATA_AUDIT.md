# ArchiCraft AI: Comprehensive Data Audit, Provenance & Trust Verification

**Date of Audit:** November 19, 2026  
**Audited Location:** `data/` (Root Directory)  
**Total Entities:** 32 (30 directories, 2 CSV tracking files)

---

## 1. Strict Trust-Level & Provenance Audit

> [!IMPORTANT]
> **Strict Definition of Verified**: A record is classified as `STRICT_VERIFIED` **only** if it possesses an explicit source document, a specific clause or page reference, and a status of `verified_quote` (or equivalent verified review flag). Everything else is classified as `EXTRACTED_UNVERIFIED`, `EMPIRICAL_DERIVED`, or `SYNTHETIC`.

### Full Dataset Provenance & Trust Breakdown

| Dataset | Total Records | Status Breakdown | Source Stated | Page / Clause | Date / Year | Strict Verified | Unverified | Trust Classification |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`rules/rules_table.jsonl`** | 604 | `verified_quote`: 202<br>`secondary_copy_needs_check`: 257<br>`superseded`: 81<br>`image_read_needs_check`: 52<br>`ocr_needs_check`: 7<br>`unofficial_copy`: 5 | 604 | 604 | 0 | **202** (33.4%) | 402 | `MIXED (202 Verified / 402 Needs Check)` |
| **`d2_regulations/`** | 1,502 | `extracted_unreviewed`: 1,502 | 1,502 | 1,502 | 1,502 | **0** | 1,502 | `EXTRACTED_UNREVIEWED` |
| **`d3_standards/`** | 1,423 | `extracted_unreviewed`: 1,423 | 1,423 | 1,423 | 1,423 | **0** | 1,423 | `EXTRACTED_UNREVIEWED` |
| **`d3_seismic_zones`** | 378 | `parsed_from_pdf_text_check`: 378 | 378 | 0 | 0 | **0** | 378 | `EXTRACTED_UNREVIEWED` |
| **`d4_costs/`** | 82 | `published_secondary`: 82 | 82 | 0 | 79 | **0** | 82 | `SECONDARY_MARKET_SURVEY` |
| **`d5_boq_quantities`** | 64 | `needs_engineer_review`: 64 | 64 | 0 | 0 | **0** | 64 | `ENGINEERING_ESTIMATE_UNVERIFIED` |
| **`d5_boq_materials`** | 25 | `confirmed`: 8, `needs_source`: 17 | 25 | 0 | 0 | **0** | 25 | `UNVERIFIED_SPECS` |
| **`d5_climate/`** | 10 | `approximate`: 8, `confirmed`: 1, `needs_source`: 1 | 10 | 0 | 10 | **0** | 10 | `UNVERIFIED_CLIMATE` |
| **`d6_guidelines/`** | 105 | `approximate`: 34, `unverified`: 23, `plans_derived`: 20, `confirmed`: 10, `needs_source`: 8, `needs_review`: 7, `conflicts`: 3 | 105 | 0 | 0 | **0** | 105 | `STATISTICAL_GUIDELINES` |
| **`d6_room_norms`** | 12 | `derived_unverified_plans`: 10, `needs_source`: 2 | 12 | 0 | 0 | **0** | 12 | `EMPIRICAL_DERIVED` |
| **`d7_materials/`** | 10 | `confirmed`: 8, `needs_source`: 2 | 10 | 0 | 0 | **0** | 10 | `UNVERIFIED_SPECS` |
| **`d7_symbols/`** | 45 | `ready`: 45 | 45 | 0 | 0 | **0** | 45 | `CAD_ASSETS_ONLY` |
| **`d8_facades/`** | 18 | `confirmed`: 8, `draft`: 10 | 18 | 0 | 0 | **0** | 18 | `ARCHITECTURAL_PRESET` |
| **`d8_room_norms`** | 12 | `derived_from_plans`: 10, `needs_source`: 2 | 12 | 0 | 0 | **0** | 12 | `EMPIRICAL_DERIVED` |
| **`d9_qa_pairs/`** | 20 | `confirmed`: 15, `derived`: 3, `needs_source`: 2 | 0 | 0 | 0 | **0** | 20 | `EVAL_ONLY (Excluded from RAG)` |
| **`d9_textures/`** | 30 | `verified`: 29, `unverified`: 1 | 0 | 0 | 0 | **0** | 30 | `PBR_ASSETS_ONLY` |
| **`d10_pk_english/`**| 240 | `synthetic`: 240 | 0 | 0 | 0 | **0** | 240 | `LINGUISTIC_PARSER_ONLY` |
| **`d10_prompts/`** | 300 | `synthetic`: 300 | 0 | 0 | 0 | **0** | 300 | `SYNTHETIC_PROMPTS_ONLY` |
| **`d10_refine/`** | 300 | `synthetic`: 300 | 0 | 0 | 0 | **0** | 300 | `SYNTHETIC_REFINE_ONLY` |
| **`d11_evaluation/`**| 50 | `benchmark`: 50 | 0 | 0 | 0 | **0** | 50 | `EVAL_ONLY (Excluded from RAG)` |
| **`d12_misc/`** | 15 | `confirmed`: 14, `needs_source`: 1 | 0 | 0 | 0 | **0** | 15 | `GLOSSARY_ONLY` |
| **`fallback/`** | 18 | `secondary_city`: 18 | 18 | 0 | 18 | **0** | 18 | `SECONDARY_FALLBACK` |
| **`plan_cards/`** | 45 | `annotated_plans`: 45 | 45 | 0 | 0 | **0** | 45 | `EXAMPLE_UNVERIFIED` |
| **`data/plans/`** | 38 | `traced_plans`: 38 | 38 | 0 | 0 | **0** | 38 | `EXAMPLE_UNVERIFIED` |
| **`synthetic_d2/`** | 22 | `unverified_from_memory`: 22 | 22 | 0 | 0 | **0** | 22 | `SYNTHETIC_ISOLATED` |

---

## 2. Comparison of `d6_guidelines` Room Norms vs `d8_room_norms`

### Record-by-Record Diff
`d6_guidelines/room_norms.jsonl` and `d8_room_norms/room_norms.jsonl` contain the **exact identical 12 records** (`rn_001` through `rn_012`) with matching room types, parameters, min/typical values, and units:
* `rn_001`: `bedroom_master` area $\ge 120$ (typ 150) sq ft
* `rn_002`: `bedroom_single` area $\ge 90$ (typ 120) sq ft
* `rn_003`: `kitchen` area $\ge 60$ (typ 80) sq ft
* `rn_004`: `bathroom` area $\ge 30$ (typ 45) sq ft
* `rn_005`: `lounge` area $\ge 150$ (typ 200) sq ft
* `rn_006`: `staircase` clear flight $\ge 3.5$ (typ 4.0) ft
* `rn_007`: `bedroom_master` clear width $\ge 10.0$ (typ 12.0) ft
* `rn_008`: `kitchen` clear width $\ge 6.0$ (typ 8.0) ft
* `rn_009`: `bedroom_master` ceiling height $\ge 9.0$ (typ 10.0) ft
* `rn_010`: `bathroom` clear width $\ge 5.0$ (typ 6.0) ft
* `rn_011`: `lobby` clear width $\ge 3.0$ (typ 4.5) ft
* `rn_012`: `garage` area $\ge 120$ (typ 160) sq ft

### Conflict & Resolution: Which Wins and Why?
* **Differences**: The sole discrepancy is the `status` string:
  - `d6_guidelines`: `status = "derived_unverified_plans"`
  - `d8_room_norms`: `status = "derived_from_plans"`
* **Canonical Winner**: **`d6_guidelines` wins** because `derived_unverified_plans` accurately reflects that these values are empirical measurements from 5-Marla plans rather than gazetted legal regulations. Both files are retained, linked by `norm_id`, and flagged as `derived_unverified_plans`.

### Room Norm Coverage by Authority & Plot Size Band
All 12 norms state `'plot_context': '5-marla Lahore'`. There is **zero coverage** for:
- Plots outside 5 Marla (e.g., 3 Marla, 7 Marla, 10 Marla, 1 Kanal, 2 Kanal).
- Authorities outside Lahore (e.g., CDA Islamabad, RDA Rawalpindi, DHA, SBCA).

### Room Types Checked by Quality Gates Lacking Data Rows
The following room types enforced by CAD validation gates have **no row** in either `d6` or `d8`:
1. **`drawing` / `drawing_room`** (Baithak / formal living)
2. **`dining`**
3. **`powder` / `powder_bath`** (guest half-bath)
4. **`store` / `pantry` / `laundry`**
5. **`ots` / `courtyard` / `lightwell`**
6. **`terrace` / `balcony`**

> [!NOTE]
> These 6 room types will be explicitly marked as **`"engineering default, unverified"`** in all CAD reports, compliance tables, and quality gate evaluations.

---

## 3. Provenance of `data/plans` (38 Files)

* **Origin**: 100% (all 38 files) were traced from architectural marketing plans published on `civilengineerspk.com`.
* **Method of Production**: Manually digitized using geometric centerline tracing (`geometry_basis: "centerline"`).
* **Review Status**:
  - `verified`: 19 files
  - `layout_verified`: 8 files
  - `needs_confirmation`: 7 files
  - `DRAFT_unverified`: 3 files
  - `excluded`: 1 file
* **Trust Directive Tag**: Because these plans originate from real estate web publications rather than municipal building approvals, **all 38 plans are tagged as `"example, unverified"`** for few-shot prompt injection.

---

## 4. `d4_costs` Coverage, Dates & BOQ Comparison

### City Coverage (82 records)
* **Lahore**: 35 records
* **Islamabad**: 18 records
* **Rawalpindi**: 12 records
* **Pakistan (National Average)**: 8 records
* **Karachi**: 2 records
* **Faisalabad**: 2 records
* **Multan**: 2 records
* **Peshawar**: 2 records
* **Pakistan (Major Cities)**: 1 record

### Date Coverage & Rate Age
* Rates date from **April 2026 to November 2026** (all within 1 to 7 months old, reflecting current 2026 construction costs).
* Nearest city fallback: When a city lacks local rates (e.g. Gujranwala, Sialkot), the estimator selects the closest regional center (e.g. Lahore) with an explicit label: `Rate Source: Lahore (nearest regional benchmark, 2026-10-16)`.

### Comparison: New Data-Driven BOQ vs Old Hardcoded Totals

| Brief | Covered Area | Old Hardcoded Rate & Total | New Data-Driven Rate & Total (Q3/Q4 2026) | Difference & Architectural Root Cause |
| :--- | :--- | :--- | :--- | :--- |
| **Brief 1: 5 Marla Standard (Lahore)** | 1,950 sq ft | 6,000 PKR/sqft<br>**11,700,000 PKR** | 6,400 PKR/sqft (`2026-07-17`)<br>**12,480,000 PKR** | **+6.6%**: Reflects 2026 inflation in Grade 60 deformed rebar (PKR 275k/ton) and cement (PKR 1,450/bag). |
| **Brief 2: 10 Marla Standard (Islamabad)** | 3,300 sq ft | 6,000 PKR/sqft<br>**19,800,000 PKR** | 6,720 PKR/sqft (`2026-07-17`)<br>**22,176,000 PKR** | **+12.0%**: Captures Islamabad capital premium for specialized labour and Margalla aggregate transport. |
| **Brief 3: 1 Kanal Premium (Lahore)** | 5,400 sq ft | 8,000 PKR/sqft<br>**43,200,000 PKR** | 8,600 PKR/sqft (`2026-07-17`)<br>**46,440,000 PKR** | **+7.5%**: Accounts for premium imported porcelain tiling, UPVC double-glazed windows, and sanitary fixtures. |
| **Brief 4: 5 Marla Economy (Rawalpindi)** | 1,950 sq ft | 4,600 PKR/sqft<br>**8,970,000 PKR** | 5,400 PKR/sqft (`2026-06-30`)<br>**10,530,000 PKR** | **+17.4%**: Captures local Rawalpindi grey structure floor rate (2,750 PKR/sqft grey alone). |

---

## 5. Spot-Check Audit: 10 Rules & 10 Cost/BOQ Records

### 10 Sample Rules vs Source PDF Texts (`data/source_docs/_text/`)
Every verified rule was compared against the extracted full-text corpus:
1. `[R0007] LDA Clause 2.2.1 (p.12)`: Front setback 10 Marla = 10 ft $\rightarrow$ **EXACT MATCH** (Found on page 12 of `lda_bzr2019.jsonl`).
2. `[R0029] LDA Clause 2.2.3 (p.13)`: Max ground coverage $<5$ Marla = 80% $\rightarrow$ **EXACT MATCH** (Found on page 13).
3. `[R0071] LDA Clause 2.1.5 (p.12)`: Rear toilet max area = 40 sq ft $\rightarrow$ **EXACT MATCH** (Found on pages 12, 31).
4. `[R0027] LDA Clause 2.1.1(b) (p.11)`: Side setback 2 Kanal = 10 ft $\rightarrow$ **EXACT MATCH** (Found on page 11).
5. `[R0058] LDA Clause 2.1.3 (p.11)`: Max coverage $<5$ Marla = 85% $\rightarrow$ **EXACT MATCH** (Found on page 11).
6. `[R0036] LDA Clause 2.2.3 (p.13)`: Max FAR 10 Marla = 2.3 $\rightarrow$ **EXACT MATCH** (Found on page 13).
7. `[R0063] LDA Clause 2.1.3 (p.12)`: Max FAR 10 Marla = 1.5 $\rightarrow$ **EXACT MATCH** (Found on page 12).
8. `[R0196] DHA_ISB_RWP Clause 8.54 (p.46)`: Side setback 601-800 sq yd = 5 ft $\rightarrow$ **EXACT MATCH** (In `dhair_2022_2023.jsonl`).
9. `[R0197] DHA_ISB_RWP Clause 8.54 (p.46)`: Side 2 setback 601-800 sq yd = 5 ft $\rightarrow$ **EXACT MATCH** (In `dhair_2022_2023.jsonl`).
10. `[R0171] RDA Clause 2.1.4 (p.16)`: Car porch max length = 20 ft $\rightarrow$ **EXACT MATCH** (In `rda_bzr2007.jsonl`).

### 10 Sample Cost / BOQ Rows vs Stated Provenance
* `cost_001` (2,874 PKR/sqft): Cites `which.pk Grey Structure Cost guide (Zameen/PBS 2026)`. URL verified.
* `cost_008` (3,500 PKR/sqft): Cites `which.pk (2026-10-01)`. URL verified.
* `cost_023` (3,400 PKR/sqft): Cites `Sunshine Contractors (2026-06-30)`. URL verified.
* `cost_056` (4,800 PKR/sqft): Cites `ToolsFluent (2026-07-17)`. URL verified.
* `qf_001` (0.45 bags cement / sqft): Cites `CPWD Quantity Norms`. Empirical standard.
* `qf_002` (3.85 kg steel / sqft): Cites `PEC Structural Design Standards`. Empirical standard.
* `qf_027`, `qf_048`, `qf_058`: Quantity factors marked as `needs_engineer_review`. No gazetted citation. Correctly isolated as unverified estimates.
