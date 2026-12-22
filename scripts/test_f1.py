import os, sys
sys.path.insert(0, os.path.abspath('.'))
from generation.rag.hybrid_rag import get_bylaw_context

bylaw = get_bylaw_context('10 Marla house DHA Lahore', 35, 65, 2)
print("Authority:", bylaw.authority)
for k in ['front_setback_ft', 'rear_setback_ft', 'side_setback_ft', 'min_kitchen_width_ft', 'min_living_room_dimension_ft']:
    r = bylaw.rules.get(k)
    if r:
        cit = getattr(r, 'citation', None)
        print(f"{k}: val={r.value}, rule_id={getattr(cit, 'rule_id', None)}, cl={getattr(cit, 'clause', None)}, pg={getattr(cit, 'page', None)}, status={getattr(cit, 'status', None)}")
        print("  raw_json:", getattr(r, 'raw_json', None))
    else:
        print(f"{k}: None")
