# D12 — Miscellaneous Reference

Catch-all dataset for domain knowledge that does not fit D2–D11: glossary terms, unit conversions, common abbreviations, process descriptions, and local context about Pakistani residential construction.

## Files

| File | Description |
|---|---|
| `schema.json` | JSON Schema (draft-07) for one misc record |
| `misc.jsonl` | 15 records, one per line |
| `validate_d12.py` | Runs jsonschema validation, prints distribution |

## Record counts

| Category | Count |
|---|---|
| glossary | 6 |
| abbreviation | 4 |
| unit_conversion | 3 |
| process | 1 |
| local_context | 1 |
| **Total** | **15** |

## Key records

| ID | Term |
|---|---|
| m_001 | Marla (1 marla = 272.25 sq ft) |
| m_002 | Kanal (1 kanal = 20 marla) |
| m_003 | Grey Structure |
| m_004 | Naqsha (architectural drawing / plan submission) |
| m_005 | LDA (Lahore Development Authority) |
| m_006 | CDA (Capital Development Authority, Islamabad) |
| m_007 | BCP-2007 (Building Code of Pakistan) |
| m_008 | Setback |
| m_009 | Plot coverage |
| m_010 | DPC (Damp Proof Course) |
| m_011 | LDA approval process |
| m_012 | Running foot (rft) |
| m_013 | 5-marla as dominant plot size in Lahore |
| m_014 | RCC (Reinforced Cement Concrete) |
| m_015 | Confined masonry |

## Purpose in RAG

D12 records are retrieved for definitional queries ("what is a marla", "what does grey structure mean", "what is LDA") that would otherwise require the LLM to rely on training data. Having them as explicit chunks ensures consistent, grounded answers.
