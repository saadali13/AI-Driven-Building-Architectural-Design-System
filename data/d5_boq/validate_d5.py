#!/usr/bin/env python3
"""
validate_d5.py — Validate D5 BOQ files against their schemas.
Validates:
  - quantity_factors.jsonl against schema.json
  - materials.jsonl against materials_schema.json
Usage: python validate_d5.py [--verbose]
Exit 0 = all pass.
"""
from __future__ import annotations
import json, sys, argparse
from pathlib import Path
from collections import Counter

try:
    import jsonschema
except ImportError:
    print("ERROR: jsonschema not installed. Run: pip install jsonschema --break-system-packages")
    sys.exit(2)

HERE = Path(__file__).parent


def validate_file(data_path: Path, schema_path: Path, id_field: str, verbose: bool) -> int:
    if not data_path.exists():
        print(f"  SKIP (not found): {data_path.name}")
        return 0
    with schema_path.open(encoding="utf-8") as f:
        schema = json.load(f)
    validator_cls = jsonschema.Draft7Validator
    validator_cls.check_schema(schema)
    validator = validator_cls(schema)

    errors_total = 0
    ids_seen: set[str] = set()
    records: list[tuple[int, dict]] = []

    with data_path.open(encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.strip()
            if not raw:
                continue
            try:
                records.append((lineno, json.loads(raw)))
            except json.JSONDecodeError as e:
                print(f"  LINE {lineno}: JSON parse error — {e}")
                errors_total += 1

    for lineno, rec in records:
        errs = list(validator.iter_errors(rec))
        rid  = rec.get(id_field, f"<no {id_field} on line {lineno}>")
        if rid in ids_seen:
            errs.append(f"DUPLICATE {id_field}: {rid}")
        ids_seen.add(rid)
        if errs:
            errors_total += len(errs)
            print(f"  FAIL  line {lineno:4d}  [{rid}]")
            for e in errs:
                if isinstance(e, str):
                    print(f"          {e}")
                else:
                    print(f"          {'/'.join(map(str,e.absolute_path))}: {e.message}")
        elif verbose:
            print(f"  OK    line {lineno:4d}  [{rid}]")

    print(f"  {data_path.name}: {len(records)} records, {len(ids_seen)} unique IDs, {errors_total} errors")
    return errors_total


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    total_errors = 0

    print("=== quantity_factors.jsonl ===")
    total_errors += validate_file(
        HERE / "quantity_factors.jsonl",
        HERE / "schema.json",
        "factor_id",
        args.verbose
    )

    print("\n=== materials.jsonl ===")
    total_errors += validate_file(
        HERE / "materials.jsonl",
        HERE / "materials_schema.json",
        "material_id",
        args.verbose
    )

    print()
    print(f"Total validation errors: {total_errors}")
    print("RESULT:", "PASS" if total_errors == 0 else "FAIL")
    sys.exit(0 if total_errors == 0 else 1)
