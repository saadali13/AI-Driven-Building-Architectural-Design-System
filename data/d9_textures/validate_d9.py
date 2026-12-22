#!/usr/bin/env python3
"""validate_d9.py — Validate D9 textures.jsonl against schema.json."""
from __future__ import annotations
import json, sys, argparse
from pathlib import Path

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed.")
    sys.exit(2)

HERE = Path(__file__).parent


def validate(verbose=False) -> int:
    with (HERE / "schema.json").open(encoding="utf-8") as f:
        schema = json.load(f)
    validator = jsonschema.Draft7Validator(schema)

    errors = 0
    ids_seen: set[str] = set()
    records = []
    with (HERE / "textures.jsonl").open(encoding="utf-8") as f:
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
        tid  = rec.get("texture_id", "<no id>")
        if tid in ids_seen:
            errs.append(f"DUPLICATE {tid}")
        ids_seen.add(tid)
        if errs:
            errors += len(errs)
            print(f"  FAIL  line {lineno:4d}  [{tid}]")
            for e in errs:
                msg = e if isinstance(e, str) else f"{'/'.join(map(str,e.absolute_path))}: {e.message}"
                print(f"          {msg}")
        elif verbose:
            print(f"  OK    line {lineno:4d}  [{tid}]  {rec.get('name','')}")

    from collections import Counter
    cats = Counter(r.get("category") for _, r in records)
    print(f"\nRecords: {len(records)}  Unique IDs: {len(ids_seen)}  Errors: {errors}")
    if not errors:
        print("Category breakdown:")
        for cat, cnt in sorted(cats.items()):
            print(f"  {cat:<20s} {cnt}")
    print("RESULT:", "PASS" if errors == 0 else "FAIL")
    return errors


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    sys.exit(0 if validate(args.verbose) == 0 else 1)
