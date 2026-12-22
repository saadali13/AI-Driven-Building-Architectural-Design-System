"""
Run live Gemini generation tests across 12 diverse briefs via /api/generate.
Measures: first-attempt pass rate (target >= 80%), retries, quality status, and BOQ metadata.
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error

TEST_BRIEFS = [
    {
        "id": "TC-01",
        "name": "3 Marla Lahore (LDA)",
        "payload": {
            "prompt": "Modern 2-storey house on 3 Marla plot in Lahore under LDA bylaws with 2 bedrooms, kitchen, TV lounge, and car porch.",
            "plot_width": 20.0,
            "plot_length": 33.75,
            "floors": 2,
            "bedrooms": 2,
            "bathrooms": 2,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    },
    {
        "id": "TC-02",
        "name": "5 Marla Lahore (LDA)",
        "payload": {
            "prompt": "5 Marla 2-storey family home in Lahore under LDA bylaws, 25x45 ft, 3 bedrooms with attached baths, drawing room, kitchen, porch.",
            "plot_width": 25.0,
            "plot_length": 45.0,
            "floors": 2,
            "bedrooms": 3,
            "bathrooms": 3,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    },
    {
        "id": "TC-03",
        "name": "5 Marla Rawalpindi (Bahria Town)",
        "payload": {
            "prompt": "5 Marla double storey house in Bahria Town Rawalpindi, 25x45 ft, 3 bedrooms, open kitchen, living room, car porch.",
            "plot_width": 25.0,
            "plot_length": 45.0,
            "floors": 2,
            "bedrooms": 3,
            "bathrooms": 3,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    },
    {
        "id": "TC-04",
        "name": "7 Marla Lahore (LDA)",
        "payload": {
            "prompt": "7 Marla 2-storey house in Lahore under LDA bylaws, 30x52.5 ft, 4 bedrooms, drawing room, kitchen, TV lounge, car porch.",
            "plot_width": 30.0,
            "plot_length": 52.5,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    },
    {
        "id": "TC-05",
        "name": "8 Marla Rawalpindi (RDA)",
        "payload": {
            "prompt": "8 Marla 2-storey residence in Rawalpindi RDA jurisdiction, 30x60 ft, 4 bedrooms, dining/drawing, kitchen, parking for 2 cars.",
            "plot_width": 30.0,
            "plot_length": 60.0,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    },
    {
        "id": "TC-06",
        "name": "10 Marla Lahore (LDA)",
        "payload": {
            "prompt": "10 Marla luxury 2-storey house in Lahore LDA, 35x65 ft, 4 bedrooms, drawing and dining, spacious lounge, 2-car porch, lawn.",
            "plot_width": 35.0,
            "plot_length": 65.0,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-07",
        "name": "10 Marla Islamabad (CDA)",
        "payload": {
            "prompt": "10 Marla residence in Islamabad CDA sector, 35x70 ft, 4 bedrooms, drawing room, modular kitchen, open terrace, servant quarter.",
            "plot_width": 35.0,
            "plot_length": 70.0,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-08",
        "name": "12 Marla Lahore (DHA Lahore)",
        "payload": {
            "prompt": "12 Marla house in DHA Lahore Phase 6, 40x67.5 ft, 4 master bedrooms, elegant facade, double height lobby, 2-car porch.",
            "plot_width": 40.0,
            "plot_length": 67.5,
            "floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-09",
        "name": "1 Kanal Lahore (LDA)",
        "payload": {
            "prompt": "1 Kanal luxury residence in Lahore LDA, 50x90 ft, 5 en-suite bedrooms, formal drawing room, dirty kitchen and main kitchen, 3-car porch, front and rear lawns.",
            "plot_width": 50.0,
            "plot_length": 90.0,
            "floors": 2,
            "bedrooms": 5,
            "bathrooms": 5,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-10",
        "name": "1 Kanal Islamabad (DHA Islamabad)",
        "payload": {
            "prompt": "1 Kanal mansion in DHA Islamabad, 50x90 ft, 5 bedrooms, double height entry foyer, swimming pool / rear deck, servant quarter, 3-car garage.",
            "plot_width": 50.0,
            "plot_length": 90.0,
            "floors": 2,
            "bedrooms": 5,
            "bathrooms": 5,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-11",
        "name": "2 Kanal Lahore (LDA)",
        "payload": {
            "prompt": "2 Kanal grand estate in Lahore LDA, 75x120 ft, 6 bedrooms, formal entertaining wing, private family wing, wide setbacks, circular driveway.",
            "plot_width": 75.0,
            "plot_length": 120.0,
            "floors": 2,
            "bedrooms": 6,
            "bathrooms": 6,
            "style": "Modern Contemporary",
            "budget_tier": "premium"
        }
    },
    {
        "id": "TC-12",
        "name": "22x48 ft Bahria Rawalpindi (Single Storey)",
        "payload": {
            "prompt": "Compact single storey bungalow on 22x48 ft plot in Bahria Town Rawalpindi, 2 bedrooms, drawing room, kitchen, car porch.",
            "plot_width": 22.0,
            "plot_length": 48.0,
            "floors": 1,
            "bedrooms": 2,
            "bathrooms": 2,
            "style": "Modern Contemporary",
            "budget_tier": "standard"
        }
    }
]

def run_tests():
    url = "http://127.0.0.1:8000/api/generate"
    print("=" * 80)
    print("RUNNING LIVE GENERATION MATRIX ACROSS 12 BRIEFS")
    print("Endpoint:", url)
    print("=" * 80)

    results = []
    first_attempt_passes = 0
    total_passes = 0

    for i, tc in enumerate(TEST_BRIEFS, start=1):
        print(f"\n[{i}/12] Testing: {tc['id']} - {tc['name']}")
        payload_bytes = json.dumps(tc["payload"]).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload_bytes,
            headers={"Content-Type": "application/json"}
        )

        start_t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                status_code = response.getcode()
                body = response.read().decode("utf-8")
                res = json.loads(body)
        except urllib.error.HTTPError as e:
            status_code = e.code
            body = e.read().decode("utf-8")
            try:
                res = json.loads(body)
            except Exception:
                res = {"error": body}
        except Exception as e:
            status_code = 500
            res = {"error": str(e)}

        elapsed = time.time() - start_t
        success = res.get("success", False)
        passed = res.get("passed", False)
        quality_status = res.get("quality_status") or ("PASS" if passed else "FAIL")
        quality_errors = res.get("quality_errors") or res.get("conflicts") or []
        model_used = res.get("model_used", "N/A")
        retries = res.get("retries_attempted", 0)

        # BOQ / Cost details
        cost_data = res.get("cost_estimate") or {}
        grand_total = cost_data.get("grand_total")
        rate_city = cost_data.get("rate_city")
        rate_status = cost_data.get("rate_status")
        rate_date = cost_data.get("rate_date")

        is_first_pass = passed and (retries == 0)
        if passed:
            total_passes += 1
        if is_first_pass:
            first_attempt_passes += 1

        res_record = {
            "id": tc["id"],
            "name": tc["name"],
            "status_code": status_code,
            "success": success,
            "passed": passed,
            "quality_status": quality_status,
            "first_attempt_pass": is_first_pass,
            "retries": retries,
            "model_used": model_used,
            "quality_errors": len(quality_errors),
            "errors": [e.get("message", str(e)) if isinstance(e, dict) else str(e) for e in quality_errors[:3]],
            "elapsed_s": round(elapsed, 1),
            "grand_total_pkr": grand_total,
            "rate_city": rate_city,
            "rate_status": rate_status,
            "rate_date": rate_date
        }
        results.append(res_record)

        print(f"    Status: {status_code} | Passed: {passed} ({quality_status}) | 1st Pass: {is_first_pass} | Retries: {retries}")
        print(f"    Model: {model_used} | Time: {res_record['elapsed_s']}s")
        if grand_total:
            print(f"    Cost: PKR {grand_total:,.0f} | City: {rate_city} ({rate_status}) | Date: {rate_date}")
        if quality_errors:
            print(f"    Errors ({len(quality_errors)}): {res_record['errors']}")

    print("\n" + "=" * 80)
    print("LIVE MATRIX GENERATION SUMMARY")
    print("=" * 80)
    print(f"Total Briefs Tested:        12")
    print(f"Passed Quality Gates:       {total_passes} / 12 ({total_passes/12*100:.1f}%)")
    print(f"First-Attempt Passes:       {first_attempt_passes} / 12 ({first_attempt_passes/12*100:.1f}%)")

    summary_file = "output/live_generation_matrix_results.json"
    os.makedirs("output", exist_ok=True)
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Results written to: {summary_file}")
    return results

if __name__ == "__main__":
    run_tests()
