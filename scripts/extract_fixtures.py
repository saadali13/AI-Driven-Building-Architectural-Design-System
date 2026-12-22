import json
import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from generation.design_script import parse_script
from generation.plan_geometry_engine import analyse_layout
from generation.rag.bylaw_context import get_bylaw_context

bylaw_ctx = get_bylaw_context("DHA_LAHORE", 35.0, 65.0)

# 1. Read e0f863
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

print("=== PARSING e0f863 ===")
parsed_e0f = parse_script(e0f_script, 35.0, 65.0)
geo_e0f = analyse_layout(parsed_e0f, 35.0, 65.0, 10.75, 5.375, 4, 1, bylaw_context=bylaw_ctx)
e0f_errors = [e.get("code") for e in geo_e0f.get("validation", {}).get("errors", [])]
print("e0f863 validation errors:", e0f_errors)
print("e0f863 status:", geo_e0f.get("validation", {}).get("status"))

print("\n=== PARSING d0e205 ===")
parsed_d0e = parse_script(d0e_script, 35.0, 65.0)
geo_d0e = analyse_layout(parsed_d0e, 35.0, 65.0, 10.75, 5.375, 4, 1, bylaw_context=bylaw_ctx)
d0e_errors = [e.get("code") for e in geo_d0e.get("validation", {}).get("errors", [])]
print("d0e205 validation errors:", d0e_errors)
print("d0e205 status:", geo_d0e.get("validation", {}).get("status"))
