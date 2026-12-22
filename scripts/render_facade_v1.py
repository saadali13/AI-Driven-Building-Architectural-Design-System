import os
import sys
sys.path.insert(0, os.path.abspath("."))
import json
from PIL import Image
import matplotlib.pyplot as plt
import numpy as np

from generation.facade_spec import FacadeSpec
from generation.massing_render import (
    render_front_elevation,
    render_3d_views,
    build_massing,
)

def generate_facade_renders():
    layout_path = "output/web_generated/archi_35x65_modern_con_e0f863/layout_geometry.json"
    with open(layout_path, "r", encoding="utf-8") as f:
        layout = json.load(f)

    out_dir = "output/preview/facade_v1"
    os.makedirs(out_dir, exist_ok=True)

    styles = [
        ("modern_cantilever", "modern", "Modern Contemporary"),
        ("spanish_neoclassical", "spanish", "Spanish Neoclassical"),
        ("brick_timber_sloped", "classical", "Classical / Brick & Timber"),
        ("jaali_courtyard", "minimal", "Minimal / Jaali Courtyard"),
    ]

    for style_id, prefix, display_name in styles:
        spec = FacadeSpec.from_layout(layout, style=style_id, project_id=f"e0f863_{prefix}")

        # 1. Elevation
        elev_path = render_front_elevation(
            layout=layout,
            project_id=f"e0f863_{prefix}",
            style=style_id,
            out_dir=out_dir,
            dpi=180,
        )
        target_elev_path = os.path.join(out_dir, f"{prefix}_elevation.png")
        if os.path.abspath(elev_path) != os.path.abspath(target_elev_path):
            img_el = Image.open(elev_path)
            img_el.save(target_elev_path)
        elev_path = target_elev_path

        # 2. 3D axonometric view
        views = render_3d_views(
            layout=layout,
            project_id=f"e0f863_{prefix}",
            style=style_id,
            out_dir=out_dir,
            dpi=180,
        )
        # Use front-left axonometric view
        src_3d = views.get("front_left") or list(views.values())[0]
        iso_3d_path = os.path.join(out_dir, f"{prefix}_3d.png")
        if os.path.abspath(src_3d) != os.path.abspath(iso_3d_path):
            img3d = Image.open(src_3d)
            img3d.save(iso_3d_path)

        # 3. Side-by-side composite
        im_elev = Image.open(elev_path)
        im_3d = Image.open(iso_3d_path)

        target_h = 1000
        w_elev = int(im_elev.width * (target_h / im_elev.height))
        w_3d = int(im_3d.width * (target_h / im_3d.height))

        im_elev_resized = im_elev.resize((w_elev, target_h), Image.Resampling.LANCZOS)
        im_3d_resized = im_3d.resize((w_3d, target_h), Image.Resampling.LANCZOS)

        total_w = w_elev + w_3d + 20
        composite = Image.new("RGB", (total_w, target_h + 80), color=(255, 255, 255))
        composite.paste(im_elev_resized, (0, 80))
        composite.paste(im_3d_resized, (w_elev + 20, 80))

        # Add title header
        fig, ax = plt.subplots(figsize=(total_w / 100, (target_h + 80) / 100), dpi=100)
        ax.imshow(composite)
        ax.axis("off")
        ax.text(
            total_w / 2, 40,
            f"e0f863 — {display_name.upper()} | 2D FRONT ELEVATION vs 3D AXONOMETRIC MASSING",
            ha="center", va="center", fontsize=16, fontweight="bold", color="#0F172A"
        )
        sbs_path = os.path.join(out_dir, f"{prefix}_side_by_side.png")
        plt.tight_layout(pad=0)
        plt.savefig(sbs_path, dpi=100, bbox_inches="tight")
        plt.close()

        print(f"Generated {prefix}: {elev_path}, {iso_3d_path}, {sbs_path}")

if __name__ == "__main__":
    generate_facade_renders()
