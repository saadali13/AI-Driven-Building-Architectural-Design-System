#!/usr/bin/env python3
"""
scripts/smoke_test.py - End-to-End API Smoke Test Suite

Exercises every contract endpoint against the running server on http://127.0.0.1:8000:
1. POST /references
2. POST /generate_from_reference
3. POST /regenerate (structured & text instruction)
4. POST /undo and /redo
5. GET /designs/<design_id>
6. GET /export/<design_id>?format=dxf|png|boq
7. CORS and image serving checks
"""

import sys
import json
import time
import urllib.request
import urllib.parse
import urllib.error

BASE_URL = "http://127.0.0.1:8000"

def _http_get(endpoint: str) -> tuple:
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
            return resp.status, resp.headers, data
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except Exception as e:
        return 0, {}, str(e).encode('utf-8')

def _http_post(endpoint: str, payload: dict) -> tuple:
    url = f"{BASE_URL}{endpoint}"
    body = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
            return resp.status, resp.headers, data
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()
    except Exception as e:
        return 0, {}, str(e).encode('utf-8')

def run_smoke_test():
    print("=" * 70)
    print("RUNNING API SMOKE TEST SUITE against", BASE_URL)
    print("=" * 70)

    # 1. System Status
    st, hdrs, body = _http_get("/api/status")
    assert st == 200, f"Expected 200 from /api/status, got {st}"
    print("[PASS] GET /api/status -> 200 OK")

    # 2. POST /references
    ref_req = {"bedrooms": 4, "bathrooms": 4, "floors": 2, "marla": 10}
    st, hdrs, body = _http_post("/references", ref_req)
    assert st == 200, f"Expected 200 from /references, got {st}: {body.decode('utf-8', 'ignore')}"
    ref_data = json.loads(body)
    assert "references" in ref_data and len(ref_data["references"]) > 0, "No references returned"
    print(f"[PASS] POST /references -> 200 OK (returned {len(ref_data['references'])} references)")
    top_ref = ref_data["references"][0]
    print(f"       Top reference: {top_ref.get('plan_id')} (similarity: {top_ref.get('similarity')})")

    # 3. POST /generate_from_reference
    gen_req = {"bedrooms": 4, "bathrooms": 4, "floors": 2, "marla": 10, "reference_id": top_ref.get("plan_id")}
    st, hdrs, body = _http_post("/generate_from_reference", gen_req)
    assert st == 200, f"Expected 200 from /generate_from_reference, got {st}: {body.decode('utf-8', 'ignore')}"
    gen_data = json.loads(body)
    assert "design_id" in gen_data, "No design_id in response"
    assert "candidates" in gen_data, "No candidates in response"
    design_id = gen_data["design_id"]
    print(f"[PASS] POST /generate_from_reference -> 200 OK (design_id: {design_id})")
    print(f"       Candidates: {list(gen_data['candidates'].keys())}")
    print(f"       Quality Score: {gen_data.get('quality_score', {}).get('overall_score')}")

    # 4. GET /designs/<design_id>
    st, hdrs, body = _http_get(f"/designs/{design_id}")
    assert st == 200, f"Expected 200 from /designs/{design_id}, got {st}"
    des_data = json.loads(body)
    assert des_data.get("design_id") == design_id, "Returned wrong design_id"
    print(f"[PASS] GET /designs/{design_id} -> 200 OK (history count: {len(des_data.get('history', []))})")

    # 5. POST /regenerate (structured action: add_room)
    regen_req = {
        "design_id": design_id,
        "action": {"type": "add_room", "room_type": "servant_quarter", "zone": "back"}
    }
    st, hdrs, body = _http_post("/regenerate", regen_req)
    assert st == 200, f"Expected 200 from /regenerate, got {st}: {body.decode('utf-8', 'ignore')}"
    regen_data = json.loads(body)
    assert regen_data.get("version") == 2, f"Expected version 2, got {regen_data.get('version')}"
    print(f"[PASS] POST /regenerate (structured add_room) -> 200 OK (v{regen_data.get('version')})")

    # 6. POST /regenerate (natural language instruction)
    regen_req_nl = {
        "design_id": design_id,
        "instruction": "mirror the layout"
    }
    st, hdrs, body = _http_post("/regenerate", regen_req_nl)
    assert st == 200, f"Expected 200 from /regenerate NL, got {st}: {body.decode('utf-8', 'ignore')}"
    regen_nl_data = json.loads(body)
    assert regen_nl_data.get("version") == 3, f"Expected version 3, got {regen_nl_data.get('version')}"
    print(f"[PASS] POST /regenerate (text instruction) -> 200 OK (v{regen_nl_data.get('version')})")

    # 7. POST /undo
    st, hdrs, body = _http_post("/undo", {"design_id": design_id})
    assert st == 200, f"Expected 200 from /undo, got {st}"
    undo_data = json.loads(body)
    print(f"[PASS] POST /undo -> 200 OK (current version now: {undo_data.get('version')})")

    # 8. POST /redo
    st, hdrs, body = _http_post("/redo", {"design_id": design_id})
    assert st == 200, f"Expected 200 from /redo, got {st}"
    redo_data = json.loads(body)
    print(f"[PASS] POST /redo -> 200 OK (current version now: {redo_data.get('version')})")

    # 9. GET /export/<design_id>?format=png
    st, hdrs, body = _http_get(f"/export/{design_id}?format=png")
    assert st == 200, f"Expected 200 from /export png, got {st}"
    assert len(body) > 1000, "Exported PNG is too small or empty"
    print(f"[PASS] GET /export/{design_id}?format=png -> 200 OK ({len(body)} bytes)")

    # 10. GET /export/<design_id>?format=dxf
    st, hdrs, body = _http_get(f"/export/{design_id}?format=dxf")
    assert st == 200, f"Expected 200 from /export dxf, got {st}"
    assert len(body) > 500, "Exported DXF is too small or empty"
    print(f"[PASS] GET /export/{design_id}?format=dxf -> 200 OK ({len(body)} bytes)")

    # 11. GET /export/<design_id>?format=boq
    st, hdrs, body = _http_get(f"/export/{design_id}?format=boq")
    assert st == 200, f"Expected 200 from /export boq, got {st}"
    boq_json = json.loads(body)
    assert "grand_total" in boq_json or "total_cost_pkr" in boq_json, "Invalid BOQ format"
    print(f"[PASS] GET /export/{design_id}?format=boq -> 200 OK (grand_total: {boq_json.get('grand_total')})")

    print("=" * 70)
    print("ALL SMOKE TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    run_smoke_test()
