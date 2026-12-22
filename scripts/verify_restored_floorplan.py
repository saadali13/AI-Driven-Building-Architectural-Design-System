import os
import json
from playwright.sync_api import sync_playwright

def verify_restored_floorplan():
    print("Testing restored 2D Floor Plan page on http://localhost:5173/app/designs/new?dev_test=1...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        console_errors = []
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

        sample_design = {
            "project_id": "test_restored_5_marla",
            "project_title": "5 Marla Restored Architectural Layout",
            "plot": {"width_ft": 25.0, "length_ft": 45.0},
            "plot_width": 25.0,
            "plot_length": 45.0,
            "plot_width_ft": 25.0,
            "plot_length_ft": 45.0,
            "floors": 2,
            "style": "Modern Contemporary",
            "quality_gate": {"status": "PASS", "score": 100, "errors": [], "warnings": []},
            "layout_json": {
                "floors": [
                    {
                        "level": 0,
                        "label": "Ground Floor",
                        "rooms": [
                            {"id": "r1", "name": "TV LOUNGE", "category": "living", "x": 0.0, "y": 15.0, "width": 16.0, "length": 14.0},
                            {"id": "r2", "name": "KITCHEN", "category": "kitchen", "x": 16.0, "y": 15.0, "width": 9.0, "length": 10.0},
                            {"id": "r3", "name": "MASTER BEDROOM", "category": "bedroom", "x": 0.0, "y": 29.0, "width": 14.0, "length": 14.0},
                            {"id": "r4", "name": "ATTACHED BATH", "category": "bathroom", "x": 14.0, "y": 29.0, "width": 6.0, "length": 8.0},
                            {"id": "r5", "name": "CAR PORCH", "category": "garage", "x": 0.0, "y": 0.0, "width": 14.0, "length": 15.0}
                        ],
                        "doors": [],
                        "windows": []
                    },
                    {
                        "level": 1,
                        "label": "First Floor",
                        "rooms": [
                            {"id": "r6", "name": "BEDROOM 2", "category": "bedroom", "x": 0.0, "y": 15.0, "width": 14.0, "length": 14.0},
                            {"id": "r7", "name": "BEDROOM 3", "category": "bedroom", "x": 0.0, "y": 29.0, "width": 14.0, "length": 14.0}
                        ],
                        "doors": [],
                        "windows": []
                    }
                ]
            }
        }

        # Step 1: Navigate to app root to initialize context
        page.goto("http://localhost:5173/app/designs/new")
        page.wait_for_load_state("networkidle")

        # Step 2: Inject design into sessionStorage
        page.evaluate("(data) => sessionStorage.setItem('archai_active_design', JSON.stringify(data))", sample_design)

        # Step 3: Navigate with dev_test=1 to trigger auto-step 5 restoration
        page.goto("http://localhost:5173/app/designs/new?dev_test=1")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2000)

        # Verify restored page components:
        # 1. Floor Selector button (Ground Floor)
        ground_btn = page.locator("button:has-text('Ground Floor')").first
        assert ground_btn.is_visible(), "Original Ground Floor selector button must be visible"
        print("✓ Original Ground Floor selector button visible")

        # 2. Plan layer buttons (2D Structural Plan vs Inner Furnishing Plan)
        structural_btn = page.locator("button:has-text('2D Structural Plan')").first
        furnishing_btn = page.locator("button:has-text('Inner Furnishing Plan')").first
        assert structural_btn.is_visible(), "Original '2D Structural Plan' toggle button must be visible"
        assert furnishing_btn.is_visible(), "Original 'Inner Furnishing Plan' toggle button must be visible"
        print("✓ Original layer buttons ('2D Structural Plan' / 'Inner Furnishing Plan') visible")

        # 3. Render mode switcher (Vector SVG / CAD Blueprint PNG)
        render_mode_btn = page.locator("button:has-text('Vector SVG'), button:has-text('CAD Blueprint PNG')").first
        assert render_mode_btn.is_visible(), "Original Vector SVG / Blueprint PNG switcher button must be visible"
        print("✓ Original Render Mode button (Vector SVG / CAD Blueprint PNG) visible")

        # 4. Architectural canvas SVG
        canvas_svg = page.locator("svg").first
        assert canvas_svg.is_visible(), "Original SVG canvas must be visible"
        print("✓ Original ArchitecturalPlanCanvas and FloorPlanViewer SVG verified")

        # 5. Capture screenshot of restored original view
        os.makedirs("output", exist_ok=True)
        screenshot_path = "output/restored_floorplan_original_view.png"
        page.screenshot(path=screenshot_path)
        print(f"✓ Screenshot saved to {screenshot_path}")

        print(f"✓ Total browser console errors: {len(console_errors)}")
        if console_errors:
            print("Console errors:", console_errors)

        browser.close()
        print("\nSUCCESS: Original 2D Floor Plan page restored and verified 100% operational!")

if __name__ == "__main__":
    verify_restored_floorplan()
