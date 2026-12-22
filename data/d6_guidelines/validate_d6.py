#!/usr/bin/env python3
"""
validate_d6.py — Validate data/d6_guidelines/guidelines.jsonl against schema.json
Usage:  python validate_d6.py [--verbose]
Exit 0  = all records pass; non-zero = failures found.
"""
from __future__ import annotations
import json
import sys
import argparse
from pathlib import Path

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed. Run: pip install jsonschema --break-system-packages")
    sys.exit(2)

HERE = Path(__file__).parent
SCHEMA_PATH = HERE / "schema.json"
DATA_PATH   = HERE / "guidelines.jsonl"

REQUIRED_ID_PATTERN = r"^gl_[0-9]{3,}$"


def load_schema() -> dict:
    with SCHEMA_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def load_records() -> list[tuple[int, dict]]:
    records = []
    with DATA_PATH.open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                records.append((lineno, json.loads(raw)))
            except json.JSONDecodeError as e:
                print(f"  LINE {lineno}: JSON parse error — {e}")
    return records


def validate(verbose: bool = False) -> int:
    schema = load_schema()
    validator_cls = jsonschema.Draft7Validator
    validator_cls.check_schema(schema)
    validator = validator_cls(schema)

    records = load_records()
    errors_total = 0
    ids_seen: set[str] = set()

    for lineno, rec in records:
        errs = list(validator.iter_errors(rec))
        gid  = rec.get("guideline_id", f"<missing id on line {lineno}>")

        # Duplicate ID check
        if gid in ids_seen:
            errs.append(f"DUPLICATE guideline_id: {gid}")
        ids_seen.add(gid)

        if errs:
            errors_total += len(errs)
            print(f"  FAIL  line {lineno:4d}  [{gid}]")
            for e in errs:
                if isinstance(e, str):
                    print(f"          {e}")
                else:
                    print(f"          {'/'.join(map(str,e.absolute_path))}: {e.message}")
        elif verbose:
            print(f"  OK    line {lineno:4d}  [{gid}]")

    total_records = len(records)
    unique_ids    = len(ids_seen)
    print()
    print(f"Records read   : {total_records}")
    print(f"Unique IDs     : {unique_ids}")
    print(f"Validation errors: {errors_total}")

    if errors_total:
        print("RESULT: FAIL")
        return 1

    # Category summary
    from collections import Counter
    cats = Counter(r.get("category", "unknown") for _, r in records)
    statuses = Counter(r.get("status", "unknown") for _, r in records)
    print()
    print("Category breakdown:")
    for cat, cnt in sorted(cats.items()):
        print(f"  {cat:<30s} {cnt:3d}")
    print()
    print("Status breakdown:")
    for st, cnt in sorted(statuses.items()):
        print(f"  {st:<35s} {cnt:3d}")

    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true", help="Print OK lines too")
    args = ap.parse_args()
    sys.exit(validate(args.verbose))
