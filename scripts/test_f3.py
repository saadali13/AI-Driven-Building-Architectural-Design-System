import os, sys
sys.path.insert(0, os.path.abspath('.'))
from generation.rag.hybrid_rag import get_bylaw_context
from generation.plan_geometry_engine import analyse_layout
from generation.design_script import parse_script

bylaw = get_bylaw_context('10 Marla house DHA Lahore', 35, 65, 2)
print('bylaw.min_habitable_room_width_ft:', bylaw.min_habitable_room_width_ft)

script = """PLOT 35 x 65
SETBACKS front 10.75 rear 5.38 side 5.38
LEVEL 0 "GROUND FLOOR"
ROWS
  10.75 | FRONT LAWN | lawn
  15 COLS
    10 | CAR PORCH | car_porch | door: FRONT LAWN
    19.62 | DRAWING ROOM | drawing | door: CAR PORCH
    5.38 | SIDE PASSAGE | open
  20 COLS
    20.87 | TV LOUNGE | lounge | door: DRAWING ROOM
    8.75 | BEDROOM 1 | bedroom | door: TV LOUNGE
    5.38 | SIDE PASSAGE 2 | open
  13.87 | REAR LAWN | lawn
"""
p = parse_script(script, 35, 65)
geo = analyse_layout({'floors': p['floors']}, 35, 65, 10.75, 5.38, 1, 1, side_sb=5.38, bylaw_context=bylaw)
errors = geo['validation']['errors']
warns = geo['validation']['warnings']
all_issues = errors + warns
found = [i for i in all_issues if i['code'] == 'MIN_ROOM_WIDTH']
print('Found MIN_ROOM_WIDTH issues:')
for f in found:
    print(' ', f['message'])
assert len(found) > 0, 'Expected MIN_ROOM_WIDTH for 8.75 ft bedroom under DHA!'
print('\nTEST F3 PASSED!')
