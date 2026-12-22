"""
Render 12 Diverse Saved Architectural Plans with the Canonical Drawing Model (V3).
===================================================================================
Produces:
1. 12 High-resolution 300 DPI PNG CAD sheets in output/preview/render_v3/
2. Layered AutoCAD DXF, SVG, and vector PDF sheets.
3. Multi-image comparison contact sheet (contact_sheet.png).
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
    ("05_20x34_modern_3M", "output/archi_20x34_modern_1/v1/plan.json", 0),
    ("06_25x45_modern_5M", "output/archi_25x45_modern_1/v1/plan.json", 0),
    ("07_25x45_spanish_5M", "output/archi_25x45_spanish_1/v1/plan.json", 0),
    ("08_30x52_modern_7M", "output/archi_30x52_modern_1_5b377c/v1/plan.json", 0),
    ("09_30x55_modern_7M", "output/archi_30x55_modern_1/v1/plan.json", 0),
    ("10_35x65_spanish_10M", "output/archi_35x65_spanish_1_026204/v1/plan.json", 0),
    ("11_50x90_modern_1K", "output/archi_50x90_modern_1/v1/plan.json", 0),
    ("12_50x90_classical_1K", "output/archi_50x90_classical_neoclassical_1/v1/plan.json", 0),
]

OUT_DIR = Path("output/preview/render_v3")
OUT_DIR.mkdir(parents=True, exist_ok=True)

rendered_images = []

print("Rendering 12 diverse plans using canonical DrawingModel (v3)...")
for label, rel_path, floor_idx in PLANS:
    full_path = Path(rel_path)
    if not full_path.exists():
        print(f"Skipping {label}: file not found at {full_path}")
        continue

    with open(full_path, "r", encoding="utf-8") as f:
        layout_data = json.load(f)

    # Compile canonical DrawingModel
    dm = DrawingModelGenerator.compile_floor_model(layout_data, floor_idx)

    # Export presentation PNG
    png_path = OUT_DIR / f"{label}.png"
    render_drawing_model_to_cad_sheet(dm, str(png_path), is_furnishing=True)

    # Export vector formats
    svg_path = OUT_DIR / f"{label}.svg"
    dxf_path = OUT_DIR / f"{label}.dxf"
    pdf_path = OUT_DIR / f"{label}.pdf"

    export_drawing_model_to_svg(dm, str(svg_path), is_furnishing=True)
    export_drawing_model_to_dxf(dm, str(dxf_path))
    export_drawing_model_to_pdf(dm, str(pdf_path), is_furnishing=True)

    rendered_images.append((label, png_path))
    print(f" -> Rendered {label} (PNG, SVG, DXF, PDF)")

# Generate Multi-Plan Contact Sheet (4 columns x 3 rows)
print("Composing contact sheet...")
n_rows = 3
n_cols = 4
thumb_w = 600
thumb_h = 800

contact_w = n_cols * thumb_w + (n_cols + 1) * 20
contact_h = n_rows * thumb_h + (n_rows + 1) * 40
contact_im = Image.new("RGB", (contact_w, contact_h), color=(245, 247, 250))

for idx, (label, img_path) in enumerate(rendered_images):
    if idx >= 12:
        break
    row = idx // n_cols
    col = idx % n_cols

    im = Image.open(img_path)
    im.thumbnail((thumb_w - 20, thumb_h - 40), Image.Resampling.LANCZOS)

    # Paste onto white card
    card = Image.new("RGB", (thumb_w, thumb_h), color=(255, 255, 255))
    offset_x = (thumb_w - im.size[0]) // 2
    offset_y = (thumb_h - 30 - im.size[1]) // 2 + 10
    card.paste(im, (offset_x, offset_y))

    paste_x = 20 + col * (thumb_w + 20)
    paste_y = 20 + row * (thumb_h + 40)
    contact_im.paste(card, (paste_x, paste_y))

contact_path = OUT_DIR / "contact_sheet.png"
contact_im.save(contact_path, quality=95)
print(f"Contact sheet saved to: {contact_path}")
