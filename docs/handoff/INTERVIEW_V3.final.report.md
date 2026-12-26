# Interview v3 — Final Verification Report

- **Branch:** `feature/interview-v3` (start commit `1a38cb8`)
- **Mode:** Uncommitted working tree changes (no commit, no push)
- **Final `QUESTION_BANK`:** **`59` questions** (**`15` `affects_design`** + **`44` `architect_note`**)

---

## 1. `test_s_series.py::test_s3_*` Verification on Base (`1a38cb8`)

Exact skip reason from `pytest -rs` on `C:\Users\m\archicraft_base_1a38cb8`:
```text
SKIPPED [6] tests\test_s_series.py:165: Live layout fixture C:\Users\m\archicraft_base_1a38cb8\output\web_generated\archi_35x65_traditiona_bc80c8\layout_geometry.json not found
SKIPPED [1] tests\test_s_series.py:204: Live layout fixture C:\Users\m\archicraft_base_1a38cb8\output\web_generated\archi_35x65_traditiona_bc80c8\layout_geometry.json not found
```
After copying `output/web_generated/archi_35x65_traditiona_bc80c8/` into `C:\Users\m\archicraft_base_1a38cb8\output\web_generated\archi_35x65_traditiona_bc80c8/` and re-running those exact 7 tests on base:
```text
7 failed in 4.77s
```
All 7 failures are **100% pre-existing** on `1a38cb8` (not caused by `feature/interview-v3`).

---

## 2. `stair_position` & `corner_plot` Real Geometry Probes (`program_solver.solve`, 10 Marla)

### `stair_position`
```text
[base]   stairs=[(0, 0.0, 28.75, 7.5, 15.5), (1, 0.0, 28.75, 7.5, 15.5)] req_stair_pos=None
[front]  stairs=[(0, 0.0, 28.75, 7.5, 15.5), (1, 0.0, 28.75, 7.5, 15.5)] req_stair_pos=None
[middle] stairs=[(0, 0.0, 28.75, 7.5, 15.5), (1, 0.0, 28.75, 7.5, 15.5)] req_stair_pos=None
[back]   stairs=[(0, 0.0, 28.75, 7.5, 15.5), (1, 0.0, 28.75, 7.5, 15.5)] req_stair_pos=None
```
- **Action:** Moved `stair_position` to **`architect_note`** in `QUESTION_BANK` and removed it from the design paragraph of `build_final_prompt()`.

### `corner_plot`
```text
[regular] site_context: corner=False, corner_road=None, roads=[{front, main, 40.0}]
[regular] measured: front=10.75, rear=5.38, left=0.0, right=5.38, footprint_sqft=1447.9, house_w=29.62, house_d=48.88
[regular] stairs: [(0, 0.0, 28.75, 7.5, 15.5), (1, 0.0, 28.75, 7.5, 15.5)]
[regular] right_windows_count: 4

[corner]  site_context: corner=True, corner_road='right', roads=[{front, main, 40.0}, {right, link, 30.0}]
[corner]  measured: front=11.0, rear=5.38, left=0.0, right=5.38, footprint_sqft=1440.5, house_w=29.62, house_d=48.62
[corner]  stairs: [(0, 0.0, 29.0, 7.5, 15.5), (1, 0.0, 29.0, 7.5, 15.5)]
[corner]  right_windows_count: 4
```
- **Action:** Kept `corner_plot` as **`affects_design`** — real geometric difference verified (`corner=True`, `corner_road='right'`, 2 roads, front setback `10.75→11.0 ft`, `house_d 48.88→48.62 ft`, `footprint 1447.9→1440.5 sq ft`, stair shifted `y=28.75→29.0 ft`).

---

## 3. Final `affects_design` Questions (15 Total) with One-Line Proof

| # | Question ID | One-Line Proof |
|---:|---|---|
| 1 | `plot_size` | Sets `width_ft`, `length_ft`, `marla` in `read_site()` and envelope bounds in `solve()` |
| 2 | `location` | Selects authority bylaws (`CDA`, `LDA`, `DHA`, `RDA`, `Bahria Town`) for setbacks/coverage |
| 3 | `corner_plot` | Real `solve()`: `corner=True`, `corner_road='right'`, 2 roads, front setback `10.75→11.0 ft`, footprint `1447.9→1440.5 sq ft` |
| 4 | `storeys` | Sets `floors` count in `read_site()`, solver, and 3D extrusion |
| 5 | `rooms` | Sets `bedrooms` count in `parse_brief()`, solver, and cost estimate |
| 6 | `kitchen_type` | Real `solve()`: added `L0:dirty_kitchen`, `room_count 42→43` |
| 7 | `parking_and_outdoor` | Sets `cars_stated`/`porch_stated`/`no_porch` and car porch geometry in `parse_brief()`/solver |
| 8 | `separate_entrance` | Sets `stair_location='porch'` in `parse_brief()` for independent upper-floor access |
| 9 | `drawing_dining` | Sets `drawing_stated=True` and adds `'dining'` to `extra_rooms` in `parse_brief()` |
| 10 | `servant_quarter` | Real `solve()`: added `L2:servant_quarter` + `L2:bath`, `room_count 42→47`, `baths 4→5` |
| 11 | `study_room` | Real `solve()`: added `L1:study`, `room_count 42→41`, stair `(0.0,28.8)→(27.5,28.8)` |
| 12 | `prayer_room` | Real `solve()`: added `L1:room`, `room_count 42→40`, stair `(0.0,28.8)→(22.1,28.8)` |
| 13 | `laundry_store` | Real `solve()`: added `L2:room`, `room_count 42→45` |
| 14 | `style` | Drives front elevation recipe selection and 3D facade palette |
| 15 | `finishing_tier` | Real `design_cost.estimate()`: distinct cost outputs for `economy` vs `premium` |

---

## 4. Final Test Results (Exact Summary Line)

```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_interview_v3.py tests/test_brief_interview_v2.py tests/test_program_solver.py
38 passed in 109.81s (0:01:49)
```
