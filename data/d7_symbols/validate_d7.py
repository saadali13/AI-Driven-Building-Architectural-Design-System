#!/usr/bin/env python3
"""validate_d7.py — Validate D7 symbol index and SVG files."""
from __future__ import annotations
import json, sys, argparse
from pathlib import Path

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed. Run: pip install jsonschema --break-system-packages")
    sys.exit(2)

HERE = Path(__file__).parent


def validate(verbose=False) -> int:
    schema_path = HERE / "schema.json"
    index_path  = HERE / "symbols_index.jsonl"

    with schema_path.open(encoding="utf-8") as f:
        schema = json.load(f)
    validator = jsonschema.Draft7Validator(schema)

    errors = 0
    ids_seen: set[str] = set()
    records = []

    with index_path.open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                records.append((lineno, json.loads(raw)))
            except json.JSONDecodeError as e:
                print(f"  LINE {lineno}: parse error — {e}")
                errors += 1

    missing_svgs = []
    for lineno, rec in records:
        errs = list(validator.iter_errors(rec))
        sid  = rec.get("symbol_id", f"<missing id>")
        if sid in ids_seen:
            errs.append(f"DUPLICATE {sid}")
        ids_seen.add(sid)

        # Check SVG file exists
        svg_path = HERE / rec.get("svg_file", "")
        if not svg_path.exists():
            errs.append(f"SVG file not found: {svg_path}")
            missing_svgs.append(str(svg_path))

        if errs:
            errors += len(errs)
            print(f"  FAIL  line {lineno:4d}  [{sid}]")
            for e in errs:
                msg = e if isinstance(e, str) else f"{'/'.join(map(str,e.absolute_path))}: {e.message}"
                print(f"          {msg}")
        elif verbose:
            print(f"  OK    line {lineno:4d}  [{sid}]  {rec.get('name','')}")

    # Check for SVG files not in index
    svg_dir = HERE / "svg"
    if svg_dir.exists():
        indexed = {HERE / r.get("svg_file","") for _, r in records}
        for svg_f in sorted(svg_dir.glob("*.svg")):
            if svg_f not in indexed:
                print(f"  WARN  SVG not in index: {svg_f.name}")

    print()
    print(f"Records read   : {len(records)}")
    print(f"Unique IDs     : {len(ids_seen)}")
    print(f"Missing SVGs   : {len(missing_svgs)}")
    print(f"Validation errors: {errors}")
    print("RESULT:", "PASS" if errors == 0 else "FAIL")
    return errors


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    sys.exit(0 if validate(args.verbose) == 0 else 1)
