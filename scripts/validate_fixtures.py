import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.plan_geometry_engine import validate_floor

fixtures_dir = os.path.join(PROJECT_ROOT, "tests", "fixtures")
e0f_geo_path = os.path.join(fixtures_dir, "e0f863", "layout_geometry.json")
d0e_geo_path = os.path.join(fixtures_dir, "d0e205", "layout_geometry.json")

print("=== 1. JSON PARSE VALIDATION ===")
with open(e0f_geo_path, "r", encoding="utf-8") as f:
    e0f_geo = json.load(f)
print(f"e0f863: JSON parsed successfully ({len(e0f_geo['floors'])} floors)")

with open(d0e_geo_path, "r", encoding="utf-8") as f:
    d0e_geo = json.load(f)
print(f"d0e205: JSON parsed successfully ({len(d0e_geo['floors'])} floors)")

print("\n=== 2. ROOM IDS & ROLE TABLE VALIDATION ===")
e0f_gf_rooms = [r["id"] for r in e0f_geo["floors"][0]["rooms"]]
e0f_gf_names = [r["name"] for r in e0f_geo["floors"][0]["rooms"]]
print("e0f863 Ground Floor Rooms (ids):")
for r in e0f_geo["floors"][0]["rooms"]:
    print(f"  {r['id']:<20} | {r['name']:<18} | cat={r.get('category')}")

expected_e0f_elements = [
    "front lawn", "car porch", "drawing room", "tv lounge", "kitchen",
    "dirty kitchen", "ots", "bedroom 1", "bath 1", "bedroom 2", "bath 2", "stair", "rear lawn"
]
for exp in expected_e0f_elements:
    found = any(exp in n.lower() or exp in i.lower() for n, i in zip(e0f_gf_names, e0f_gf_rooms))
    print(f"  Expected '{exp}': {'FOUND' if found else 'MISSING'}")

print("\nd0e205 Ground Floor Rooms (ids):")
for r in d0e_geo["floors"][0]["rooms"]:
    print(f"  {r['id']:<20} | {r['name']:<18} | cat={r.get('category')}")

print("\n=== 3. FIVE VALIDITY GATES VALIDATION ===")
target_codes = {"STAIR_MISSING", "BATH_MISSING", "KITCHEN_FLOOR", "SETBACK_AS_ROOM", "REACHABILITY"}

# Validate e0f863
e0f_found_codes = set()
for fl in e0f_geo["floors"]:
    lvl = fl.get("level", 0)
    errs = validate_floor(
        fl["rooms"], fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
        plot_w=35.0, plot_l=65.0, front_sb=10.75, rear_sb=5.375, level=lvl, side_sb=0.0
    )
    for e in errs:
        if e.get("level") == "error" and e.get("code") in target_codes:
            e0f_found_codes.add(e.get("code"))

print(f"e0f863 target codes found: {e0f_found_codes} (Expected: set()) -> {'PASS' if len(e0f_found_codes) == 0 else 'FAIL'}")

# Validate d0e205
d0e_found_codes = set()
for fl in d0e_geo["floors"]:
    lvl = fl.get("level", 0)
    errs = validate_floor(
        fl["rooms"], fl.get("doors", []), fl.get("windows", []), fl.get("furniture", []),
        plot_w=35.0, plot_l=65.0, front_sb=10.75, rear_sb=5.375, level=lvl, side_sb=5.375
    )
    for e in errs:
        if e.get("level") == "error":
            d0e_found_codes.add(e.get("code"))

print(f"d0e205 target codes found: {d0e_found_codes & target_codes}")
print(f"d0e205 missing target codes: {target_codes - d0e_found_codes} -> {'PASS' if target_codes.issubset(d0e_found_codes) else 'FAIL'}")
