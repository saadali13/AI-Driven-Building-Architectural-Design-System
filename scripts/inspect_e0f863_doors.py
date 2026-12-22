import os, sys
sys.path.insert(0, os.path.abspath("."))
import json
from generation.massing_render import build_massing

with open('output/web_generated/archi_35x65_modern_con_e0f863/layout_geometry.json', encoding='utf-8') as f:
    layout = json.load(f)

m = build_massing(layout)
print("=== LEVEL 1 SOLIDS ===")
for s in m['solids']:
    if s.get('level') == 1 or s['z0'] >= 10.0:
        print(f"role={s['role']} | name={s.get('name')} | rect=({s['x0']:.1f}, {s['y0']:.1f}, {s['x1']:.1f}, {s['y1']:.1f}) | z=({s['z0']:.1f}, {s['z1']:.1f}) | open={s['open']}")
