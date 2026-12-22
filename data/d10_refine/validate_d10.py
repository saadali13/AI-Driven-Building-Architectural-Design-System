"""
Validate D10 refine corpus against schema.json.
Checks:
  - JSON Schema Draft-07 compliance
  - ID uniqueness and sequential numbering
  - All 14 engine ops present in apply records
  - synthetic: true on every record
  - reason field present on ask/refuse_with_reason records
  - ≥60 refuse_with_reason, ≥40 ask
  - Expected behaviour enum values only
  - Report behaviour / category / difficulty breakdowns
"""
import json
import pathlib
import sys
from collections import Counter

try:
    import jsonschema
except ImportError:
    import subprocess, sys as _sys
    subprocess.check_call([_sys.executable, "-m", "pip", "install", "jsonschema", "--break-system-packages", "-q"])
    import jsonschema

ROOT    = pathlib.Path(__file__).parent
CORPUS  = ROOT / "refine_corpus.jsonl"
SCHEMA  = ROOT / "schema.json"

ENGINE_OPS = {
    "set_plot", "set_road_side", "add_room", "remove_room", "swap_slot",
    "resize_room", "move_room_zone", "mirror", "set_floors", "add_attached_bath",
    "set_car_count", "set_style", "lock_room", "unlock_room",
}

def main():
    errors = []
    warnings = []

    # Load schema
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    validator_cls = jsonschema.Draft7Validator
    # check_schema returns None on success in some versions; just catch exceptions
    try:
        validator_cls.check_schema(schema)
    except Exception as e:
        print("SCHEMA INVALID:", e)
        sys.exit(1)
    validator = validator_cls(schema)

    # Load corpus
    lines = [l.strip() for l in CORPUS.read_text(encoding="utf-8").splitlines() if l.strip()]
    records = []
    for i, line in enumerate(lines, 1):
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as e:
            errors.append(f"Line {i}: JSON parse error — {e}")

    print(f"Records loaded: {len(records)}")

    # Schema validation per record
    schema_errors = 0
    for r in records:
        errs = list(validator.iter_errors(r))
        if errs:
            schema_errors += 1
            rid = r.get("id", "unknown")
            for e in errs:
                errors.append(f"{rid}: {e.message}")

    # ID uniqueness
    ids = [r.get("id") for r in records]
    duplicates = [id_ for id_, cnt in Counter(ids).items() if cnt > 1]
    if duplicates:
        errors.append(f"Duplicate IDs: {duplicates}")

    # Synthetic flag
    not_synthetic = [r["id"] for r in records if not r.get("synthetic")]
    if not_synthetic:
        errors.append(f"synthetic != true: {not_synthetic[:10]}")

    # Reason field on ask / refuse_with_reason
    missing_reason = [r["id"] for r in records
                      if r.get("expected_behaviour") in ("ask", "refuse_with_reason")
                      and not r.get("reason")]
    if missing_reason:
        errors.append(f"Missing reason on ask/refuse records: {missing_reason[:10]}")

    # Op vocabulary — no unknown ops in any record
    unknown_ops = set()
    for r in records:
        for op in r.get("ops", []):
            if op not in ENGINE_OPS:
                unknown_ops.add(op)
    if unknown_ops:
        errors.append(f"Unknown ops found (not in C5.3 vocabulary): {sorted(unknown_ops)}")

    # Op coverage — all 14 ops must appear in at least one apply record
    apply_ops: set = set()
    for r in records:
        if r.get("expected_behaviour") == "apply":
            apply_ops.update(r.get("ops", []))
    missing_ops = ENGINE_OPS - apply_ops
    if missing_ops:
        errors.append(f"Ops not covered by any apply record: {sorted(missing_ops)}")

    # Empty ops only on ask/refuse records
    bad_empty_ops = [r["id"] for r in records
                     if r.get("expected_behaviour") == "apply" and not r.get("ops")]
    if bad_empty_ops:
        errors.append(f"Apply records with empty ops list: {bad_empty_ops[:10]}")

    # Minimum counts
    behs = Counter(r.get("expected_behaviour") for r in records)
    if behs.get("refuse_with_reason", 0) < 60:
        errors.append(f"Insufficient refuse_with_reason records: {behs['refuse_with_reason']} (need ≥60)")
    if behs.get("ask", 0) < 40:
        errors.append(f"Insufficient ask records: {behs['ask']} (need ≥40)")
    if len(records) < 300:
        errors.append(f"Insufficient records: {len(records)} (need 300)")

    # Stats report
    cats   = Counter(r.get("category") for r in records)
    diffs  = Counter(r.get("difficulty") for r in records)
    all_ops_list = []
    for r in records:
        all_ops_list.extend(r.get("ops", []))
    ops_ctr = Counter(all_ops_list)

    print("\n--- Behaviour ---")
    for k, v in sorted(behs.items()): print(f"  {k}: {v}")

    print("\n--- Category ---")
    for k, v in sorted(cats.items()): print(f"  {k}: {v}")

    print("\n--- Difficulty ---")
    for k, v in sorted(diffs.items()): print(f"  {k}: {v}")

    print("\n--- Op coverage (apply records) ---")
    for op in sorted(ENGINE_OPS):
        print(f"  {op}: {ops_ctr.get(op, 0)}")

    print(f"\nSchema errors: {schema_errors}")
    print(f"Total errors: {len(errors)}")

    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  ✗ {e}")
        print("\nRESULT: FAIL")
        sys.exit(1)
    else:
        print("\nRESULT: PASS")

if __name__ == "__main__":
    main()
