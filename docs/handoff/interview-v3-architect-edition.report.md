# Interview v3 — Architect Edition Report

- **Branch:** `feature/interview-v3` (start commit `1a38cb8`)
- **Mode:** Uncommitted working tree changes (no commit, no push)
- **Totals:** `55` questions in `QUESTION_BANK` (`17` `affects_design` + `38` `architect_note`)

---

## 1. Full Question Table (`generation/brief_interview.py`)

| ID | Stage | Group | Wording | Effect | File:Line |
|---|---:|---|---|---|---|
| `plot_size` | 1 | basics | What is the size of your plot (in Marla, Kanal, or width x depth in feet)? | `affects_design` | `generation/brief_interview.py:81` |
| `location` | 1 | basics | Which city or housing authority is this plot in (plus phase or block if a society)? | `affects_design` | `generation/brief_interview.py:87` |
| `corner_plot` | 1 | basics | Is this a corner plot (two sides facing a road)? | `affects_design` | `generation/brief_interview.py:94` |
| `facing` | 1 | basics | Which direction does the front of the plot face? | `architect_note` | `generation/brief_interview.py:101` |
| `storeys` | 1 | basics | How many floors (storeys) would you like to build? | `affects_design` | `generation/brief_interview.py:107` |
| `rooms` | 1 | basics | How many bedrooms do you want in total (and per floor if more than one floor)? | `affects_design` | `generation/brief_interview.py:114` |
| `kitchen_type` | 1 | basics | How many kitchens and what kitchen layout do you prefer? | `affects_design` | `generation/brief_interview.py:123` |
| `attached_bath` | 1 | basics | Should every bedroom have an attached bathroom? | `architect_note` | `generation/brief_interview.py:130` |
| `parking_and_outdoor` | 2 | intent | What car parking and outdoor spaces would you like? | `affects_design` | `generation/brief_interview.py:138` |
| `separate_portions` | 2 | intent | Should the upper floor be a separate rentable portion or one family home? | `affects_design` | `generation/brief_interview.py:145` |
| `separate_entrance` | 2 | intent | Do you need a separate entrance for the upper floor? | `affects_design` | `generation/brief_interview.py:151` |
| `drawing_dining` | 2 | intent | Should the drawing room and dining area be separate from the TV lounge? | `affects_design` | `generation/brief_interview.py:157` |
| `servant_quarter` | 2 | intent | Do you need a servant quarter with attached bath? | `affects_design` | `generation/brief_interview.py:163` |
| `guest_room` | 2 | intent | Would you like a dedicated guest room on the ground floor? | `architect_note` | `generation/brief_interview.py:169` |
| `study_room` | 2 | intent | Do you need a study or home office? | `affects_design` | `generation/brief_interview.py:175` |
| `prayer_room` | 2 | intent | Would you like a small prayer room? | `affects_design` | `generation/brief_interview.py:181` |
| `laundry_store` | 2 | intent | Do you need a dedicated laundry area or store room? | `affects_design` | `generation/brief_interview.py:187` |
| `stair_position` | 2 | intent | Where would you prefer the staircase? | `affects_design` | `generation/brief_interview.py:193` |
| `road_width` | 3 | site | How wide is the street in front of your plot? | `architect_note` | `generation/brief_interview.py:202` |
| `plot_level` | 3 | site | Is the plot above, level with, or below the road level? | `architect_note` | `generation/brief_interview.py:205` |
| `shared_walls` | 3 | site | Are there existing neighbouring houses with shared boundary walls? | `architect_note` | `generation/brief_interview.py:208` |
| `existing_structure` | 3 | site | Is there an existing structure on the plot that needs demolition? | `architect_note` | `generation/brief_interview.py:211` |
| `irregular_shape` | 3 | site | Is the plot a regular rectangle or an irregular/tapered shape? | `architect_note` | `generation/brief_interview.py:214` |
| `family_members` | 3 | family | How many family members will live in the house (and rough ages)? | `architect_note` | `generation/brief_interview.py:219` |
| `elderly_person` | 3 | family | Will elderly family members need a step-free ground-floor bedroom? | `architect_note` | `generation/brief_interview.py:222` |
| `small_children` | 3 | family | Are there small children who need safe stairs and balcony railings? | `architect_note` | `generation/brief_interview.py:225` |
| `pets` | 3 | family | Do you keep pets that need outdoor space or washable flooring? | `architect_note` | `generation/brief_interview.py:228` |
| `guest_frequency` | 3 | family | How often do guests visit, and should the guest area stay separate? | `architect_note` | `generation/brief_interview.py:231` |
| `heavy_cooking` | 3 | family | Do you do heavy daily cooking that needs extra exhaust ventilation? | `architect_note` | `generation/brief_interview.py:234` |
| `wfh` | 3 | family | Does anyone work from home regularly? | `architect_note` | `generation/brief_interview.py:237` |
| `future_floor` | 3 | family | Do you plan to add another floor in the future? | `architect_note` | `generation/brief_interview.py:240` |
| `kitchen_details` | 3 | rooms_detail | Would you like a breakfast counter or extra kitchen store? | `architect_note` | `generation/brief_interview.py:245` |
| `double_height_lounge` | 3 | rooms_detail | Would you like a double-height TV lounge or lobby? | `architect_note` | `generation/brief_interview.py:248` |
| `balcony` | 3 | rooms_detail | Do you want front or rear balconies on the upper floor? | `architect_note` | `generation/brief_interview.py:251` |
| `mumty` | 3 | rooms_detail | Should the rooftop stair mumty include a small store or wash area? | `architect_note` | `generation/brief_interview.py:254` |
| `gate_position` | 3 | rooms_detail | Where should the main gate be positioned along the front wall? | `architect_note` | `generation/brief_interview.py:257` |
| `lawn_pref` | 3 | rooms_detail | Do you prefer a planted front lawn or paved courtyard? | `architect_note` | `generation/brief_interview.py:260` |
| `morning_sun` | 3 | comfort | Which rooms should receive morning sunlight? | `architect_note` | `generation/brief_interview.py:265` |
| `cross_ventilation` | 3 | comfort | Is cross-ventilation a high priority across bedrooms and lounge? | `architect_note` | `generation/brief_interview.py:268` |
| `courtyard_skylight` | 3 | comfort | Would you like an open courtyard or central skylight for daylight? | `architect_note` | `generation/brief_interview.py:271` |
| `privacy` | 3 | comfort | Do you need extra visual privacy from neighbouring windows or the street? | `architect_note` | `generation/brief_interview.py:274` |
| `underground_tank` | 3 | services | Do you need an underground water tank? | `architect_note` | `generation/brief_interview.py:279` |
| `roof_tank` | 3 | services | What overhead roof water tank capacity do you expect? | `architect_note` | `generation/brief_interview.py:282` |
| `solar_panels` | 3 | services | Do you plan to install solar panels on the roof? | `architect_note` | `generation/brief_interview.py:285` |
| `ups_generator` | 3 | services | Do you need space for a UPS or standby generator? | `architect_note` | `generation/brief_interview.py:288` |
| `sewerage` | 3 | services | Is society sewerage available, or do you need a septic tank? | `architect_note` | `generation/brief_interview.py:291` |
| `lift` | 3 | services | Would you like to reserve a shaft for a home lift? | `architect_note` | `generation/brief_interview.py:294` |
| `facade_materials` | 3 | style_detail | Which exterior cladding materials do you like? | `architect_note` | `generation/brief_interview.py:299` |
| `colour_palette` | 3 | style_detail | What exterior colour palette do you prefer? | `architect_note` | `generation/brief_interview.py:302` |
| `budget_range` | 3 | budget_legal | What is your approximate construction budget (PKR), and is it a hard limit? | `architect_note` | `generation/brief_interview.py:307` |
| `build_phasing` | 3 | budget_legal | Will you build turnkey all at once or grey structure first? | `architect_note` | `generation/brief_interview.py:310` |
| `start_timeline` | 3 | budget_legal | When do you plan to start construction? | `architect_note` | `generation/brief_interview.py:313` |
| `approval_drawings` | 3 | budget_legal | Do you need authority submission/approval drawings? | `architect_note` | `generation/brief_interview.py:316` |
| `style` | 4 | style | Which architectural style do you prefer for the elevation? | `affects_design` | `generation/brief_interview.py:321` |
| `finishing_tier` | 4 | style | What finishing quality tier are you targeting? | `affects_design` | `generation/brief_interview.py:328` |

---

## 2. Exact Pytest Summary & Frontend Build

```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -v tests/test_interview_v3.py tests/test_brief_interview_v2.py
============================= 24 passed in 1.74s ==============================
```
- `tests/test_interview_v3.py`: **16 passed**
- `tests/test_brief_interview_v2.py`: **8 passed** (only `test_interview_skip_run_counts_progress_to_6_of_6` updated as instructed in 0.1)
- `npm --prefix frontend-v2 run build`: **`✓ built in 2.61s`** (zero TypeScript/Vite errors)

---

## 3. Three Sample Conversations & Final Prompts

### 1. Small corner plot
- `intent_tags`: `['corner', 'small_plot']`
```text
2-storey house on a 25.0x45.0 ft plot (Corner plot (front + right road)) in LDA with 3 bedrooms parking: 1-car porch style: Modern Contemporary. Follow LDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- facing: East
- road width: 30 to 40 ft
- privacy: High privacy (screens/frosted glass)
```

### 2. Joint family + rentable portion
- `intent_tags`: `['rent_portion', 'cars']`
```text
2-storey house on a 35.0x65.0 ft plot in DHA Lahore with 5 bedrooms kitchen: 2 kitchens (one per floor) portions: Rentable upper portion entrance: Yes, separate entrance parking: 2-car porch style: Classical Estate. Follow DHA Lahore byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- elderly person: Yes, needed
- family members: 8+ members
```

### 3. 1 kanal house
- `intent_tags`: `['work_from_home', 'servant', 'cars']`
```text
2-storey house on a 50.0x90.0 ft plot in CDA with 5 bedrooms servant quarter: 1 servant quarter study: Yes, small study/office prayer room: Yes, prayer room parking: 2-car porch style: Modern Contemporary finishing: Premium (A-grade). Follow CDA byelaws for setbacks and coverage.

Notes for the architect (not used by the generator):
- solar panels: Yes, reserve roof space
- lift: Reserve shaft for future
```

---

## 4. What Could Not Be Verified in This Sandbox
- **Live browser UI (backend + Vite dev server together):** The Windows sandbox proxy blocks loopback HTTP/browser requests (`Direct IP access is not allowed`), so no mock-up screenshots are presented as the real UI. All UI controls (dark theme Night Studio tokens, `Finish now`, editable final prompt `<textarea>`, separate `Notes for the architect` box, `Round X of 3`, `Skip`, and amber `Authority not set` notice) are implemented in `InterviewMethod.tsx` and verified with `npm --prefix frontend-v2 run build` (`✓ built in 2.61s`).
- **Vitest:** Cannot run inside the Windows sandbox due to `EPERM: open C:\Users\m\package.json`.

---

## 5. Changed Files & Line Endings (verified pure, zero mixed)
- `generation/brief_interview.py`: `CRLF=0, LF_only=1142` (LF preserved)
- `generation/brief_parser.py`: `CRLF=1532, LF_only=0` (CRLF preserved)
- `generation/gemini_cad_engine.py`: `CRLF=4473, LF_only=0` (CRLF preserved)
- `api_server.py`: `CRLF=3830, LF_only=0` (CRLF preserved)
- `frontend-v2/src/services/apiService.ts`: `CRLF=734, LF_only=0` (CRLF preserved)
- `frontend-v2/src/features/homeowner/InterviewMethod.tsx`: `CRLF=0, LF_only=672` (LF preserved)
- `tests/test_brief_interview_v2.py`: `CRLF=0, LF_only=278` (LF preserved)
- `tests/test_interview_v3.py`: `CRLF=0, LF_only=254` (LF preserved)
