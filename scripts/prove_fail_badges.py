import json
import os
import sys
from playwright.sync_api import sync_playwright

def run_playwright_proof():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()

        # CASE A: Feasibility Conflict
        feasibility_design = {
            "success": False,
            "status": "FAIL",
            "passed": False,
            "feasibility_conflict": True,
            "conflicts": [
                {
                    "id": "CONFLICT_BEDROOM_COUNT",
                    "reason": "Bedroom Count Impossible: Brief requests 6 bedrooms which exceeds maximum density (5 bedrooms) for a 25'x45' plot without creating unventilated landlocked rooms.",
                    "alternative": "Reduce bedroom count to maximum compliant capacity (max 5 bedrooms for 25'x45' plot) or add an additional storey."
                },
                {
                    "id": "CONFLICT_DOUBLE_PORCH",
                    "reason": "Double Car Porch Impossible: Brief requests a double car porch (requires min 18.0 ft) on a 25' wide plot with buildable frontage 25.0 ft, leaving inadequate frontage for living access.",
                    "alternative": "Reduce to a single car porch (11.0 ft width) or designate open tandem front setback parking."
                }
            ],
            "options": [
                {
                    "option_id": "opt_reduce_beds",
                    "title": "Reduce Bedroom Count to 5",
                    "description": "Design house with 5 compliant, well-ventilated bedrooms instead of 6.",
                    "trade_off": "Fewer total bedrooms, but each satisfies statutory light and ventilation standards."
                }
            ],
            "plot": {"width_ft": 25.0, "length_ft": 45.0},
            "floors": 2,
            "project_title": "Feasibility Conflict Proof"
        }

        # Navigate with dev_test=1 flag so dev restoration hook is active
        page.goto("http://localhost:5173/app/designs/new?dev_test=1")
        page.wait_for_timeout(1000)

        # Inject into sessionStorage and reload
        page.evaluate("""(design) => {
            sessionStorage.setItem('archai_active_design', JSON.stringify(design));
            window.location.reload();
        }""", feasibility_design)

        page.wait_for_timeout(2000)
        conflict_el = page.locator("text=Physical Feasibility Conflict").first
        has_conflict_ui = conflict_el.is_visible()
        print(f"Case A: Physical Feasibility Conflict UI visible: {has_conflict_ui}")
        
        # Verify forbidden phrases are NOT present
        page_content = page.content()
        assert "0 Architectural Issue(s) Detected" not in page_content, "Found forbidden '0 Architectural Issue(s) Detected'!"
        assert "Change not applied - your design is unchanged" not in page_content, "Found forbidden 'Change not applied'!"
        print("Case A: Verified '0 Architectural Issue(s)' and 'Change not applied' are REMOVED.")

        if has_conflict_ui:
            conflict_text = page.locator(".bg-amber-50").first.inner_text()
            print("=== CASE A NEW DOM DUMP ===")
            print(conflict_text)
            page.screenshot(path="output/case_a_feasibility_conflict.png")
            print("Saved output/case_a_feasibility_conflict.png")

        # CASE B: Quality Gate Failure (Single authority: LDA ONLY)
        quality_fail_design = {
            "success": True,
            "status": "FAIL",
            "passed": False,
            "quality_status": "FAIL",
            "quality_errors": [
                "[LDA Clause 5.2.2(a)(i), p.34] rm_bed_2 (BEDROOM 2) area 72.0 sq ft is below statutory minimum 100 sq ft",
                "[LDA Clause 5.2.2(a)(i), p.34] rm_dw (DRAWING ROOM) narrowest dimension 7.2 ft is below statutory minimum 8.0 ft"
            ],
            "plot": {"width_ft": 25.0, "length_ft": 45.0},
            "floors": 2,
            "project_title": "Quality Gate Failure Proof (LDA Single Authority)",
            "statutory_red_note": {
                "title": "MUNICIPAL BYLAW & PHYSICAL FEASIBILITY NOTICE",
                "authority": "LDA",
                "rules": [
                    {"code": "MIN_ROOM_AREA", "message": "Habitable bedroom area below statutory minimum 100 sq ft"}
                ]
            }
        }

        page.evaluate("""(design) => {
            sessionStorage.setItem('archai_active_design', JSON.stringify(design));
            window.location.reload();
        }""", quality_fail_design)

        page.wait_for_timeout(2000)
        fail_badge = page.locator("span:has-text('FAIL')").first
        has_fail_badge = fail_badge.is_visible()
        print(f"Case B: FAIL badge visible: {has_fail_badge}")
        if has_fail_badge:
            fail_text = page.locator(".bg-rose-50").first.inner_text()
            print("=== CASE B DOM DUMP (LDA ONLY) ===")
            print(fail_text)
            page.screenshot(path="output/case_b_quality_fail_badge.png")
            print("Saved output/case_b_quality_fail_badge.png")

        browser.close()

if __name__ == "__main__":
    run_playwright_proof()
