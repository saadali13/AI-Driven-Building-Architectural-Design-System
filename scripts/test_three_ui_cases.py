import urllib.request
import json
import sys

BASE_URL = "http://127.0.0.1:8000"

def call_api(endpoint, payload):
    url = f"{BASE_URL}{endpoint}"
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode('utf-8')), resp.status
    except urllib.error.HTTPError as e:
        body = e.read().decode('utf-8')
        try:
            return json.loads(body), e.code
        except Exception:
            return {"raw": body}, e.code
    except Exception as ex:
        return {"error": str(ex)}, 500

print("=== CASE A: FEASIBILITY CONFLICT ===")
# 6 bedrooms on 25x45 5 Marla plot in Lahore
payload_a = {
    "prompt": "5 Marla 25x45 house with 6 master bedrooms, 6 attached baths, 2 drawing rooms, double car porch in Lahore",
    "plot_width": 25.0,
    "plot_length": 45.0,
    "floors": 2,
    "bedrooms": 6,
    "bathrooms": 6,
    "budget_tier": "standard",
}
resp_a, code_a = call_api("/api/generate", payload_a)
print(f"HTTP Status Code: {code_a}")
print(f"success: {resp_a.get('success')}")
print(f"feasibility_conflict: {resp_a.get('feasibility_conflict')}")
feas_a = resp_a.get("feasibility", {})
print(f"feasibility.status: {feas_a.get('status')}")
print(f"conflicts: {feas_a.get('conflicts')}")
print(f"options: {[o.get('title') for o in feas_a.get('options', [])]}")

print("\n=== CASE B: GENERATED DESIGN WITH PASSED=FALSE (LDA SINGLE AUTHORITY) ===")
# Run script that violates LDA 10 Marla mandatory 5ft side setback
script_b = (
    "PLOT 35 x 65\n"
    "SETBACKS front 10 rear 7 side 0\n"
    "LEVEL 0 \"GROUND FLOOR\"\n"
    "ROWS\n"
    "  10 COLS\n"
    "    20 | CAR PORCH | car_porch\n"
    "    15 | FRONT LAWN | lawn\n"
    "  20 COLS\n"
    "    10 | DRAWING ROOM | drawing | door: CAR PORCH\n"
    "    25 | TV LOUNGE | lounge | door: DRAWING ROOM\n"
    "  20 COLS\n"
    "    17 | BEDROOM 1 | bedroom | door: TV LOUNGE\n"
    "    18 | BEDROOM 2 | bedroom | door: TV LOUNGE\n"
    "  15 | REAR LAWN | lawn | door: TV LOUNGE\n"
)
payload_b = {
    "script": script_b,
    "plot_width": 35.0,
    "plot_length": 65.0,
    "floors": 1,
    "bedrooms": 2,
    "bathrooms": 1,
    "prompt": "10 Marla house in Lahore",
}
resp_b, code_b = call_api("/api/script/run", payload_b)
print(f"HTTP Status Code: {code_b}")
print(f"passed: {resp_b.get('passed')}")
print(f"quality_status: {resp_b.get('quality_status')}")
val_b = resp_b.get("validation", {})
print(f"validation.status: {val_b.get('status')}")
print(f"Errors ({len(val_b.get('errors', []))}):")
for e in val_b.get("errors", [])[:3]:
    if isinstance(e, dict):
        print(f"  • {e.get('code')}: {e.get('message')}")
    else:
        print(f"  • {e}")

print("\n=== CASE C: PASSED COMPLIANT DESIGN (LDA 10 MARLA) ===")
# Run compliant 10 Marla script respecting 10' front, 7' rear, 5' side setback
script_c = (
    "PLOT 35 x 65\n"
    "SETBACKS front 10 rear 7 side 5\n"
    "LEVEL 0 \"GROUND FLOOR\"\n"
    "ROWS\n"
    "  10 COLS\n"
    "    16 | CAR PORCH | car_porch | furniture: car\n"
    "    14 | FRONT LAWN | lawn\n"
    "    5 | SIDE PASSAGE | outdoor\n"
    "  18 COLS\n"
    "    30 COLS\n"
    "      13 | DRAWING ROOM | drawing | door: ENT LOBBY | furniture: sofa_3, coffee_table\n"
    "      17 ROWS\n"
    "        6 | ENT LOBBY | entrance | door: CAR PORCH\n"
    "        12 | LIVING LOUNGE | lounge | door: ENT LOBBY | furniture: sofa_3, tv_console\n"
    "    5 | SIDE PASSAGE | outdoor\n"
    "  14 COLS\n"
    "    30 COLS\n"
    "      8 ROWS\n"
    "        9 | KITCHEN | kitchen | door: LIVING LOUNGE | furniture: counter, sink, hob\n"
    "        5 | OTS | ots\n"
    "      16 | LIVING LOUNGE | lounge | door: LIVING LOUNGE | furniture: dining_6\n"
    "      6 | STAIR | stair | door: LIVING LOUNGE\n"
    "    5 | SIDE PASSAGE | outdoor\n"
    "  16 COLS\n"
    "    30 COLS\n"
    "      12 | BEDROOM 1 | bedroom | door: LIVING LOUNGE | furniture: king_bed, wardrobe\n"
    "      6 ROWS\n"
    "        8 | BATH 1 | bath | door: BEDROOM 1\n"
    "        8 | BATH 2 | bath | door: BEDROOM 2\n"
    "      12 | BEDROOM 2 | bedroom | door: LIVING LOUNGE | furniture: queen_bed, wardrobe\n"
    "    5 | SIDE PASSAGE | outdoor\n"
    "  7 COLS\n"
    "    30 | REAR LAWN | lawn | door: LIVING LOUNGE\n"
    "    5 | SIDE PASSAGE | outdoor\n"
)
payload_c = {
    "script": script_c,
    "plot_width": 35.0,
    "plot_length": 65.0,
    "floors": 1,
    "bedrooms": 2,
    "bathrooms": 2,
    "prompt": "10 Marla house in Lahore",
}
resp_c, code_c = call_api("/api/script/run", payload_c)
print(f"HTTP Status Code: {code_c}")
print(f"passed: {resp_c.get('passed')}")
print(f"quality_status: {resp_c.get('quality_status')}")
val_c = resp_c.get("validation", {})
print(f"validation.status: {val_c.get('status')}")
print(f"Errors Count: {len(val_c.get('errors', []))}")
print(f"Warnings Count: {len(val_c.get('warnings', []))}")
