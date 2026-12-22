# D8 — Facade Style Presets

Master-prompt designation: **D8**

8 facade style presets for Pakistani residential housing. Tags-only format —
no images are shipped. Each preset describes a recognized architectural style
suitable for 5-marla or 10-marla Lahore housing.

---

## Files

| File | Purpose |
|------|---------|
| `facade_presets.jsonl` | 8 facade preset records (1 per line) |
| `schema.json` | JSON Schema for one record |
| `validate_d8.py` | Validator script |

---

## Presets

| ID | Style Name | Family | Cost Tier |
|----|-----------|--------|-----------|
| fs_001 | Contemporary Minimal | contemporary | premium |
| fs_002 | Classic Colonial | colonial | premium |
| fs_003 | Mughal Revival | mughal_revival | luxury |
| fs_004 | Budget Traditional | traditional_punjabi | budget |
| fs_005 | Mediterranean / Spanish | mediterranean | mid_range |
| fs_006 | Islamic Geometric Modernist | islamic_geometric | luxury |
| fs_007 | Mid-Century Modern Revival | modernist | mid_range |
| fs_008 | Industrial Loft | industrial | mid_range |

---

## Schema summary

```
preset_id           fs_NNN
style_name          human-readable
style_family        enum (8 values)
description         2–3 sentence prose
tags                array of style descriptors (min 3)
material_tags       exterior materials (min 2, no brand names)
colour_palette      { primary, accent, trim } — descriptive names, not hex
window_style        array of descriptors
door_style          array of descriptors
roof_style          array | null
decorative_elements array | null
plot_context        applicable plot/building type
typical_cost_tier   budget | mid_range | premium | luxury
status              confirmed | draft | needs_review
source              { document, url }
```

---

## Copyright note

No proprietary images are included. All descriptions are original text based on
observation of Pakistani residential architecture and publicly available
references. Colour palette fields use descriptive names, not colour-swatch
images, to avoid any visual IP issues.
