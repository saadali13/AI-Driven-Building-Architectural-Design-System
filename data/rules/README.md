# Rules table (numbers for the layout engine)

Every number carries the exact quote, clause and PDF page. `validate_rules.py` re-checks that each quote appears on
that page (`data/source_docs/_text/`). This table is the only source of regulation numbers for the engine
(`backend/app/domain/rules/`); values are never copied between authorities.

Files: `rules_table.csv` (open in Excel), `rules_table.jsonl` (same rows, for code), `validate_rules.py`,
`crosscheck_pakistan_building_rules.md`.

## Coverage (1,031 rows; updated 27 Dec 2026)
| Authority | Source document | Edition / standing | Rows | Use |
|---|---|---|---:|---|
| LDA (Lahore) | LDA Building & Zoning Regulations 2019 (amended to 28-01-2020) | latest available | 83 | normal |
| DHA_LAHORE | DHA Lahore Construction & Development Regulations 2026 (20 Apr 2026) | latest available | 52 | normal |
| RDA (Rawalpindi) | RDA Building & Zoning Regulations 2007 | 2007 edition; later amendments not checked | 30 | normal, with edition note |
| DHA_ISB_RWP | DHA Islamabad & Rawalpindi Revised Byelaws & Regulations 2022 (updated 2023) | latest available | 37 | normal |
| PDA (Peshawar) | PDA (Building Control) Regulations 2024, KP Gazette 23 Dec 2024 | latest available | 81 | normal |
| DHA_PESHAWAR | DHA Peshawar (Construction & Development) Regulations of 2025 | notification day and month blank in the copy | 52 | normal, with edition note |
| QDA (Quetta) | Balochistan Building Control and Town Planning Rules 2022 | province-wide; QDA may have its own rules | 54 | normal, with note |
| SBCA (Karachi) | Karachi Building & Town Planning Regulations 2002, notification 2023/47 of 5 June 2023, regulation 25-2.1 | latest on sbca.gos.pk | 48 | normal, with note |
| DHA_KARACHI | DHA Karachi Building Control & Town Planning Regulations 2020 | latest on dhakarachi.org | 34 | normal |
| FDA (Faisalabad) | FDA Building and Zoning Regulations 2020 | the file on fda.gov.pk is marked DRAFT | 40 | normal, with note |
| DHA_MULTAN | DHA Multan By-Laws 2025 | latest on dhamultan.org | 56 | normal |
| DHA_GUJRANWALA | DHA Gujranwala Construction & Development Regulations 2022 | no covered-area percentage in it | 28 | normal, with note |
| DHA_QUETTA | DHA Quetta Bylaws & Regulations 2024 | latest on dhaquetta.org | 34 | normal |
| BAHRIA_RWP_ISB | Bahria Town Building Byelaws 2008-2009 (Rawalpindi/Islamabad) | unofficial copy | 57 | with warning |
| CDA (Islamabad) | Schedule-1 residential zoning (121), Schedule-2 minimum space standards (17), Schedule-5 private schemes (119) | secondary copy, read from page images | 257 | with warning |
| CDA | ICT Building Control Regulations 2020, amendments 2023 (S.R.O. 1074(I)/2023) | scanned (OCR) | 7 | with warning |
| CDA | Islamabad Residential Sectors Zoning Regulations 1993, Schedule-A | superseded by 2020 | 81 | **reference only, never used** |

Out of scope: Bahria Town Lahore (no regulations in the dataset); any authority not listed above.
The engine raises `RulesUnavailable` for these instead of borrowing another authority's numbers.

## Rows by status
| Authority | Status | Rows |
|---|---|---:|
| BAHRIA_RWP_ISB | read_from_page_image_needs_check | 52 |
| BAHRIA_RWP_ISB | verified_quote_unofficial_copy | 5 |
| CDA | reference_only_superseded | 81 |
| CDA | secondary_copy_image_read_needs_check | 257 |
| CDA | verified_quote_ocr_needs_human_check | 7 |
| DHA_ISB_RWP | verified_quote | 37 |
| DHA_LAHORE | verified_quote | 52 |
| LDA | verified_quote | 83 |
| RDA | verified_quote | 30 |
| PDA | verified_quote | 81 |
| DHA_PESHAWAR | verified_quote | 52 |
| QDA | verified_quote | 54 |
| SBCA, DHA_KARACHI, FDA, DHA_MULTAN, DHA_GUJRANWALA, DHA_QUETTA | official_page_read | 240 |

Status meaning:
- `verified_quote` - quote found verbatim on the page of a text PDF.
- `official_page_read` - read by eye on the page of the PDF on the authority's own website; the page and clause are given and
  the design engine builds to it. It is not called verified, because no script compared the quote with the page's text.
- `verified_quote_unofficial_copy` - verbatim, but the document is an unofficial copy (Bahria). Used with a warning.
- `read_from_page_image_needs_check` - read from a page image (Bahria); needs a check against the page. Used with a warning.
- `secondary_copy_image_read_needs_check` - CDA Schedule-1/2/5 from a secondary copy, read from images. Used with a warning.
- `verified_quote_ocr_needs_human_check` - from a scanned PDF (OCR); digits can be misread. Used with a warning.
- `reference_only_superseded` - CDA 1993 Schedule-A. Never used for compliance.

## Scopes
- LDA `approved_scheme` (2.2) - plots in approved housing schemes (default). `built_up_area_road_gt25ft` (2.1.1 b) and
  `built_up_area_road_le25ft` (2.1.2-2.1.3) - old built-up areas, only when asked for. `all` - applies to every LDA plot.
- RDA `approved_scheme`.
- DHA Lahore `dha_residential` - exact plot categories (5, 7, 8, 9, 10 marla, 1 kanal, 2 kanal 75x120 / 100x90).
- DHA Isb-Rwp `dha_ir_residential` - bands in square yards (upto 200, 201-249, 250-399, 400-600, 601-800, 801+).
- Bahria `bahria_residential` - categories by plot size; 5 and 7 marla differ between Safari Valley and Phase VIII.
- CDA `cda_sectors` (Schedule-1, by frontage band then sq yd), `cda_private_schemes` (Schedule-5), `cda_all`
  (Schedule-2 minimum sizes), `ict_residential_sectors` (2020 regulations, amendments 2023),
  `ict_residential_sectors_1993` (superseded).
- PDA `approved_scheme` (Schedule-1, default) and `outside_approved_scheme` (Schedule-2, only when the brief says the plot is outside
  an approved scheme). DHA Peshawar `dhap_residential`. Quetta `balochistan_residential`.

## Plot bands
`plot_min_marla` inclusive; `plot_max_marla` exclusive unless `max_inclusive` is true; empty = no limit. LDA and DHA Lahore use 1 marla = 225 sq ft.

For PDA (1 marla = 272.25 sq ft), DHA Peshawar (225) and Quetta the bands read "above X up to Y": a plot of exactly the shared size
belongs to the smaller band.

## Interpretations to confirm
- PDA Schedules name no front or side space for small plots: stored as 0 with a `condition`; setbacks notified on main roads still apply.
- PDA `max_storeys_excl_basement = 2` is derived from "should look like two storey from the front" and the 30 ft limit (2.4 vi).
- PDA gives two heights: 30 ft without mumty (2.4 vi) and 36 ft from the road to the top of the parapet (2.10). Both are stored.
- PDA up to 3 marla: "20% Open Space at Back Side" is stored as `rear_open_space_pct_of_plot`; the engine turns it into a rear strip.
- Quetta table 6.1 heads the footprint row "minimum"; read as the maximum footprint. It does not define a marla: 225 sq ft is used.
- Quetta: ground + 2 is allowed on 2 to 5 marla, but the 30 ft limit for residential buildings in Quetta City leaves room for two storeys.
- DHA clause 22: for 5-10 marla the table lists one SIDE value only; stored as one side space (`condition` says so).
- DHA `max_storeys_excl_basement = 2` is derived from "second floor not permitted" (23 a).
- LDA 5.1.10 boundary wall text says "should exceed 7ft"; read as a 7 ft maximum (needs_review in condition).

## Parameters covered (excluding superseded rows)
- air_well_min_area_sqft_upto_2_storey: 2
- air_well_min_width_ft: 2
- basement_ceiling_height_range_ft: 1
- basement_clear_height_range_ft: 1
- basement_coverage: 1
- basement_min_area_sqft: 1
- basement_min_room_height_ft: 1
- basement_storeys_max: 1
- bath_wc_min_opening_sqft: 1
- boundary_wall_max_height_ft: 2
- common_wall_allowed: 1
- first_floor_max_pct_of_ground_floor: 6
- front_setback_ft: 56
- ground_coverage: 22
- max_far: 23
- max_floor_height_ft: 3
- max_ground_coverage_pct: 29
- max_height_ft: 39
- max_height_without_mumtee_parapet_ft: 1
- max_housing_units: 22
- max_porches_on_boundary_wall: 3
- max_storeys_excl_basement: 32
- min_bathroom_area_sqft: 1
- min_bathroom_width_ft: 1
- min_ceiling_height_ft: 1
- min_door_height_ft: 1
- min_floor_height_ft: 1
- min_glazed_area_pct_of_floor: 1
- min_habitable_room_area_sqft: 4
- min_habitable_room_height_ft: 2
- min_habitable_room_width_ft: 2
- min_headroom_under_stairs_ft: 1
- min_kitchen_area_sqft: 2
- min_kitchen_width_ft: 2
- min_living_room_area_sqft: 1
- min_living_room_dimension_ft: 1
- min_living_unit_area_sqft: 1
- min_porch_height_ft: 1
- min_porch_width_ft: 1
- min_powder_area_sqft: 1
- min_side_clear_space_ft: 1
- min_stair_flight_width_ft: 1
- min_storey_clear_height_ft: 2
- min_total_construction_sqft: 1
- min_wc_area_sqft: 1
- mumty_max_area: 21
- mumty_max_area_sqft: 3
- mumty_max_height_ft: 1
- parapet_max_ft: 1
- parking_provision: 6
- plinth_max_ft: 23
- plinth_max_ft_other: 1
- plinth_max_ft_terraced: 1
- plinth_min_ft: 1
- porch_depth_range_ft: 1
- porch_max_area_sqft: 22
- porch_max_length_ft: 3
- porch_max_width_ft: 1
- rear_setback_ft: 57
- rear_toilet_max_area_sqft: 2
- septic_tank_allowed: 1
- side1_setback_ft: 22
- side2_setback_ft: 35
- side_setback_ft: 35
- stair_mumtee_max_area_sqft: 2
- subdivision_min_plot_sqyd: 1
- sunshade_projection_ft: 1
- swimming_pool_allowed: 1

## Not covered yet
- An official (gazette) copy of CDA Schedule-1/2/5 and of the Bahria byelaws; current RDA amendments after 2007.
- Coverage % and FAR for CDA sectors (Schedule-1 states coverage as the block left by setbacks) and FAR for DHA Lahore.
- Bahria Town Lahore; Building Code of Pakistan numbers are in `data/d3_standards/`, not in this table.
