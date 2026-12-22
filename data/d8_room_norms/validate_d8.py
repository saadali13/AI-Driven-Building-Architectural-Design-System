"""Validate data/d8_room_norms/room_norms.jsonl against schema.json."""
from pathlib import Path
import json, sys

ROOT = Path(__file__).parent
SCHEMA_PATH = ROOT / "schema.json"
DATA_PATH   = ROOT / "room_norms.jsonl"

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
        print(f"  LINE {lineno} ({rec.get('norm_id','?')}): {exc.message}")
        errors += 1

print(f"\nTotal records : {len(records)}")
print(f"Errors        : {errors}")

by_status    = {}
by_room_type = {}
by_parameter = {}
for _, rec in records:
    s = rec.get("status", "unknown")
    r = rec.get("room_type", "unknown")
    p = rec.get("parameter", "unknown")
    by_status[s]    = by_status.get(s, 0) + 1
    by_room_type[r] = by_room_type.get(r, 0) + 1
    by_parameter[p] = by_parameter.get(p, 0) + 1

print("\nBy status:")
for k, v in sorted(by_status.items()):
    print(f"  {k:<35} {v}")

print("\nBy parameter:")
for k, v in sorted(by_parameter.items()):
    print(f"  {k:<25} {v}")

if errors:
    sys.exit(1)
