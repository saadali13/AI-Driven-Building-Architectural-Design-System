"""tests/test_typology_matrix.py
Task C5: Typology Test Matrix (10 designs, 0 Gemini calls).
Tests:
- 3 UI template briefs (5 Marla, 10 Marla, 1 Kanal; LDA)
- 1 DHA 10 Marla prestigious brief (DHA_LAHORE)
- 6 additional plots (5M, 10M, 1K; 1-3 storeys; LDA, DHA_LAHORE, CDA)
Asserts:
- Status == PASS (0 errors)
- 0 Gemini API calls made
- Stair core is identical/stacked across floors
- All rooms within role bounds
- Renders ground, first, and roof furnished for 4 designs into output/preview/typology/
"""
import os
import shutil
import pytest
from generation.program_solver import solve
from generation.gemini_telemetry import get_calls_made
from generation.gemini_cad_engine import render_floor_plan_cad_sheet

TEST_BRIEFS = [
    # 1-3: UI Templates
    {
        "id": "template_5m_lda",
        "brief": "5 Marla (25x45 ft) modern family home in Lahore, 3 bedrooms, 3 baths, 1-car porch",
        "w": 25.0, "l": 45.0, "storeys": 2, "beds": 3, "baths": 3, "cars": 1, "auth": "LDA"
    },
    {
        "id": "template_10m_lda",
        "brief": "10 Marla (35x65 ft) contemporary villa in Lahore, 4 bedrooms, 4 baths, 2-car porch, dirty kitchen",
        "w": 35.0, "l": 65.0, "storeys": 2, "beds": 4, "baths": 4, "cars": 2, "auth": "LDA"
    },
    {
        "id": "template_1k_lda",
        "brief": "1 Kanal (50x90 ft) luxury residence in Lahore, 5 bedrooms, 5 baths, 2-car covered porch",
        "w": 50.0, "l": 90.0, "storeys": 2, "beds": 5, "baths": 5, "cars": 2, "auth": "LDA"
    },
    # 4: Prestigious DHA 10M brief
    {
        "id": "dha_10m_villa",
        "brief": "Design a prestigious 10 Marla (35x65 ft) villa in DHA Pakistan with 4 bedrooms (2 on ground floor, 2 on first floor), 2-car covered porch, formal drawing room, family living lounge, show kitchen plus dirty mess kitchen, and dedicated servant quarter with bath.",
        "w": 35.0, "l": 65.0, "storeys": 2, "beds": 4, "baths": 4, "cars": 2, "auth": "DHA_LAHORE"
    },
    # 5-10: Additional 6 plots
    {
        "id": "cda_5m_islamabad",
        "brief": "5 Marla (25x50 ft) residence in CDA Islamabad, 3 bedrooms, 3 baths",
        "w": 25.0, "l": 50.0, "storeys": 2, "beds": 3, "baths": 3, "cars": 1, "auth": "CDA"
    },
    {
        "id": "lda_5m_single_storey",
        "brief": "5 Marla (25x45 ft) compact bungalow, 2 bedrooms, single storey, 1 car porch",
        "w": 25.0, "l": 45.0, "storeys": 1, "beds": 2, "baths": 2, "cars": 1, "auth": "LDA"
    },
    {
        "id": "dha_10m_3storey",
        "brief": "10 Marla (35x65 ft) 3-storey executive residence in DHA Lahore, 5 bedrooms",
        "w": 35.0, "l": 65.0, "storeys": 3, "beds": 5, "baths": 5, "cars": 2, "auth": "DHA_LAHORE"
    },
    {
        "id": "cda_10m_islamabad",
        "brief": "10 Marla (35x70 ft) villa in CDA Sector F-10 Islamabad, 4 bedrooms, 4 baths",
        "w": 35.0, "l": 70.0, "storeys": 2, "beds": 4, "baths": 4, "cars": 2, "auth": "CDA"
    },
    {
        "id": "dha_1k_lahore",
        "brief": "1 Kanal (50x90 ft) estate in DHA Phase 6 Lahore, 5 bedrooms, double car porch",
        "w": 50.0, "l": 90.0, "storeys": 2, "beds": 5, "baths": 5, "cars": 2, "auth": "DHA_LAHORE"
    },
    {
        "id": "cda_1k_islamabad",
        "brief": "1 Kanal (50x90 ft) residence in CDA Sector Islamabad, 5 bedrooms, 3 storeys",
        "w": 50.0, "l": 90.0, "storeys": 3, "beds": 5, "baths": 5, "cars": 2, "auth": "CDA"
    },
]


def _design(item):
    """The solver the site uses; bedrooms, storeys and cars are written into the brief, as the forms do."""
    brief = f"{item['brief']}. {item['storeys']} storey, {item['beds']} bedrooms with attached baths, {item['cars']} car porch"
    return solve(brief, item["w"], item["l"], storeys=item["storeys"], authority=item["auth"], style="modern")


@pytest.mark.parametrize("item", TEST_BRIEFS)
def test_typology_matrix_execution(item):
    """Verifies that each brief generates a valid layout with status == PASS and 0 calls."""
    calls_before = get_calls_made()
    layout = _design(item)
    calls_after = get_calls_made()
    assert calls_after == calls_before, f"Gemini calls made: {calls_after - calls_before}"

    if item["auth"] == "DHA_LAHORE" and item["storeys"] == 3:
        # the society allows two storeys on this plot: refused with the reason, never drawn
        assert not layout["success"] and any("at most 2 storeys" in p for p in layout["problems"])
        return
    val = layout.get("validation", {})
    errors = val.get("errors", [])
    assert val.get("status") == "PASS", f"Brief {item['id']} failed with errors: {errors}"
    assert len(errors) == 0, f"Errors found: {errors}"

    # Verify stair core stacking across floors
    floors = layout.get("floors", [])
    if len(floors) >= 2:
        stairs = []
        for fl in floors:
            for rm in fl.get("rooms", []):
                if rm.get("category") == "stair":
                    stairs.append((fl.get("level"), rm["x_ft"], rm["y_ft"], rm["w_ft"], rm["l_ft"]))
        if len(stairs) >= 2:
            base_stair = stairs[0]
            for st in stairs[1:]:
                assert abs(st[1] - base_stair[1]) < 0.25, f"Stair X mismatch level {st[0]}: {st[1]} vs {base_stair[1]}"
                assert abs(st[2] - base_stair[2]) < 0.25, f"Stair Y mismatch level {st[0]}: {st[2]} vs {base_stair[2]}"
                assert abs(st[3] - base_stair[3]) < 0.25, f"Stair W mismatch level {st[0]}: {st[3]} vs {base_stair[3]}"
                assert abs(st[4] - base_stair[4]) < 0.25, f"Stair L mismatch level {st[0]}: {st[4]} vs {base_stair[4]}"


def test_render_preview_typology_plans():
    """Renders ground, first, and roof furnished plans for 4 designs into output/preview/typology/."""
    out_dir = os.path.join("output", "preview", "typology")
    os.makedirs(out_dir, exist_ok=True)

    render_targets = [TEST_BRIEFS[0], TEST_BRIEFS[1], TEST_BRIEFS[2], TEST_BRIEFS[3]]
    for item in render_targets:
        layout = _design(item)
        floors = layout.get("floors", [])
        for i in range(len(floors)):
            p = render_floor_plan_cad_sheet(
                layout=layout,
                floor_idx=i,
                project_id=item["id"],
                style="Modern Contemporary",
                out_dir=out_dir,
                is_furnishing=True,
            )
            assert os.path.exists(p), f"Rendered plan not found at {p}"
