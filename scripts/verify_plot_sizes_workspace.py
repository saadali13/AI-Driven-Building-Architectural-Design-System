import json
from playwright.sync_api import sync_playwright

def test_plot_sizes():
    plot_sizes = [
        {"name": "5 Marla", "w": 25.0, "l": 45.0, "preset": "5_marla"},
        {"name": "7 Marla", "w": 30.0, "l": 52.5, "preset": "7_marla"},
        {"name": "10 Marla", "w": 35.0, "l": 65.0, "preset": "10_marla"},
        {"name": "1 Kanal", "w": 50.0, "l": 90.0, "preset": "1_kanal"},
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 960})
        page = context.new_page()

        for ps in plot_sizes:
            design = {
                "success": True,
                "status": "PASS",
                "passed": True,
                "project_title": f"{ps['name']} Executive Residence",
                "plot": {"width_ft": ps["w"], "length_ft": ps["l"], "front_setback_ft": 5.0 if ps["w"] < 35 else 10.0, "rear_setback_ft": 5.0 if ps["w"] < 35 else 7.0},
                "style": "Modern Contemporary",
                "layout_json": {
                    "plot_width_ft": ps["w"],
                    "plot_length_ft": ps["l"],
                    "front_setback_ft": 5.0 if ps["w"] < 35 else 10.0,
                    "rear_setback_ft": 5.0 if ps["w"] < 35 else 7.0,
                    "side_setback_ft": 0.0 if ps["w"] < 40 else 5.0,
                    "floors": [
                        {
                            "level": 0,
                            "name": "Ground Floor",
                            "rooms": [
                                {"id": "rm_porch", "name": "CAR PORCH", "category": "porch", "x_ft": 0, "y_ft": 0, "w_ft": ps["w"] * 0.45, "l_ft": 15},
                                {"id": "rm_lawn", "name": "FRONT LAWN", "category": "outdoor", "x_ft": ps["w"] * 0.45, "y_ft": 0, "w_ft": ps["w"] * 0.55, "l_ft": 5.0},
                                {"id": "rm_lounge", "name": "MAIN LOUNGE", "category": "lounge", "x_ft": 0, "y_ft": 15, "w_ft": ps["w"] * 0.6, "l_ft": ps["l"] * 0.3},
                                {"id": "rm_bed", "name": "MASTER BEDROOM", "category": "bedroom", "x_ft": ps["w"] * 0.6, "y_ft": 15, "w_ft": ps["w"] * 0.4, "l_ft": ps["l"] * 0.3},
                            ],
                            "doors": [
                                {"id": "D1", "orient": "h", "coord": 15, "s": 5, "e": 8.5, "width": 3.5, "hinge": "s", "into": 1, "kind": "main_double"}
                            ],
                            "windows": [
                                {"id": "W1", "orient": "h", "coord": 5, "s": 12, "e": 17, "width": 5.0, "faces": "FRONT"}
                            ]
                        }
                    ]
                }
            }

            page.goto("http://localhost:5173/app/designs/new?dev_test=1")
            page.wait_for_timeout(500)
            page.evaluate("""(d) => {
                sessionStorage.setItem('archai_active_design', JSON.stringify(d));
                window.location.reload();
            }""", design)
            page.wait_for_timeout(1000)

            # Assert plot dimension string is present
            dim_text = page.locator("text=OVERALL WIDTH").first
            assert dim_text.is_visible(), f"Dimension text not visible for {ps['name']}!"

            # Capture screenshot
            out_file = f"output/workspace_plot_{ps['preset']}.png"
            page.screenshot(path=out_file)
            print(f"[PASS] {ps['name']} ({ps['w']}' x {ps['l']}') rendered cleanly -> {out_file}")

        browser.close()
        print("\n=== ALL PAKISTANI PLOT SIZES VERIFIED SUCCESSFULLY ===")

if __name__ == "__main__":
    test_plot_sizes()
