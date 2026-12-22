import json
import os
import sys

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.design_script import parse_script
from generation.plan_geometry_engine import analyse_layout
from generation.rag.bylaw_context import get_bylaw_context

bylaw_ctx = get_bylaw_context("DHA_LAHORE", 35.0, 65.0)

# 1. e0f863 script
with open(r"C:\Users\m\.gemini\antigravity\brain\dab466b2-5e56-41ad-a0fc-9d8f4eaf06c0\.system_generated\steps\16676\output.txt", "r", encoding="utf-8", errors="ignore") as f:
    text_e0f = f.read()

pos_archi = text_e0f.find("--- ARCHISCRIPT ---")
e0f_script = text_e0f[pos_archi + len("--- ARCHISCRIPT ---"):].strip()

# 2. d0e205 script
d0e_script = """PLOT 35 x 65
SETBACKS front 10.75 rear 5.375 side 5.375

LEVEL 0 "GROUND FLOOR"
ROWS
  10.75 | FRONT LAWN | lawn
  48.75 COLS
    4.75 | SIDE PASSAGE | open
    25.5 ROWS
      15 | CAR PORCH | car_porch | furniture: car, car
      10 | DRAWING ROOM | drawing | door: LOBBY | furniture: sofa_3, sofa_2, coffee_table
      15 | TV LOUNGE | lounge | door: LOBBY | furniture: sofa_3, tv_console
      8.75 COLS
        12.75 | BEDROOM 1 | bedroom | door: TV LOUNGE | furniture: queen_bed, wardrobe
        12.75 | BEDROOM 2 | bedroom | door: TV LOUNGE | furniture: queen_bed, wardrobe
    4.75 | SIDE PASSAGE | open
  5.5 | REAR LAWN | lawn

LEVEL 1 "FIRST FLOOR"
ROWS
  10.75 | FRONT BALCONY | balcony
  48.75 COLS
    4.75 | SIDE PASSAGE | open
    25.5 ROWS
      15 | UPPER LOUNGE | lounge | door: STAIR | furniture: sofa_3, tv_console
      10 | KITCHEN | kitchen | door: UPPER LOUNGE | furniture: counter, sink, hob, fridge
      5 | DIRTY KITCHEN | dirty_kitchen | door: KITCHEN | furniture: counter, sink
      18.75 COLS
        12.75 | BEDROOM 3 | bedroom | door: UPPER LOUNGE | furniture: queen_bed, wardrobe
        12.75 | BEDROOM 4 | bedroom | door: UPPER LOUNGE | furniture: queen_bed, wardrobe
    4.75 | SIDE PASSAGE | open
  5.5 | REAR OPEN | open

LEVEL 2 "ROOF"
ROWS
  40 | ROOF | open
  15 COLS
    15.25 | STAIR MUMTY | stair | door: ROOF
    14.75 | SERVANT QUARTER | servant | door: STAIR MUMTY | furniture: single_bed
    5 | SERVANT BATH | bath | door: SERVANT QUARTER | furniture: wc, shower
  10 | REAR OPEN | open
"""

# Build geometries
parsed_e0f = parse_script(e0f_script, 35.0, 65.0)
geo_e0f = analyse_layout(parsed_e0f, 35.0, 65.0, 10.75, 5.375, 4, 1, bylaw_context=bylaw_ctx)
geo_e0f.pop("rooms", None)

parsed_d0e = parse_script(d0e_script, 35.0, 65.0)
geo_d0e = analyse_layout(parsed_d0e, 35.0, 65.0, 10.75, 5.375, 4, 1, bylaw_context=bylaw_ctx)
geo_d0e.pop("rooms", None)

# Output paths
fixtures_dir = os.path.join(PROJECT_ROOT, "tests", "fixtures")
e0f_dir = os.path.join(fixtures_dir, "e0f863")
d0e_dir = os.path.join(fixtures_dir, "d0e205")

os.makedirs(e0f_dir, exist_ok=True)
os.makedirs(d0e_dir, exist_ok=True)

with open(os.path.join(e0f_dir, "design.archi"), "w", encoding="utf-8") as f:
    f.write(e0f_script)

with open(os.path.join(e0f_dir, "layout_geometry.json"), "w", encoding="utf-8") as f:
    json.dump(geo_e0f, f, indent=2)

with open(os.path.join(d0e_dir, "design.archi"), "w", encoding="utf-8") as f:
    f.write(d0e_script)

with open(os.path.join(d0e_dir, "layout_geometry.json"), "w", encoding="utf-8") as f:
    json.dump(geo_d0e, f, indent=2)

print("Saved fixtures:")
print("  -", os.path.join(e0f_dir, "layout_geometry.json"))
print("  -", os.path.join(e0f_dir, "design.archi"))
print("  -", os.path.join(d0e_dir, "layout_geometry.json"))
print("  -", os.path.join(d0e_dir, "design.archi"))
