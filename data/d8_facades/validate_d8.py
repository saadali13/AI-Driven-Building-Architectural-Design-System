#!/usr/bin/env python3
"""validate_d8.py — Validate D8 facade_presets.jsonl against schema.json."""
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
    data_path   = HERE / "facade_presets.jsonl"
    with schema_path.open(encoding="utf-8") as f:
        schema = json.load(f)
    validator = jsonschema.Draft7Validator(schema)

    errors = 0
    ids_seen: set[str] = set()
    records = []

    with data_path.open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw: continue
            try:
                records.append((lineno, json.loads(raw)))
            except json.JSONDecodeError as e:
                print(f"  LINE {lineno}: parse error — {e}")
                errors += 1

    for lineno, rec in records:
        errs = list(validator.iter_errors(rec))
        pid  = rec.get("preset_id", f"<no id>")
        if pid in ids_seen:
            errs.append(f"DUPLICATE {pid}")
        ids_seen.add(pid)
        if errs:
            errors += len(errs)
            print(f"  FAIL  line {lineno:4d}  [{pid}]")
            for e in errs:
                msg = e if isinstance(e, str) else f"{'/'.join(map(str,e.absolute_path))}: {e.message}"
                print(f"          {msg}")
        elif verbose:
            print(f"  OK    line {lineno:4d}  [{pid}]  {rec.get('style_name','')}")

    print(f"\nRecords: {len(records)}  Unique IDs: {len(ids_seen)}  Errors: {errors}")
    print("RESULT:", "PASS" if errors == 0 else "FAIL")
    return errors


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    sys.exit(0 if validate(args.verbose) == 0 else 1)
