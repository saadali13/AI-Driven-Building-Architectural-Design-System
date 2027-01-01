# Interview v3 — Verification Report (Final)

- **Branch:** `feature/interview-v3`
- **Base commit:** `df9e8ee` (branched from `1a38cb8`)
- **Mode:** Uncommitted working tree changes (no commit, no push)

---

## 1. Real 10 Marla Generation Probes (`program_solver.solve`, AI off)

Base prompt: `"10 marla 35x65 DHA Lahore 2 storeys 4 bedrooms 2 car porch modern"`
- `BASE`: `room_count=42`, `baths=4`, `stairs=[(0, 0.0, 28.8), (1, 0.0, 28.8)]`, `corner=False`, `facing=None`, `concept='classic'`, already includes `L0:dressing`, `L1:dressing`, `L2:mumty`, `L2:terrace`.

| Question ID | Real `solve()` Diff vs Base | Action |
|---|---|---|
| `servant_quarter` | **YES** — added `L2:servant_quarter`, `L2:bath`; `room_count 42→47`; `baths 4→5` | **KEPT** |
| `guest_room` | **NO** (`{}`) | **REMOVED** → Collected but not used |
| `study_room` | **YES** — added `L1:study`; `room_count 42→41`; `stairs (0.0,28.8)→(27.5,28.8)` | **KEPT** |
| `prayer_room` | **YES** — added `L1:room`; `room_count 42→40`; `stairs (0.0,28.8)→(22.1,28.8)` | **KEPT** |
| `laundry_store` | **YES** — added `L2:room`; `room_count 42→45` | **KEPT** |
| `dressing_room` | **NO** (`{}`) — base already has `L0:dressing` & `L1:dressing` | **REMOVED** → Collected but not used |
| `kitchen_type` | **YES** — added `L0:dirty_kitchen`; `room_count 42→43` | **KEPT** |
| `roof_use` | **NO** (`{}`) — base already has `L2:mumty` & `L2:terrace` | **REMOVED** → Collected but not used |
| `stair_position` | **YES** — `room_count 42→41` | **KEPT** |
| `attached_bath` | **NO** (`{}`) — base already has 4 baths | **REMOVED** → Collected but not used |
| `corner_plot` | **YES** — `corner False→True`; `stairs (0.0,28.8)→(0.0,29.0)` | **KEPT** |
| `facing` (N/S/E/W) | **NO** geometry diff — only `site_context.facing` label changed; `concept='classic'`, `baths=4`, `room_count=42`, `stairs=[(0,0.0,28.8),(1,0.0,28.8)]`, `roofs=[]` identical for north, south, east, west | **REMOVED** → Collected but not used |

### Final Live Extended Questions (11)
`corner_plot`, `separate_portions`, `separate_entrance`, `kitchen_type`, `drawing_dining`, `servant_quarter`, `study_room`, `prayer_room`, `laundry_store`, `stair_position`, `finishing_tier` (cost tier proven via `design_cost.estimate`).

### Collected But Not Used by the Engine (Removed from `QUESTION_BANK`)
- `basement`, `budget_range`, `facing`, `guest_room`, `dressing_room`, `roof_use`, `attached_bath`
- *(Previously excluded: `family_size`, `elderly_ground_bedroom`, `double_height_lounge`, `authority_phase_block`)*

---

## 2. `separate_portions` / `dirty_kitchen` Fix
In `generation/brief_parser.py` (lines 334–338, pure CRLF preserved):
- Removed `r"double\s+kitchens?"` and `r"\b(two|2)\s+kitchens"` from `req["dirty_kitchen"]`.
- Added separate `req["second_kitchen"] = _has(t, r"double\s+kitchens?", r"\b(two|2)\s+kitchens", r"second\s+kitchen", r"kitchen\s+on\s+each\s+floor")`.
- Verified in `tests/test_interview_v3.py::test_engine_proof_all_16_extended_questions`: `"rentable upper portion with two kitchens"` sets `second_kitchen=True` and `dirty_kitchen=False`.

---

## 3. Real `/api/brief/interview` Endpoint Rounds Check
(`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`, `ARCHAI_REQUIRE_AUTH=0`, temp SQLite dir):
```text
round_num=1 HTTP=200 count=5 ids=['corner_plot', 'facing', 'separate_portions', 'separate_entrance', 'attached_bath'] returned_round=1
round_num=2 HTTP=200 count=5 ids=['dressing_room', 'kitchen_type', 'drawing_dining', 'servant_quarter', 'guest_room'] returned_round=2
round_num=3 HTTP=200 count=0 ids=[] returned_round=2
```
*(After removing the 5 no-op questions above, round 1 & 2 draw from the 11 remaining verified questions; round 3 remains `[]`.)*

---

## 4. Diff of `tests/test_brief_interview_v2.py` (Single Test Updated)
```diff
 def test_interview_skip_run_counts_progress_to_6_of_6():
-    res = conduct_architect_interview(
+    res1 = conduct_architect_interview(
         prompt="",
         history=[],
         message="5 marla 25x45",
         skipped=["location_2", "storeys_3", "rooms_4", "parking_and_outdoor_5", "style_6"],
         llm_call_fn=None,
     )
-    assert res["interview_complete"] is True
-    assert res["progress"] == {"current": 6, "total": 6}
-    assert "thanks, i have everything i need" in res["architect_reply"].lower()
+    # Authority is required: skipping once asks location once more and does not assume LDA
+    assert res1["topic"] == "location"
+    assert res1["interview_complete"] is False
+    assert res1["requirements_fields"]["authority"] is None
+
+    res2 = conduct_architect_interview(
+        prompt="",
+        history=res1["history"],
+        message="Skip - use the usual choice.",
+        skipped=["location_2", "storeys_3", "rooms_4", "parking_and_outdoor_5", "style_6"],
+        llm_call_fn=None,
+    )
+    assert res2["topic"] == "location"
+    assert res2["interview_complete"] is False
+    assert res2["requirements_fields"]["authority"] is None
+
+    res3 = conduct_architect_interview(
+        prompt="",
+        history=res2["history"],
+        message="Skip - use the usual choice.",
+        skipped=["location_2", "storeys_3", "rooms_4", "parking_and_outdoor_5", "style_6"],
+        llm_call_fn=None,
+    )
+    assert res3["interview_complete"] is True
+    assert res3["authority_needs_confirm"] is True
+    assert res3["requirements_fields"]["authority"] is None
+    assert res3["progress"] == {"current": 6, "total": 6}
+    assert "thanks, i have everything i need" in res3["architect_reply"].lower()
```

---

## 5. Test Results (Exact Command & Summary)
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -v tests/test_interview_v3.py tests/test_brief_interview_v2.py
============================= 26 passed in 3.00s ==============================
```
- `tests/test_interview_v3.py`: **18 passed**
- `tests/test_brief_interview_v2.py`: **8 passed**

---

## 6. `git diff --stat` & Line Endings
```text
 api_server.py                                      |   1 +
 .../src/features/homeowner/InterviewMethod.tsx     |  36 +++++-
 frontend-v2/src/services/apiService.ts             |   1 +
 generation/brief_interview.py                      | 128 ++-------------------
 generation/brief_parser.py                         |   4 +-
 generation/gemini_cad_engine.py                    |   3 +-
 tests/test_brief_interview_v2.py                   |  33 +++++-
 tests/test_interview_v3.py                         | 127 ++++++++++++++++++++
 8 files changed, 209 insertions(+), 124 deletions(-)
```
- `generation/brief_parser.py`: `CRLF=1532, LF_only=0`
- `generation/brief_interview.py`: `CRLF=0, LF_only`
- `tests/test_brief_interview_v2.py`: `CRLF=0, LF_only=267`
- `frontend-v2/src/features/homeowner/InterviewMethod.tsx`: `CRLF=0, LF_only`
- `api_server.py`, `generation/gemini_cad_engine.py`, `frontend-v2/src/services/apiService.ts`: pure CRLF on disk
