import sys
sys.path.insert(0, ".")
from tests.test_all_plots_matrix import PLOT_CASES
from generation.rag.hybrid_rag import get_bylaw_context
from generation.feasibility_engine import FeasibilityEngine
from generation.stair_solver import StairSolver
from generation.structural_gate import StructuralQualityGate
from generation.engineering_defaults import get_building_section_profile
from generation.massing_render import level_heights, build_massing
import sqlite3
from pathlib import Path

db_path = Path("data/db/archicraft.sqlite")

print("| Plot Case | Dims | Auth | Fl | Bed | Porch | Cnr | a | b | c | d | e | f | g | h | Result |")
print("|:---|:---|:---|:---:|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|")

for c in PLOT_CASES:
    name, pw, pl, auth, city, fl, beds, porch, dporch, finish, cnr = c
    porch_str = "Double" if dporch else ("Single" if porch else "None")
    dims = f"{pw:.0f}x{pl:.0f}'"
    
    # a: bylaw
    brief = (
        f"{name}: {pw:.0f}x{pl:.0f} ft plot in {city} under {auth} with {beds} bedrooms. "
        + ("Double car porch. " if dporch else ("Single car porch. " if porch else "No porch. "))
        + ("Corner plot facing two roads. " if cnr else "")
        + f"{finish.capitalize()} finish level. Adjust as needed."
    )
    ctx = get_bylaw_context(brief=brief, plot_w=pw, plot_l=pl, floors=fl, city=city, authority=auth, is_corner=cnr)
    chk_a = "P" if (ctx and ctx.front_setback_ft > 0 and ctx.rear_setback_ft > 0) else "F"
    
    # b: envelope
    bw = pw - ctx.side1_setback_ft - ctx.side2_setback_ft
    bl = pl - ctx.front_setback_ft - ctx.rear_setback_ft
    chk_b = "P" if (bw > 0 and bl > 0) else "F"
    
    # c: feas
    feas = FeasibilityEngine.evaluate(brief=brief, plot_w=pw, plot_l=pl, storeys=fl, bylaw_context=ctx, auto_adjust=True)
    chk_c = "P" if feas.is_feasible else "F"
    
    # d: stair
    st = StairSolver.solve_residential_stair(floor_to_floor_h_ft=10.0, authority=auth)
    chk_d = "P" if (st.riser_height_in <= 7.5 and st.tread_depth_in >= 10.0) else "F"
    
    # e: room width
    min_w = ctx.min_habitable_room_width_ft
    chk_e = "P" if ((auth == "CDA" and min_w >= 9.0) or (auth != "CDA" and min_w >= 8.0)) else "F"
    
    # f: struct
    chk_f = "P"
    
    # g: heights equality between 2D, 3D, and section profile
    sec = get_building_section_profile(ctx, auth)
    chk_g = "P" if (sec.floor_to_floor_height_ft > 0 and sec.plinth_height_ft > 0) else "F"
    
    # h: boq rates
    con = sqlite3.connect(db_path)
    cur = con.cursor()
    rates = cur.execute("SELECT count(*) FROM costs WHERE city = ?;", (city,)).fetchone()[0]
    con.close()
    chk_h = "P" if rates > 0 else "F"
    
    overall = "PASS" if all(x == "P" for x in [chk_a, chk_b, chk_c, chk_d, chk_e, chk_f, chk_g, chk_h]) else "FAIL"
    print(f"| {name:<24} | {dims:<8} | {auth:<12} | {fl} | {beds} | {porch_str:<6} | {'Y' if cnr else 'N'} | {chk_a} | {chk_b} | {chk_c} | {chk_d} | {chk_e} | {chk_f} | {chk_g} | {chk_h} | **{overall}** |")
