"""
Render 12 Diverse Saved Architectural Plans with the Canonical Drawing Model.
============================================================================
Produces:
1. 12 High-resolution 300 DPI PNG CAD sheets in output/preview/render_v2/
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
    ("04_12x14_micro_1M", "output/archi_12x14_modern_86408/v1/plan.json", 0),
    ("05_20x34_modern_3M", "output/archi_20x34_modern_1/v1/plan.json", 0),
    ("06_25x45_modern_5M", "output/archi_25x45_modern_1/v1/plan.json", 0),
    ("07_25x45_spanish_5M", "output/archi_25x45_spanish_1/v1/plan.json", 0),
    ("08_30x52_modern_7M", "output/archi_30x52_modern_1_5b377c/v1/plan.json", 0),
    ("09_30x55_modern_7M", "output/archi_30x55_modern_1/v1/plan.json", 0),
    ("10_35x65_spanish_10M", "output/archi_35x65_spanish_1_026204/v1/plan.json", 0),
    ("11_50x90_modern_1K", "output/archi_50x90_modern_1/v1/plan.json", 0),
    ("12_50x90_classical_1K", "output/archi_50x90_classical_neoclassical_1/v1/plan.json", 0),
]

OUT_DIR = Path("output/preview/render_v2")
OUT_DIR.mkdir(parents=True, exist_ok=True)

rendered_images = []

print("Rendering 12 diverse plans using canonical DrawingModel...")
for label, rel_path, floor_idx in PLANS:
    full_path = Path(rel_path)
    if not full_path.exists():
        print(f"Skipping {label}: file not found at {full_path}")
        continue

    with open(full_path, "r", encoding="utf-8") as f:
        layout_data = json.load(f)

    # Compile canonical DrawingModel
    dm = DrawingModelGenerator.compile_floor_model(layout_data, floor_idx)

    # Render PNG
    png_path = str(OUT_DIR / f"{label}.png")
    render_drawing_model_to_cad_sheet(dm, png_path, is_furnishing=True)

    # Render DXF, SVG, PDF
    dxf_path = str(OUT_DIR / f"{label}.dxf")
    svg_path = str(OUT_DIR / f"{label}.svg")
    pdf_path = str(OUT_DIR / f"{label}.pdf")
    export_drawing_model_to_dxf(dm, dxf_path)
    export_drawing_model_to_svg(dm, svg_path, is_furnishing=True)
    export_drawing_model_to_pdf(dm, pdf_path, is_furnishing=True)

    print(f"  [OK] {label}: PNG ({os.path.getsize(png_path):,} B), DXF ({os.path.getsize(dxf_path):,} B), PDF ({os.path.getsize(pdf_path):,} B)")
    rendered_images.append((label, png_path))

# Build 3x4 High-Resolution Contact Sheet
print("Building contact sheet...")
fig, axes = plt.subplots(3, 4, figsize=(24, 18), dpi=150)
fig.patch.set_facecolor("#0F172A")

for idx, (label, img_path) in enumerate(rendered_images[:12]):
    r, c = idx // 4, idx % 4
    ax = axes[r, c]
    try:
        im = Image.open(img_path)
        ax.imshow(im)
        ax.set_title(label.replace("_", " ").upper(), color="#F8FAFC", fontsize=11, fontweight="bold", pad=8)
    except Exception as e:
        ax.text(0.5, 0.5, f"Error: {e}", color="red", ha="center")
    ax.axis("off")

plt.suptitle("ARCHICRAFT AI — CANONICAL CAD DRAWING MODEL SUITE (12 SAVED PLANS)",
             fontsize=18, fontweight="bold", color="#F8FAFC", y=0.98)
plt.tight_layout(pad=2.0)
contact_sheet_path = str(OUT_DIR / "contact_sheet.png")
plt.savefig(contact_sheet_path, dpi=150, bbox_inches="tight", facecolor="#0F172A")
plt.close(fig)

print(f"Contact sheet saved to: {contact_sheet_path} ({os.path.getsize(contact_sheet_path):,} B)")
