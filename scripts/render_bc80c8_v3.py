import json
import os
import shutil
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.recipe_renderer import render_recipe_elevation, render_recipe_3d

GEO_PATH = os.path.join(PROJECT_ROOT, "output", "web_generated", "archi_35x65_traditiona_bc80c8", "layout_geometry.json")
OUT_DIR = os.path.join(PROJECT_ROOT, "output", "preview", "recipes")
ARTIFACT_DIR = r"C:\Users\m\.gemini\antigravity\brain\dab466b2-5e56-41ad-a0fc-9d8f4eaf06c0"
os.makedirs(OUT_DIR, exist_ok=True)

with open(GEO_PATH, "r", encoding="utf-8") as f:
    layout = json.load(f)

# 1. Modern Box Frame Elevation v3
p1 = render_recipe_elevation(layout, "live_bc80c8", "modern_box_frame", OUT_DIR, dpi=220)
v3_elev_mod = os.path.join(OUT_DIR, "live_bc80c8_modern_box_frame_elevation_v3.png")
shutil.copyfile(p1, v3_elev_mod)
shutil.copyfile(v3_elev_mod, os.path.join(ARTIFACT_DIR, "live_bc80c8_modern_box_frame_elevation_v3.png"))
print(f"Generated: {v3_elev_mod} ({os.path.getsize(v3_elev_mod)} bytes)")

# 2. Modern Box Frame 3D v3
p2 = render_recipe_3d(layout, "live_bc80c8", "modern_box_frame", OUT_DIR, dpi=160)
v3_3d_mod = os.path.join(OUT_DIR, "live_bc80c8_modern_box_frame_3d_v3.png")
shutil.copyfile(p2, v3_3d_mod)
shutil.copyfile(v3_3d_mod, os.path.join(ARTIFACT_DIR, "live_bc80c8_modern_box_frame_3d_v3.png"))
print(f"Generated: {v3_3d_mod} ({os.path.getsize(v3_3d_mod)} bytes)")

# 3. Spanish Revival Villa Elevation v3
p3 = render_recipe_elevation(layout, "live_bc80c8", "spanish_revival_villa", OUT_DIR, dpi=220)
v3_elev_sp = os.path.join(OUT_DIR, "live_bc80c8_spanish_revival_villa_elevation_v3.png")
shutil.copyfile(p3, v3_elev_sp)
shutil.copyfile(v3_elev_sp, os.path.join(ARTIFACT_DIR, "live_bc80c8_spanish_revival_villa_elevation_v3.png"))
print(f"Generated: {v3_elev_sp} ({os.path.getsize(v3_elev_sp)} bytes)")

# 4. Spanish Revival Villa 3D v3
p4 = render_recipe_3d(layout, "live_bc80c8", "spanish_revival_villa", OUT_DIR, dpi=160)
v3_3d_sp = os.path.join(OUT_DIR, "live_bc80c8_spanish_revival_villa_3d_v3.png")
shutil.copyfile(p4, v3_3d_sp)
shutil.copyfile(v3_3d_sp, os.path.join(ARTIFACT_DIR, "live_bc80c8_spanish_revival_villa_3d_v3.png"))
print(f"Generated: {v3_3d_sp} ({os.path.getsize(v3_3d_sp)} bytes)")
