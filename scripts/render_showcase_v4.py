"""
Render Diverse Showcase Architectural Plans with Canonical Drawing Model (V4).
=============================================================================
Excludes Sheet 05 (corrupt rear plot bounds exceeding statutory depth).
Renders 11 verified showcase plans into output/preview/render_v4/:
- High-res 300 DPI PNG CAD sheets
- Layered AutoCAD DXF sheets
- Clean vector SVG sheets
- Vector PDF sheets
- Multi-plan comparison contact sheet (contact_sheet.png)
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

from generation.drawing_model import DrawingModelGenerator
from generation.drawing_renderer import (
    render_drawing_model_to_cad_sheet,
    export_drawing_model_to_dxf,
    export_drawing_model_to_svg,
    export_drawing_model_to_pdf,
)

PLANS = [
    ("01_e0f863_ground_10M", "output/web_generated/archi_35x65_modern_con_e0f863/layout_geometry.json", 0),
    ("02_e0f863_first_10M", "output/web_generated/archi_35x65_modern_con_e0f863/layout_geometry.json", 1),
    ("03_e0f863_rooftop_10M", "output/web_generated/archi_35x65_modern_con_e0f863/layout_geometry.json", 2),
    ("04_30x60_modern_8M", "output/archi_30x60_modern_7925/v1/plan.json", 0),
    ("06_25x45_modern_5M", "output/archi_25x45_modern_1/v1/plan.json", 0),
    ("07_25x45_spanish_5M", "output/archi_25x45_spanish_1/v1/plan.json", 0),
    ("08_30x52_modern_7M", "output/archi_30x52_modern_1_5b377c/v1/plan.json", 0),
    ("09_30x55_modern_7M", "output/archi_30x55_modern_1/v1/plan.json", 0),
    ("10_35x65_spanish_10M", "output/archi_35x65_spanish_1_026204/v1/plan.json", 0),
    ("11_50x90_modern_1K", "output/archi_50x90_modern_1/v1/plan.json", 0),
    ("12_50x90_classical_1K", "output/archi_50x90_classical_neoclassical_1/v1/plan.json", 0),
]

OUT_DIR = Path("output/preview/render_v4")
OUT_DIR.mkdir(parents=True, exist_ok=True)

rendered_images = []

print("Rendering 11 showcase plans using canonical DrawingModel (v4)...")
for label, rel_path, floor_idx in PLANS:
    full_path = Path(rel_path)
    if not full_path.exists():
        print(f"Skipping {label}: file not found at {full_path}")
        continue

    with open(full_path, "r", encoding="utf-8") as f:
        layout_data = json.load(f)

    # Compile canonical DrawingModel
    dm = DrawingModelGenerator.compile_floor_model(layout_data, floor_idx)

    # 1. 300 DPI High-Resolution CAD Sheet PNG
    png_path = OUT_DIR / f"{label}.png"
    render_drawing_model_to_cad_sheet(dm, str(png_path), is_furnishing=True)
    rendered_images.append((label, png_path))

    # 2. AutoCAD Standard Layered DXF
    dxf_path = OUT_DIR / f"{label}.dxf"
    export_drawing_model_to_dxf(dm, str(dxf_path))

    # 3. Clean Vector SVG
    svg_path = OUT_DIR / f"{label}.svg"
    export_drawing_model_to_svg(dm, str(svg_path), is_furnishing=True)

    # 4. Vector PDF
    pdf_path = OUT_DIR / f"{label}.pdf"
    export_drawing_model_to_pdf(dm, str(pdf_path), is_furnishing=True)

    print(f"  ✓ Rendered {label} -> PNG, DXF, SVG, PDF")

# Generate Multi-Plan Comparison Contact Sheet (3 columns x 4 rows)
if rendered_images:
    cols = 3
    rows = (len(rendered_images) + cols - 1) // cols
    cell_w, cell_h = 1000, 1300
    contact = Image.new("RGB", (cols * cell_w, rows * cell_h), (248, 250, 252))

    for idx, (lbl, img_p) in enumerate(rendered_images):
        im = Image.open(img_p)
        im.thumbnail((cell_w - 40, cell_h - 40), Image.Resampling.LANCZOS)
        cx = (idx % cols) * cell_w + (cell_w - im.width) // 2
        cy = (idx // cols) * cell_h + (cell_h - im.height) // 2
        contact.paste(im, (cx, cy))

    contact_path = OUT_DIR / "contact_sheet.png"
    contact.save(str(contact_path), quality=92)
    print(f"\nSaved Multi-Plan Contact Sheet to {contact_path}")
