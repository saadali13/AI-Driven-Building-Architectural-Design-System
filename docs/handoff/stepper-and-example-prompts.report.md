# Task R13b Report — Stepper Fix, Hero 3D Auto-Rotate & Verified Example Prompts

## 0. Stepper Fix on "Decision Needed" ([NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx))
- Fixed `activeStep` and `isDone` when `stage === 'result'` and `designResult.status` is `NEEDS_USER_CHOICE`, `NO_VALID_DESIGN`, or `genError` exists:
  - Step 1 (`Describe`) shows a green tick (`isDone = true`).
  - Step 2 (`Review brief`) is active (`isCurrent = true`, `isDone = false`).
  - Step 3 (`Generate`) is not started (`isCurrent = false`, `isDone = false`).
- Verified in `docs/handoff/r13b/stepper_decision_needed.png`.

## 1. Hero 3D House Auto-Rotate ([LandingPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/LandingPage.tsx), [HeroHouse.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/landing/HeroHouse.tsx))
- Updated `useDeferred3D` in `LandingPage.tsx` to trigger on `requestAnimationFrame` right after first paint instead of waiting for mouse/click/scroll.
- Updated `HeroHouse.tsx`:
  - Auto-rotates at ~0.5 rotations per minute (`(Math.PI * 2) / 120` rad/s) from first render.
  - Supports pointer drag/touch to rotate and pauses auto-rotate during interaction, resuming after 3 seconds idle.
  - Respects `prefers-reduced-motion: reduce` (no auto-rotate, `frameloop="demand"`).
  - Pauses when off-screen (`IntersectionObserver`) or when the browser tab is hidden (`visibilitychange` / `document.hidden`).
- Verified `docs/handoff/r13b/hero_rot_1.png` and `docs/handoff/r13b/hero_rot_2.png` (taken 2.5s apart with zero user interaction, showing the house rotated cleanly without changing layout, camera framing, text, or info card).

## 2. Example Prompts Verified Offline (`ARCHAI_USE_SQLITE=1`, `ARCHAI_LLM_OFF=1`)
Updated `EXAMPLE_CHIPS` in [NewDesignPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/NewDesignPage.tsx) (and `EMPTY_EXAMPLE_PROMPTS` in [HomeownerDashboardPage.tsx](file:///c:/Users/m/OneDrive/Desktop/New%20folder/frontend-v2/src/features/homeowner/HomeownerDashboardPage.tsx)) so every example passes `/api/prompt/improve`, `/api/brief/read`, and `/api/generate` with **0 conflicts/warnings** and **`NEEDS_USER_CHOICE = false`**:

| Example | Prompt | `/api/prompt/improve` conflicts | `/api/brief/read` conflicts | `/api/generate` status |
|---|---|---|---|---|
| **3 Marla** | `3 marla house 20x35, 2 storey, 2 bedrooms, kitchen, lounge, modern style` | 0 | 0 | **PASS** (`archi_20x35_modern_con_7d18aa`) |
| **5 Marla** | `5 marla house 25x45, 2 storey, 1 ground bedroom, 2 first floor bedrooms, kitchen, car porch` | 0 | 0 | **PASS** (`archi_25x45_modern_con_a1a231`) |
| **7 Marla** | `7 marla house 30x55, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch` | 0 | 0 | **PASS** (`archi_30x55_modern_con_54c859`) |
| **10 Marla** | `10 marla house 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch, modern style` | 0 | 0 | **PASS** (`archi_35x65_modern_con_5fb644`) |
| **1 Kanal** | `1 kanal house 50x90, 2 storey, 5 bedrooms with attached baths, drawing room, dining, TV lounge, double kitchen, servant quarter, 3-car porch` | 0 | 0 | **PASS** (`archi_50x90_modern_con_308497`) |
| **Corner plot** | `10 marla corner plot 35x65, 2 storey, dual road access, 4 bedrooms, separate guest drawing room, car porch` | 0 | 0 | **PASS** (`archi_35x65_modern_con_fffd59`) |
| **5 Marla Roman Urdu** *(Dashboard)* | `5 marla ghar 25x45, 2 manzil, 2 kamray, kitchen, lounge, Lahore` | 0 | 0 | **PASS** (`archi_25x45_modern_con_6d8232`) |

*(Previously failing examples replaced: old 5 Marla 3-bed had a Ground Floor Coverage Deficit warning `894.5 vs 843.8 sq ft`; old 10 Marla with dirty kitchen + dining + mumty triggered `NEEDS_USER_CHOICE`.)*

## Four Checks (`frontend-v2/`)
- `npx tsc -b` → **passed** (0 errors)
- `npx vitest run --pool=threads` → **passed** (26 test files, 102 tests passed)
- `npm run build` → **passed** (`✓ built in 3.47s`, built prior to screenshots)
- `npx oxlint src` → **passed** (0 errors, 118 pre-existing warnings)

## Screenshots (`docs/handoff/r13b/`)
- `hero_rot_1.png`, `hero_rot_2.png` — Landing hero auto-rotating 2.5s apart on initial load without interaction (`CONSOLE_ERRORS: []`).
- `stepper_decision_needed.png` — Step 1 checked, Step 2 active, Step 3 pending on `"Decision needed"`.
