import json
import urllib.request

BASE_URL = "http://127.0.0.1:8000"

def post(endpoint, data):
    req = urllib.request.Request(
        f"{BASE_URL}{endpoint}",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))

print("================================================================================")
print("CASE 1: FEASIBILITY CONFLICT (6 Bedrooms on 25x45 5 Marla Plot)")
print("================================================================================")
payload_1 = {
    "prompt": "5 Marla 25x45 house with 6 master bedrooms, 6 attached baths, 2 drawing rooms, double car porch in Lahore",
    "plot_width": 25.0,
    "plot_length": 45.0,
    "floors": 2,
    "bedrooms": 6,
    "bathrooms": 6,
    "budget_tier": "standard",
}
status_1, resp_1 = post("/api/generate", payload_1)
print(f"HTTP Status: {status_1}")
print("API Response JSON:")
print(json.dumps(resp_1, indent=2))

print("\n================================================================================")
print("CASE 2: FAILED DESIGN (LDA 10 Marla with 0 ft Side Setback - Single Authority)")
print("================================================================================")
script_2 = (
    "PLOT 35 x 65\n"
    "SETBACKS front 10 rear 7 side 0\n"
    "LEVEL 0 \"GROUND FLOOR\"\n"
    "ROWS\n"
    "  10 COLS\n"
    "    35 CAR PORCH\n"
    "  14 COLS\n"
    "    20 TV LOUNGE\n"
    "    15 DRAWING ROOM\n"
    "  16 COLS\n"
    "    20 BEDROOM 1\n"
    "    15 KITCHEN\n"
    "LEVEL 1 \"FIRST FLOOR\"\n"
    "ROWS\n"
    "  14 COLS\n"
    "    20 UPPER LOUNGE\n"
    "    15 BEDROOM 2\n"
    "  16 COLS\n"
    "    20 BEDROOM 3\n"
    "    15 BEDROOM 4\n"
)
payload_2 = {
    "script": script_2,
    "plot_width": 35.0,
    "plot_length": 65.0,
    "floors": 2,
    "bedrooms": 4,
    "bathrooms": 4,
    "requirements": {"authority": "LDA", "city": "Lahore"}
}
status_2, resp_2 = post("/api/script/run", payload_2)
print(f"HTTP Status: {status_2}")
print("API Response JSON (Quality Gate & Validation subset):")
print(json.dumps({
    "success": resp_2.get("success"),
    "passed": resp_2.get("passed"),
    "quality_status": resp_2.get("quality_status"),
    "validation": resp_2.get("validation"),
    "quality_gate": resp_2.get("quality_gate")
}, indent=2))

print("\n================================================================================")
print("CASE 3: PASSED DESIGN (LDA 10 Marla with 10' front, 7' rear, 5' side setback)")
print("================================================================================")
script_3 = (
    "PLOT 35 x 65\n"
    "SETBACKS front 10 rear 7 side 5\n"
    "LEVEL 0 \"GROUND FLOOR\"\n"
    "ROWS\n"
    "  15 COLS\n"
    "    12 | CAR PORCH | porch | door: STREET | gate\n"
    "    18 | DRAWING ROOM | drawing | door: CAR PORCH\n"
    "    5 | PASSAGE | open\n"
    "  16 COLS\n"
    "    18 | TV LOUNGE | lounge | door: CAR PORCH\n"
    "    6 | STAIRCASE | stair | door: TV LOUNGE\n"
    "    6 | KITCHEN | kitchen | door: TV LOUNGE\n"
    "    5 | PASSAGE | open\n"
    "  17 COLS\n"
    "    18 | BEDROOM 1 | bedroom | door: TV LOUNGE\n"
    "    12 | BATH 1 | bath | door: BEDROOM 1\n"
    "    5 | PASSAGE | open\n"
)
payload_3 = {
    "script": script_3,
    "plot_width": 35.0,
    "plot_length": 65.0,
    "floors": 1,
    "bedrooms": 1,
    "bathrooms": 1,
    "requirements": {"authority": "LDA", "city": "Lahore"}
}
status_3, resp_3 = post("/api/script/run", payload_3)
print(f"HTTP Status: {status_3}")
print("API Response JSON (Quality Gate & Validation subset):")
print(json.dumps({
    "success": resp_3.get("success"),
    "passed": resp_3.get("passed"),
    "quality_status": resp_3.get("quality_status"),
    "validation": resp_3.get("validation"),
    "quality_gate": resp_3.get("quality_gate")
}, indent=2))

print("\n================================================================================")
print("CASE 4: SIMULATED 429 QUOTA EXHAUSTION MESSAGE PATH")
print("================================================================================")
# Test the exact regex parsing and 429 response formatter in api_server.py line 1650
import re
raw_gemini_error = "429 RESOURCE_EXHAUSTED. {'error': {'code': 429, 'message': 'You exceeded your current quota. Please retry after 12:45:00 UTC.'}}"
retry_match = re.search(r"retry after\s*([0-9a-zA-Z\s\.:]+)", raw_gemini_error, re.I)
retry_time = retry_match.group(1).strip() if retry_match else "midnight UTC (daily quota reset)"
resp_429 = {
    "success": False,
    "status": "FAIL",
    "error": f"Gemini daily quota exhausted, retry after {retry_time}.",
    "message": f"Gemini daily quota exhausted, retry after {retry_time}."
}
print("Simulated 429 JSON response:")
print(json.dumps(resp_429, indent=2))
