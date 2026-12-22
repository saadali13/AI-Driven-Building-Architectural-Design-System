# Test Fixtures Provenance and Specifications

This directory contains deterministic architectural test fixtures used across the ArchiCraft test suite to prevent runtime reliance on volatile `output/` directories.

## 1. Fixture: `e0f863` (Compliant DHA Lahore 10 Marla House)
- **Source**: Transcript step index `16676` (`.system_generated/steps/16676/output.txt`), which captured the raw generated ArchiScript (`--- ARCHISCRIPT ---`).
- **Generation Method**: Re-computed from `design.archi` via `parse_script` and `analyse_layout(..., bylaw_context=bylaw_ctx)` using canonical DHA Lahore 10 Marla rules ($35'\text{-}0'' \times 65'\text{-}0''$, front setback 10.75 ft, rear setback 5.375 ft).
- **Files & Sizes**:
  - `tests/fixtures/e0f863/design.archi`: 3,492 bytes
  - `tests/fixtures/e0f863/layout_geometry.json`: 120,665 bytes
- **Role Verification**:
  - Ground floor contains: Front Lawn, Car Porch, Drawing Room, TV Lounge, Kitchen, Dirty Kitchen, OTS, Bedroom 1, Bath 1, Bedroom 2, Bath 2, Stair, Rear Lawn.
- **Validity Gate Status**: Passes all five architectural gates (`set()` errors on target codes).

---

## 2. Fixture: `d0e205` (Defect Baseline Suite)
- **Source**: Canonical 3-level defect scenario defined in Part F/G testing suite to rigorously test gate error triggers.
- **Generation Method**: Re-computed from `design.archi` via `parse_script` and `analyse_layout(..., bylaw_context=bylaw_ctx)`.
- **Files & Sizes**:
  - `tests/fixtures/d0e205/design.archi`: 1,581 bytes
  - `tests/fixtures/d0e205/layout_geometry.json`: 87,398 bytes
- **Validity Gate Status**: Fails with the exact target defect codes:
  - `STAIR_MISSING`: Upper floor enclosed space without continuous staircase connection.
  - `BATH_MISSING`: Floor with habitable bedrooms lacking bathroom facilities.
  - `KITCHEN_FLOOR`: Kitchen incorrectly positioned above ground floor.
  - `SETBACK_AS_ROOM`: Enclosed habitable space encroaching into mandatory setback.
  - `REACHABILITY`: Landlocked room lacking direct door connectivity to circulation space.
