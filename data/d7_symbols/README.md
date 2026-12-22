# D7 — 2D Symbol Library

Master-prompt designation: **D7**

A library of 45 hand-authored SVG architectural plan symbols for Pakistani
residential drawings. All symbols are original work (no copied or traced
drawings) and released under CC0 1.0.

---

## Files

| File/Dir | Purpose |
|----------|---------|
| `symbols_index.jsonl` | 45 symbol metadata records (1 per line) |
| `schema.json` | JSON Schema for one record |
| `validate_d7.py` | Validator — checks schema + SVG file existence |
| `svg/` | 45 SVG files (one per symbol) |

---

## Symbol count by category

| Category | Count |
|----------|-------|
| door | 5 |
| window | 5 |
| sanitary | 6 |
| kitchen | 3 |
| furniture | 6 |
| stair | 2 |
| electrical | 5 |
| structural | 4 |
| annotation | 4 |
| miscellaneous | 5 |
| **Total** | **45** |

---

## SVG conventions

- All symbols use `mm` for `width`/`height` and are sized for **1:50** plan
  scale (annotation symbols have no scale; sanitary symbols at **1:20**).
- `viewBox` origin is `0 0 W H` with W, H in mm.
- Stroke colour: `#000000` (black). Fill: `none` or `#ffffff` / light grey.
- `stroke-width`: `0.5` default; `1.0` for heavy emphasis lines.
- No embedded raster images; pure vector paths and primitives only.
- CSS class `.` is not used — inline style attributes only, for maximum
  compatibility with SVG renderers.

---

## Schema summary

```
symbol_id       sym_NNN (3+ digits)
name            human-readable label
category        enum (10 values)
subcategory     string
svg_file        relative path: svg/<filename>.svg
viewbox_mm      { w, h } in mm
default_scale   "1:50" | "1:20" | null
tags            array of strings
notes           string | null
status          ready | draft | needs_review
source          { author, license, based_on }
```

---

## License

All SVG symbols are original works authored by Claude Sonnet 4.6 for the
FYP dataset. Released under **CC0 1.0 Universal (Public Domain Dedication)**.
You may use, modify and redistribute without restriction and without attribution.

---

## Adding symbols

1. Draw the SVG in the `svg/` folder. File name must be `snake_case.svg`.
2. Add a record to `symbols_index.jsonl` with the next `sym_NNN` id.
3. Run `python data/d7_symbols/validate_d7.py`.
4. Commit: `D7: add sym_NNN <name>`.
