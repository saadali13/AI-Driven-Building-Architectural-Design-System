import json
import os
import shutil
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.recipe_renderer import render_recipe_elevation
from generation.massing_render import render_3d_views

GEO_PATH = os.path.join(PROJECT_ROOT, "output", "web_generated", "archi_35x65_traditiona_bc80c8", "layout_geometry.json")
OUT_DIR = os.path.join(PROJECT_ROOT, "output", "preview", "recipes")
os.makedirs(OUT_DIR, exist_ok=True)

with open(GEO_PATH, "r", encoding="utf-8") as f:
    layout = json.load(f)

# 1. Modern Box Frame Elevation
p1 = render_recipe_elevation(layout, "live_bc80c8", "modern_box_frame", OUT_DIR, dpi=220)
v2_elev_mod = os.path.join(OUT_DIR, "live_bc80c8_modern_box_frame_elevation_v2.png")
shutil.copyfile(p1, v2_elev_mod)
print(f"Generated: {v2_elev_mod} ({os.path.getsize(v2_elev_mod)} bytes)")

# 2. Modern Box Frame 3D
views_mod = render_3d_views(layout, "live_bc80c8", "modern", OUT_DIR, dpi=160, sub_style="box_frame")
v2_3d_mod = os.path.join(OUT_DIR, "live_bc80c8_modern_box_frame_3d_v2.png")
shutil.copyfile(views_mod["front_right"], v2_3d_mod)
print(f"Generated: {v2_3d_mod} ({os.path.getsize(v2_3d_mod)} bytes)")

# 3. Spanish Revival Villa Elevation
p3 = render_recipe_elevation(layout, "live_bc80c8", "spanish_revival_villa", OUT_DIR, dpi=220)
v2_elev_sp = os.path.join(OUT_DIR, "live_bc80c8_spanish_revival_villa_elevation_v2.png")
shutil.copyfile(p3, v2_elev_sp)
print(f"Generated: {v2_elev_sp} ({os.path.getsize(v2_elev_sp)} bytes)")

# 4. Spanish Revival Villa 3D
views_sp = render_3d_views(layout, "live_bc80c8", "spanish", OUT_DIR, dpi=160, sub_style="revival_villa")
v2_3d_sp = os.path.join(OUT_DIR, "live_bc80c8_spanish_revival_villa_3d_v2.png")
shutil.copyfile(views_sp["front_right"], v2_3d_sp)
print(f"Generated: {v2_3d_sp} ({os.path.getsize(v2_3d_sp)} bytes)")
