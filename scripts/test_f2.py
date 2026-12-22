import os, sys, json
sys.path.insert(0, os.path.abspath('.'))
from generation.rag.hybrid_rag import get_bylaw_context
from generation.plan_geometry_engine import clip_to_buildable_envelope

with open('output/web_generated/archi_35x65_modern_con_d0e205/layout_geometry.json', 'r') as f:
    d = json.load(f)

bylaw = get_bylaw_context('10 Marla house DHA Lahore', 35, 65, 2)
rooms = d['floors'][0]['rooms']
rooms_clipped, fixes = clip_to_buildable_envelope(rooms, 35.0, 65.0, 10.75, 5.375, 5.375, 0, bylaw_context=bylaw)
print('Fixes reported for d0e205:')
for fix in fixes:
    print(' ', fix)

sp_rooms = [r for r in rooms_clipped if 'PASSAGE' in r.get('name', '').upper()]
for sp in sp_rooms:
    print(f"Room {sp['id']}: x={sp['x_ft']}, w={sp['w_ft']}")

print("\nTEST F2 COMPLETED!")
