# Interview v3 — Strategy 5 Report

- **Branch:** `feature/interview-v3` (HEAD `c98d88b`, start commit `1a38cb8`)
- **Committed / pushed:** No (uncommitted changes)
- **Backups:** `_backup_20261226/antigravity/*.strategy5.bak`

## Summary of Fixes

| Item | Status | Summary & Proof |
|---|---|---|
| **1. Design answers in final prompt** | DONE | Fixed `cars_stated` regression in `generation/brief_interview.py:_extract_requirements_fields()` (numeric `cars_stated` and parsed int `storeys` are no longer overwritten by raw string answers). Updated `build_final_prompt()` to emit every engine-readable space from answers OR opening text (`drawing_stated`, `dining`, `1 servant quarter`, `a separate entrance to the upper floor`, `study room`, `prayer room`, `laundry / store area`) and parking (`Provide a 2-car porch.` / `No car porch.`). Stopped leaking `household_servant` and `household_rental` into `Notes for the architect`. Added `test_final_prompt_contains_all_design_answers_and_roundtrips` (5 scenarios) — **PASS**. |
| **2. Kitchens vs portions contradiction** | DONE | In `build_final_prompt()`, when `separate_portions` implies two kitchens (e.g. `"Joint family (two kitchens)"`) and `kitchen_type` is `"Closed + dirty kitchen"`, it now writes: `Kitchens: 2 kitchens (ground floor closed + dirty kitchen).` Verified in HTTP case (b) and parsed back with `second_kitchen: true, dirty_kitchen: true`. |
| **3. Approved test updates** | DONE | Updated `test_interview_v3.py::test_skip_stores_labelled_default` and the 6 failing `test_brief_interview_v2.py` tests ONLY for `kitchen_type` (required in core) and `family_members`/`small_children` (household step, skippable). Every parsing assertion (Roman Urdu, negation, kanal/marla, gibberish, correction, no false completion) kept verbatim. Diff shown below. |
| **4. `ARCHAI_LLM_OFF=1` in `interview_brief()`** | DONE | `generation/gemini_cad_engine.py:3622` now checks `os.environ.get("ARCHAI_LLM_OFF", "").strip().lower() in ("1", "true", "yes")` and passes `llm_call_fn=None` (CRLF preserved). Verified with `test_interview_brief_respects_archai_llm_off` (0 LLM calls) and zero `[Gemini interview]` log lines during HTTP transcript runs. |
| **5. HTTP transcripts (b), (c), (f)** | DONE | Re-ran real HTTP `POST /api/brief/interview` (temp SQLite DB, `ARCHAI_LLM_OFF=1`, `ProxyHandler({})`). Full JSON saved to `C:\Users\m\.gemini\antigravity\brain\dab466b2-5e56-41ad-a0fc-9d8f4eaf06c0\scratch\strategy5_http_transcripts.json`. Results & parsed-back values below. |
| **6. Tests & frontend build** | DONE | `43 passed, 1 warning in 94.27s (0:01:34)`, `EXIT_CODE=0` (run alone, zero isolation violations). `npm --prefix frontend-v2 run build` exited `0` (`✓ built in 2.54s`). |

---

## Item 4 — `gemini_cad_engine.py` Change (`ARCHAI_LLM_OFF=1`)

```python
def interview_brief(prompt: str, answers: Optional[Dict[str, str]] = None, skipped: Optional[List[str]] = None,
                    history: Optional[List[Dict[str, str]]] = None, message: Optional[str] = None,
                    api_key: Optional[str] = None, round_num: int = 1, **kwargs) -> Dict[str, Any]:
    """Text-based AI Civil Architect interview turn: conducts a conversational interview using Gemini LLM."""
    from generation.brief_interview import conduct_architect_interview
    llm_off = os.environ.get("ARCHAI_LLM_OFF", "").strip().lower() in ("1", "true", "yes")
    res = conduct_architect_interview(
        prompt=prompt,
        history=history,
        answers=answers if isinstance(answers, dict) else None,
        skipped=skipped if isinstance(skipped, list) else None,
        message=message,
        round_num=int(round_num or 1),
        llm_call_fn=None if llm_off else (lambda p: _call_interview_llm_json(p, api_key=api_key)),
    )
    res["success"] = True
    return res
```

---

## Item 5 — HTTP Transcripts `(b)`, `(c)`, `(f)` & Parsed-Back Values

All calls returned `HTTP 200` with zero `[Gemini interview]` network attempts.

### Case (b): 10 marla joint family with elderly parents
- **Order:** `kitchen_type -> family_members -> small_children -> elderly_person -> separate_portions -> parking_and_outdoor -> style`
- **Final prompt:**
```text
Design a 2-storey residential house on a 10 marla (35 x 65 ft) plot in Bahria Town Rawalpindi. Include 4 bedrooms in total. Kitchens: 2 kitchens (ground floor closed + dirty kitchen). Provide a 2-car porch. Use a Modern Contemporary elevation. Follow Bahria Town Rawalpindi byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- family members: 5 to 7 members
- small children: Yes
- elderly person: Yes, needed
- separate portions: Joint family (two kitchens)
- household elderly: Elderly parents / mobility access requested
- household joint family: Joint family living
```
- **Parsed back:** `{"plot_w": 35.0, "plot_l": 65.0, "storeys": 2, "style": "Modern Contemporary", "bedrooms": 4, "cars": 2, "second_kitchen": true, "dirty_kitchen": true, "extra_rooms": [], "stair_location": null}`

### Case (c): 1 kanal with servant quarter and rental portion
- **Order:** `kitchen_type -> family_members -> small_children -> parking_and_outdoor -> style`
- **Final prompt:**
```text
Design a 2-storey residential house on a 1 kanal (50 x 90 ft) plot in DHA Lahore. Include 5 bedrooms in total. Kitchens: 2 kitchens (one per floor). Additional spaces: 1 servant quarter, a separate entrance to the upper floor. Provide a 2-car porch. Use a Modern Contemporary elevation. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- family members: 5 to 7 members
- small children: No
```
- **Parsed back:** `{"plot_w": 50.0, "plot_l": 90.0, "storeys": 2, "style": "Modern Contemporary", "bedrooms": 5, "cars": 2, "second_kitchen": true, "dirty_kitchen": false, "extra_rooms": ["servant"], "stair_location": "porch"}`

### Case (f): 5 marla small family
- **Order:** `location -> storeys -> rooms -> kitchen_type -> family_members -> small_children -> parking_and_outdoor -> style`
- **Final prompt:**
```text
Design a 2-storey residential house on a 5 marla (25 x 45 ft) plot in LDA Lahore. Include 3 bedrooms in total. Kitchens: 1 closed kitchen. Provide a 1-car porch. Use a Minimalist elevation. Follow LDA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- family members: 2 to 4 members
- small children: No
```
- **Parsed back:** `{"plot_w": 25.0, "plot_l": 45.0, "storeys": 2, "style": "Minimalist", "bedrooms": 3, "cars": 1, "second_kitchen": false, "dirty_kitchen": false, "extra_rooms": [], "stair_location": null}`

---

## Item 3 — Diff of Updated Tests

### `tests/test_brief_interview_v2.py`
```diff
diff --git a/tests/test_brief_interview_v2.py b/tests/test_brief_interview_v2.py
index ad1f3b8..3711d49 100644
--- a/tests/test_brief_interview_v2.py
+++ b/tests/test_brief_interview_v2.py
@@ -7,6 +7,9 @@ def test_interview_roman_urdu_multi_turn_completes_without_loop():
         "lahore mein",
         "do manzil",
         "char kamre aur drawing room",
+        "1 closed kitchen",
+        "5 to 7 members",
+        "Yes",
         "ek gari",
         "modern",
         "bas",
@@ -28,7 +31,7 @@ def test_interview_roman_urdu_multi_turn_completes_without_loop():
         history = res["history"]
         turns += 1
 
-    assert turns <= 7
+    assert turns <= 10
     assert res["interview_complete"] is True
@@ -43,8 +46,8 @@ def test_interview_all_at_once_completes_immediately():
     res = conduct_architect_interview(
         prompt="",
         history=[],
-        message="10 marla DHA lahore 2 storey 4 bed drawing room 1 car porch modern style",
-        skipped=[],
+        message="10 marla DHA lahore 2 storey 4 bed drawing room 1 closed kitchen 1 car porch modern style",
+        skipped=["family_members", "small_children"],
         llm_call_fn=None,
     )
@@ -55,11 +58,12 @@ def test_interview_all_at_once_completes_immediately():
 def test_interview_skip_run_counts_progress_to_6_of_6():
+    skipped_all = ["location_2", "storeys_3", "rooms_4", "kitchen_type", "family_members", "small_children", "parking_and_outdoor_5", "style_6"]
     res1 = conduct_architect_interview(
         prompt="",
         history=[],
         message="5 marla 25x45",
-        skipped=["location_2", "storeys_3", "rooms_4", "parking_and_outdoor_5", "style_6"],
+        skipped=skipped_all,
         llm_call_fn=None,
     )
@@ -121,12 +125,12 @@ def test_interview_llm_loop_guard_overrides_after_2_asks():
-    res = conduct_architect_interview(prompt="", history=hist, skipped=[], llm_call_fn=None)
+    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
     hist = res["history"]
-    for ans in ["5 marla islamabad", "teen manzil", "3 bed 2 bath aur ek study", "koi gari nahi, chhota lawn", "spanish"]:
+    for ans in ["5 marla islamabad", "teen manzil", "3 bed 2 bath aur ek study", "1 closed kitchen", "koi gari nahi, chhota lawn", "spanish"]:
@@ -153,12 +157,12 @@ def test_interview_ek_kanal_das_marla_aadha_kanal_and_no_false_completion():
-    res = conduct_architect_interview(prompt="", history=hist, skipped=[], llm_call_fn=None)
+    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
     hist = res["history"]
-    for ans in ["ek kanal", "bahria town rawalpindi", "double story", "5 bedroom, servant quarter, basement", "2 gari, lawn", "traditional"]:
+    for ans in ["ek kanal", "bahria town rawalpindi", "double story", "5 bedroom, servant quarter, basement", "1 closed kitchen", "2 gari, lawn", "traditional"]:
@@ -187,12 +191,12 @@ def test_interview_correction_cleanup_and_gibberish_skipped():
-    res = conduct_architect_interview(prompt="", history=hist, skipped=[], llm_call_fn=None)
+    res = conduct_architect_interview(prompt="", history=hist, skipped=["family_members", "small_children"], llm_call_fn=None)
     hist = res["history"]
-    for ans in ["10 marla lahore", "2 storey", "actually make it 1 kanal", "5 bedrooms", "2 car porch", "modern"]:
+    for ans in ["10 marla lahore", "2 storey", "actually make it 1 kanal", "5 bedrooms", "1 closed kitchen", "2 car porch", "modern"]:
```

### `tests/test_interview_v3.py::test_skip_stores_labelled_default`
Updated `skipped` from `["parking_and_outdoor", "style"]` to `["kitchen_type", "family_members", "small_children", "parking_and_outdoor", "style"]` and added assertions for `"kitchen_type" in default_ids` and `"Kitchens: 1 (default, skipped)." in r["final_prompt"]`.

---

## Tests & Frontend Build

```powershell
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py; Write-Output "EXIT_CODE=$LASTEXITCODE"
```
```text
...........................................                              [100%]
43 passed, 1 warning in 94.27s (0:01:34)
EXIT_CODE=0
```

Frontend build:
```powershell
npm --prefix frontend-v2 run build
```
```text
✓ 3601 modules transformed.
✓ built in 2.54s
Command exited with code 0.
```

Line endings preserved:
- `generation/brief_interview.py`: CRLF
- `generation/gemini_cad_engine.py`: CRLF
- `tests/test_brief_interview_v2.py`: LF
- `tests/test_interview_v3.py`: LF
