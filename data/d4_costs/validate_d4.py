"""Validate data/d4_costs/costs.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "costs.jsonl"

try:
    import jsonschema
except ImportError:
    sys.exit("jsonschema not installed — run: pip install jsonschema --break-system-packages")

schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))

records = []
with DATA_PATH.open(encoding="utf-8") as fh:
    for lineno, line in enumerate(fh, 1):
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"  LINE {lineno}: JSON parse error — {exc}")
            continue
        records.append((lineno, rec))

errors = 0
for lineno, rec in records:
    try:
        jsonschema.validate(rec, schema)
    except jsonschema.ValidationError as exc:
        print(f"  LINE {lineno} ({rec.get('cost_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

if records:
    by_status   = {}
    by_category = {}
    for _, rec in records:
        s = rec.get("status", "unknown")
        c = rec.get("category", "unknown")
        by_status[s]   = by_status.get(s, 0) + 1
        by_category[c] = by_category.get(c, 0) + 1
    print("\nBy status:")
    for k, v in sorted(by_status.items()):
        print(f"  {k:<35} {v}")
    print("\nBy category:")
    for k, v in sorted(by_category.items()):
        print(f"  {k:<30} {v}")
else:
    print("\n(empty — awaiting cost data from user)")

if errors:
    sys.exit(1)
