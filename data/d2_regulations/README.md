# D2 Regulation clauses (RAG corpus)

`regulation_clauses.jsonl`: clause text split by section heading, from the PDFs listed in `documents.csv`. Each row: id, authority, city, document, version_year, in_force, source_file, section, section_title, pdf_pages, extraction (pdftotext or ocr_tesseract), topics, text, citation_type = "regulatory source", status = extracted_unreviewed.

Use: index into the RAG with metadata filters (authority, in_force, topics). Prefer `in_force` = yes_* ; superseded documents are kept for history and should be filtered out by default. OCR rows (CDA) may contain recognition errors.

Numbers for the engine come from `data/rules/rules_table.*`, not from this text.

| Authority | Document | In force | Clauses |
|---|---|---|---|
| CDA | cda_apartments2018 | unknown | 2 |
| CDA | cda_bcr2020 | yes_as_amended_2023 | 167 |
| CDA | cda_bcr2020_amend2023 | yes_latest_available | 196 |
| CDA | cda_ict_zoning1992 | yes_as_amended | 14 |
| CDA | cda_ict_zoning2005 | unknown | 14 |
| CDA | cda_modalities2020 | superseded_by_2023 | 47 |
| CDA | cda_private_schemes2023 | yes_latest_available | 99 |
| CDA | cda_rszr1993 | superseded_by_2020 | 30 |
| DHA_LAHORE | dha_lhr_2014 | superseded_by_2026 | 82 |
| DHA_LAHORE | dha_lhr_2026 | yes_latest_available | 88 |
| LDA | lda_bzr2019 | yes_latest_available | 203 |

Total: 942 clauses. Validate: `python data/d2_regulations/validate_d2_clauses.py`.

The previous `regulations.jsonl` (22 rows written from memory, several wrong) was moved to `data/synthetic_unverified/d2_memory_rows_regulations.jsonl`.
