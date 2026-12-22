#!/usr/bin/env python3
"""Generate all 42 SVG plan symbols for D7."""
from pathlib import Path

OUT = Path("/home/claude/fyp-dataset/data/d7_symbols/svg")
OUT.mkdir(parents=True, exist_ok=True)

HEADER = '''<?xml version="1.0" encoding="UTF-8"?>
<!-- {name} | FYP Symbol Library | CC0 1.0 | author: Claude Sonnet 4.6 -->
'''

def svg(name, w, h, body, extra_attrs=""):
    vb = f"0 0 {w} {h}"
    return (HEADER.format(name=name) +
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" '
            f'width="{w}mm" height="{h}mm" {extra_attrs}>\n'
            f'{body}\n</svg>\n')

STYLE = '<style>* { stroke: #000; fill: none; stroke-width: 0.5; }</style>\n'

symbols = {}

# ── DOORS ──────────────────────────────────────────────────────────────────────
# Single swing door 900mm — arc sweep showing swing
symbols["door_single_swing_900"] = svg(
    "Single Swing Door 900mm", 100, 100,
    STYLE +
    # Wall gap 2mm each side
    '<line x1="0" y1="50" x2="2" y2="50"/>'
    '<line x1="92" y1="50" x2="100" y2="50"/>'
    # Door leaf (90mm wide × 2mm thick)
    '<rect x="2" y="48" width="90" height="4" fill="#fff"/>'
    # Swing arc from hinge at x=2,y=50 radius=90
    '<path d="M 92 50 A 90 90 0 0 0 2 140" stroke-dasharray="3,2"/>'
)

# Single swing door 800mm
symbols["door_single_swing_800"] = svg(
    "Single Swing Door 800mm", 90, 90,
    STYLE +
    '<line x1="0" y1="45" x2="2" y2="45"/>'
    '<line x1="82" y1="45" x2="90" y2="45"/>'
    '<rect x="2" y="43" width="80" height="4" fill="#fff"/>'
    '<path d="M 82 45 A 80 80 0 0 0 2 125" stroke-dasharray="3,2"/>'
)

# Double swing door 1500mm
symbols["door_double_swing_1500"] = svg(
    "Double Swing Door 1500mm", 155, 80,
    STYLE +
    '<line x1="0" y1="40" x2="2" y2="40"/>'
    '<line x1="153" y1="40" x2="155" y2="40"/>'
    '<rect x="2" y="38" width="75" height="4" fill="#fff"/>'
    '<rect x="78" y="38" width="75" height="4" fill="#fff"/>'
    '<path d="M 77 40 A 75 75 0 0 0 2 115" stroke-dasharray="3,2"/>'
    '<path d="M 78 40 A 75 75 0 0 1 153 115" stroke-dasharray="3,2"/>'
)

# Sliding door 1200mm
symbols["door_sliding_1200"] = svg(
    "Sliding Door 1200mm", 130, 30,
    STYLE +
    # Track lines
    '<line x1="0" y1="12" x2="130" y2="12"/>'
    '<line x1="0" y1="18" x2="130" y2="18"/>'
    # Panel 1 (open position, offset)
    '<rect x="2" y="10" width="60" height="10" fill="#f0f0f0"/>'
    # Dashed panel 2 (closed position)
    '<rect x="62" y="10" width="60" height="10" fill="none" stroke-dasharray="4,2"/>'
    # Arrow showing slide direction
    '<path d="M 125 15 L 115 15 M 118 12 L 115 15 L 118 18" stroke-width="0.4"/>'
)

# Bifold door 900mm
symbols["door_bifold_900"] = svg(
    "Bifold Door 900mm", 100, 60,
    STYLE +
    '<line x1="0" y1="20" x2="2" y2="20"/>'
    '<line x1="92" y1="20" x2="100" y2="20"/>'
    # Two folded panels
    '<polyline points="2,20 47,45 92,20"/>'
    '<line x1="47" y1="20" x2="47" y2="45" stroke-dasharray="2,2"/>'
)

# ── WINDOWS ───────────────────────────────────────────────────────────────────
# Standard window 1200mm
symbols["window_1200"] = svg(
    "Window 1200mm", 130, 20,
    STYLE +
    '<rect x="0" y="4" width="130" height="12"/>'
    '<line x1="0" y1="10" x2="130" y2="10"/>'
)

# Standard window 900mm
symbols["window_900"] = svg(
    "Window 900mm", 100, 20,
    STYLE +
    '<rect x="0" y="4" width="100" height="12"/>'
    '<line x1="0" y1="10" x2="100" y2="10"/>'
)

# Bay window (3-panel)
symbols["window_bay_1500"] = svg(
    "Bay Window 1500mm", 155, 40,
    STYLE +
    '<polyline points="0,8 50,8 77,30 104,8 155,8"/>'
    '<polyline points="0,12 50,12 77,34 104,12 155,12"/>'
)

# Casement window 600mm
symbols["window_casement_600"] = svg(
    "Casement Window 600mm", 65, 20,
    STYLE +
    '<rect x="0" y="4" width="65" height="12"/>'
    '<line x1="0" y1="10" x2="65" y2="10"/>'
    # hinge marks
    '<line x1="2" y1="4" x2="2" y2="16" stroke-width="1.0"/>'
    '<path d="M 2 10 Q 40 4 63 10" stroke-dasharray="2,2"/>'
)

# High window (bathroom, sill at 1500mm)
symbols["window_high_600"] = svg(
    "High Window 600mm", 65, 20,
    STYLE +
    '<rect x="0" y="4" width="65" height="12"/>'
    '<line x1="0" y1="8" x2="65" y2="8"/>'
    '<line x1="0" y1="12" x2="65" y2="12"/>'
    # hatching to indicate high sill
    '<line x1="10" y1="4" x2="10" y2="16" stroke-width="0.3"/>'
    '<line x1="20" y1="4" x2="20" y2="16" stroke-width="0.3"/>'
    '<line x1="30" y1="4" x2="30" y2="16" stroke-width="0.3"/>'
    '<line x1="40" y1="4" x2="40" y2="16" stroke-width="0.3"/>'
    '<line x1="50" y1="4" x2="50" y2="16" stroke-width="0.3"/>'
)

# ── SANITARY ──────────────────────────────────────────────────────────────────
# WC (top view)
symbols["sanitary_wc"] = svg(
    "WC / Toilet Plan View", 40, 70,
    STYLE +
    # cistern
    '<rect x="2" y="2" width="36" height="18" rx="2"/>'
    # pan (tapered trapezoid)
    '<path d="M 2 20 L 2 68 Q 20 72 38 68 L 38 20 Z"/>'
    # seat ellipse
    '<ellipse cx="20" cy="46" rx="16" ry="20"/>'
)

# Basin / wash hand basin
symbols["sanitary_basin"] = svg(
    "Wash Basin Plan View", 55, 45,
    STYLE +
    '<rect x="2" y="2" width="51" height="41" rx="6"/>'
    # inner basin
    '<ellipse cx="27" cy="22" rx="18" ry="14"/>'
    # tap
    '<circle cx="27" cy="6" r="3"/>'
    '<line x1="24" y1="6" x2="22" y2="10"/>'
    '<line x1="30" y1="6" x2="32" y2="10"/>'
)

# Shower tray 900×900
symbols["sanitary_shower_900"] = svg(
    "Shower Tray 900×900", 90, 90,
    STYLE +
    '<rect x="2" y="2" width="86" height="86"/>'
    # diagonal lines
    '<line x1="2" y1="2" x2="88" y2="88" stroke-width="0.3"/>'
    '<line x1="88" y1="2" x2="2" y2="88" stroke-width="0.3"/>'
    # drain
    '<circle cx="45" cy="45" r="5"/>'
    '<circle cx="45" cy="45" r="2" fill="#000"/>'
)

# Bathtub 1500mm
symbols["sanitary_bathtub_1500"] = svg(
    "Bathtub 1500mm Plan View", 155, 75,
    STYLE +
    '<rect x="2" y="2" width="151" height="71" rx="10"/>'
    '<rect x="8" y="8" width="139" height="59" rx="8"/>'
    # drain
    '<circle cx="130" cy="37" r="4"/>'
    '<circle cx="130" cy="37" r="2" fill="#000"/>'
    # tap end
    '<line x1="20" y1="12" x2="20" y2="62" stroke-width="2"/>'
)

# Floor drain
symbols["sanitary_floor_drain"] = svg(
    "Floor Drain Plan View", 20, 20,
    STYLE +
    '<rect x="2" y="2" width="16" height="16"/>'
    '<line x1="2" y1="2" x2="18" y2="18" stroke-width="0.4"/>'
    '<line x1="18" y1="2" x2="2" y2="18" stroke-width="0.4"/>'
    '<circle cx="10" cy="10" r="3"/>'
)

# Squat toilet
symbols["sanitary_squat_wc"] = svg(
    "Squat WC Plan View", 55, 80,
    STYLE +
    '<rect x="2" y="2" width="51" height="76" rx="4"/>'
    '<rect x="8" y="8" width="39" height="64" rx="3"/>'
    # foot pads
    '<rect x="8" y="52" width="12" height="18" rx="2" fill="#ddd"/>'
    '<rect x="35" y="52" width="12" height="18" rx="2" fill="#ddd"/>'
    # drain
    '<circle cx="27" cy="35" r="5"/>'
    '<circle cx="27" cy="35" r="2" fill="#000"/>'
)

# ── KITCHEN ───────────────────────────────────────────────────────────────────
# Single sink (kitchen)
symbols["kitchen_sink_single"] = svg(
    "Kitchen Sink Single Bowl", 60, 55,
    STYLE +
    '<rect x="2" y="2" width="56" height="51"/>'
    '<rect x="6" y="6" width="48" height="43" rx="3"/>'
    '<circle cx="30" cy="27" r="5"/>'
    '<circle cx="30" cy="27" r="2" fill="#000"/>'
    # tap
    '<rect x="25" y="2" width="10" height="6"/>'
)

# Double sink
symbols["kitchen_sink_double"] = svg(
    "Kitchen Sink Double Bowl", 100, 55,
    STYLE +
    '<rect x="2" y="2" width="96" height="51"/>'
    '<rect x="6" y="6" width="40" height="43" rx="3"/>'
    '<rect x="54" y="6" width="40" height="43" rx="3"/>'
    '<circle cx="26" cy="27" r="4"/>'
    '<circle cx="26" cy="27" r="1.5" fill="#000"/>'
    '<circle cx="74" cy="27" r="4"/>'
    '<circle cx="74" cy="27" r="1.5" fill="#000"/>'
    '<rect x="43" y="2" width="14" height="6"/>'
)

# 4-burner cooktop
symbols["kitchen_cooktop_4burner"] = svg(
    "4-Burner Cooktop", 60, 60,
    STYLE +
    '<rect x="2" y="2" width="56" height="56" rx="2"/>'
    '<circle cx="17" cy="17" r="8"/>'
    '<circle cx="17" cy="17" r="3"/>'
    '<circle cx="43" cy="17" r="8"/>'
    '<circle cx="43" cy="17" r="3"/>'
    '<circle cx="17" cy="43" r="8"/>'
    '<circle cx="17" cy="43" r="3"/>'
    '<circle cx="43" cy="43" r="8"/>'
    '<circle cx="43" cy="43" r="3"/>'
)

# ── FURNITURE ─────────────────────────────────────────────────────────────────
# Single bed 900×1900
symbols["furniture_bed_single"] = svg(
    "Single Bed 900×1900mm", 90, 190,
    STYLE +
    '<rect x="2" y="2" width="86" height="186" rx="4"/>'
    # pillow
    '<rect x="8" y="8" width="74" height="35" rx="4" fill="#f5f5f5"/>'
    # headboard
    '<rect x="2" y="2" width="86" height="10" fill="#ddd" rx="4"/>'
)

# Double bed 1400×1900
symbols["furniture_bed_double"] = svg(
    "Double Bed 1400×1900mm", 140, 190,
    STYLE +
    '<rect x="2" y="2" width="136" height="186" rx="4"/>'
    # two pillows
    '<rect x="8" y="8" width="56" height="35" rx="4" fill="#f5f5f5"/>'
    '<rect x="76" y="8" width="56" height="35" rx="4" fill="#f5f5f5"/>'
    # headboard
    '<rect x="2" y="2" width="136" height="10" fill="#ddd" rx="4"/>'
)

# Dining table 1200×800 + 6 chairs
symbols["furniture_dining_1200"] = svg(
    "Dining Table 1200×800mm + 6 Chairs", 160, 160,
    STYLE +
    # table
    '<rect x="30" y="40" width="100" height="80" rx="4" fill="#fafafa"/>'
    # top chairs × 2
    '<rect x="40" y="20" width="34" height="20" rx="4"/>'
    '<rect x="86" y="20" width="34" height="20" rx="4"/>'
    # bottom chairs × 2
    '<rect x="40" y="120" width="34" height="20" rx="4"/>'
    '<rect x="86" y="120" width="34" height="20" rx="4"/>'
    # left chair
    '<rect x="10" y="60" width="20" height="40" rx="4"/>'
    # right chair
    '<rect x="130" y="60" width="20" height="40" rx="4"/>'
)

# Single sofa
symbols["furniture_sofa_2seat"] = svg(
    "2-Seat Sofa 1500×800mm", 150, 80,
    STYLE +
    # body
    '<rect x="2" y="2" width="146" height="76" rx="6" fill="#fafafa"/>'
    # back
    '<rect x="2" y="2" width="146" height="20" rx="4" fill="#e8e8e8"/>'
    # armrests
    '<rect x="2" y="22" width="16" height="56" rx="3" fill="#e0e0e0"/>'
    '<rect x="132" y="22" width="16" height="56" rx="3" fill="#e0e0e0"/>'
    # seat division
    '<line x1="75" y1="22" x2="75" y2="78" stroke-dasharray="2,2"/>'
)

# Wardrobe 1200×600
symbols["furniture_wardrobe_1200"] = svg(
    "Wardrobe / Almirah 1200×600mm", 120, 60,
    STYLE +
    '<rect x="2" y="2" width="116" height="56"/>'
    # shelves
    '<line x1="61" y1="2" x2="61" y2="58"/>'
    # door arcs
    '<path d="M 2 2 A 59 56 0 0 1 61 58" stroke-dasharray="3,2"/>'
    '<path d="M 118 2 A 59 56 0 0 0 61 58" stroke-dasharray="3,2"/>'
)

# Study desk 1200×600
symbols["furniture_desk_1200"] = svg(
    "Study Desk 1200×600mm", 120, 60,
    STYLE +
    '<rect x="2" y="2" width="116" height="56" fill="#fafafa"/>'
    # monitor footprint
    '<rect x="30" y="8" width="60" height="30" fill="#e8e8e8"/>'
    # keyboard
    '<rect x="35" y="42" width="50" height="12" rx="2" fill="#f0f0f0"/>'
)

# ── STAIRS ────────────────────────────────────────────────────────────────────
# U-shaped stair 1200mm wide 10 steps
symbols["stair_u_shape"] = svg(
    "U-Shape Stair 1200mm wide", 130, 160,
    STYLE +
    # outer outline
    '<rect x="2" y="2" width="126" height="156" fill="none"/>'
    # flight 1 (going up on left): steps
    '<line x1="2" y1="2" x2="2" y2="82"/>'
    '<line x1="62" y1="2" x2="62" y2="82"/>'
    + ''.join(f'<line x1="2" y1="{2+i*8}" x2="62" y2="{2+i*8}"/>' for i in range(11)) +
    # landing
    '<rect x="2" y="82" width="126" height="20" fill="#f0f0f0"/>'
    '<text x="30" y="95" font-size="6" stroke="none" fill="#555">LANDING</text>'
    # flight 2 (coming back on right)
    '<line x1="68" y1="102" x2="128" y2="102"/>'
    '<line x1="68" y1="102" x2="68" y2="158"/>'
    '<line x1="128" y1="102" x2="128" y2="158"/>'
    + ''.join(f'<line x1="68" y1="{102+i*8}" x2="128" y2="{102+i*8}"/>' for i in range(8)) +
    # up arrow
    '<path d="M 32 70 L 32 20 M 28 25 L 32 20 L 36 25" stroke-width="0.6"/>'
    '<text x="36" y="48" font-size="6" stroke="none" fill="#555">UP</text>'
)

# Straight stair 1000mm 10 steps
symbols["stair_straight"] = svg(
    "Straight Stair 1000mm wide 10 steps", 110, 200,
    STYLE +
    '<rect x="2" y="2" width="106" height="196"/>'
    + ''.join(f'<line x1="2" y1="{2+i*19}" x2="108" y2="{2+i*19}"/>' for i in range(11)) +
    '<path d="M 55 180 L 55 30 M 50 36 L 55 30 L 60 36" stroke-width="0.6"/>'
    '<text x="60" y="110" font-size="6" stroke="none" fill="#555">UP</text>'
)

# ── ELECTRICAL ────────────────────────────────────────────────────────────────
# Power socket
symbols["elec_socket_2pin"] = svg(
    "2-Pin Power Socket", 20, 20,
    STYLE +
    '<rect x="2" y="2" width="16" height="16" rx="2"/>'
    '<circle cx="10" cy="8" r="2"/>'
    '<circle cx="6" cy="14" r="1.5"/>'
    '<circle cx="14" cy="14" r="1.5"/>'
)

# Light fitting (ceiling)
symbols["elec_light_ceiling"] = svg(
    "Ceiling Light Fitting", 20, 20,
    STYLE +
    '<circle cx="10" cy="10" r="8"/>'
    '<line x1="2" y1="10" x2="18" y2="10" stroke-width="0.3"/>'
    '<line x1="10" y1="2" x2="10" y2="18" stroke-width="0.3"/>'
)

# Switch single
symbols["elec_switch_single"] = svg(
    "Single Light Switch", 15, 15,
    STYLE +
    '<rect x="2" y="2" width="11" height="11" rx="1"/>'
    '<circle cx="7.5" cy="7.5" r="2.5"/>'
)

# DB (distribution board)
symbols["elec_db"] = svg(
    "Distribution Board (DB)", 30, 50,
    STYLE +
    '<rect x="2" y="2" width="26" height="46" rx="2"/>'
    '<rect x="4" y="6" width="22" height="38"/>'
    + ''.join(f'<line x1="4" y1="{10+i*6}" x2="26" y2="{10+i*6}" stroke-width="0.3"/>' for i in range(6)) +
    '<text x="6" y="52" font-size="4" stroke="none" fill="#555">DB</text>'
)

# AC unit (split, indoor head)
symbols["elec_ac_indoor"] = svg(
    "Split AC Indoor Unit", 100, 25,
    STYLE +
    '<rect x="2" y="2" width="96" height="21" rx="4"/>'
    # vanes
    + ''.join(f'<line x1="{10+i*10}" y1="6" x2="{8+i*10}" y2="20" stroke-width="0.4"/>' for i in range(9)) +
    '<text x="30" y="30" font-size="5" stroke="none" fill="#555">INDOOR UNIT</text>'
)

# ── STRUCTURAL ────────────────────────────────────────────────────────────────
# Column 12×12 in
symbols["struct_column_300"] = svg(
    "RCC Column 300×300mm", 30, 30,
    STYLE +
    '<rect x="2" y="2" width="26" height="26" fill="#c0c0c0"/>'
    '<line x1="2" y1="2" x2="28" y2="28" stroke-width="0.5"/>'
    '<line x1="28" y1="2" x2="2" y2="28" stroke-width="0.5"/>'
)

# Column 9×9 in
symbols["struct_column_225"] = svg(
    "RCC Column 225×225mm", 23, 23,
    STYLE +
    '<rect x="2" y="2" width="19" height="19" fill="#c0c0c0"/>'
    '<line x1="2" y1="2" x2="21" y2="21" stroke-width="0.5"/>'
    '<line x1="21" y1="2" x2="2" y2="21" stroke-width="0.5"/>'
)

# Wall section (9-inch)
symbols["struct_wall_9in"] = svg(
    "9-Inch Brick Wall Section", 30, 10,
    STYLE +
    '<rect x="0" y="0" width="30" height="10" fill="#e8c8a0"/>'
    '<line x1="0" y1="5" x2="30" y2="5" stroke-width="0.3"/>'
)

# Wall section (4.5-inch)
symbols["struct_wall_4in"] = svg(
    "4.5-Inch Partition Wall Section", 30, 5,
    STYLE +
    '<rect x="0" y="0" width="30" height="5" fill="#f0d8b0"/>'
)

# ── ANNOTATION ────────────────────────────────────────────────────────────────
# North arrow
symbols["annotation_north"] = svg(
    "North Arrow", 30, 40,
    STYLE +
    '<line x1="15" y1="38" x2="15" y2="2"/>'
    '<polygon points="15,2 10,16 15,12 20,16" fill="#000" stroke="none"/>'
    '<text x="12" y="38" font-size="8" fill="#000" stroke="none" font-weight="bold">N</text>'
)

# Scale bar 1:50 (5m shown)
symbols["annotation_scale_bar"] = svg(
    "Scale Bar 1:50 (5m = 100mm at scale)", 110, 15,
    STYLE +
    # outer rect
    '<rect x="2" y="4" width="100" height="6"/>'
    # divisions every 1m (20mm on paper at 1:50)
    + ''.join(f'<rect x="{2+i*20}" y="4" width="20" height="6" fill="{"#000" if i%2==0 else "#fff"}"/>' for i in range(5)) +
    '<text x="2" y="14" font-size="4" stroke="none" fill="#000">0</text>'
    '<text x="40" y="14" font-size="4" stroke="none" fill="#000">2m</text>'
    '<text x="100" y="14" font-size="4" stroke="none" fill="#000">5m</text>'
)

# Room label box
symbols["annotation_room_label"] = svg(
    "Room Label Template", 50, 20,
    STYLE +
    '<rect x="1" y="1" width="48" height="18" rx="2"/>'
    '<text x="25" y="10" font-size="5" stroke="none" fill="#000" text-anchor="middle">ROOM NAME</text>'
    '<text x="25" y="17" font-size="4" stroke="none" fill="#555" text-anchor="middle">00.00 m²</text>'
)

# Door/window dimension leader
symbols["annotation_leader"] = svg(
    "Dimension Leader Arrow", 60, 20,
    STYLE +
    '<line x1="2" y1="10" x2="50" y2="10"/>'
    '<polygon points="2,10 10,7 10,13" fill="#000" stroke="none"/>'
    '<polygon points="58,10 50,7 50,13" fill="#000" stroke="none"/>'
    '<text x="30" y="8" font-size="5" stroke="none" fill="#000" text-anchor="middle">dim</text>'
)

# ── MISCELLANEOUS ─────────────────────────────────────────────────────────────
# Water tank (plan, roof)
symbols["misc_water_tank"] = svg(
    "Overhead Water Tank (Plan)", 60, 60,
    STYLE +
    '<rect x="4" y="4" width="52" height="52" rx="4"/>'
    '<rect x="8" y="8" width="44" height="44" rx="2" fill="#d0e8ff"/>'
    '<line x1="4" y1="4" x2="56" y2="56" stroke-width="0.3"/>'
    '<line x1="56" y1="4" x2="4" y2="56" stroke-width="0.3"/>'
    '<text x="30" y="34" font-size="5" stroke="none" fill="#000" text-anchor="middle">TANK</text>'
)

# Septic tank
symbols["misc_septic_tank"] = svg(
    "Septic Tank (Plan)", 80, 50,
    STYLE +
    '<rect x="2" y="2" width="76" height="46" rx="4"/>'
    '<line x1="38" y1="2" x2="38" y2="48"/>'
    '<text x="20" y="28" font-size="5" stroke="none" fill="#000" text-anchor="middle">CHAMBER</text>'
    '<text x="58" y="28" font-size="5" stroke="none" fill="#000" text-anchor="middle">CHAMBER</text>'
)

# Generator / UPS
symbols["misc_generator"] = svg(
    "Generator / UPS Room Symbol", 40, 40,
    STYLE +
    '<rect x="2" y="2" width="36" height="36" rx="3"/>'
    '<text x="20" y="24" font-size="8" stroke="none" fill="#000" text-anchor="middle" font-weight="bold">G</text>'
)

# Tree (plan view)
symbols["misc_tree_plan"] = svg(
    "Tree Plan View", 40, 40,
    STYLE +
    '<circle cx="20" cy="20" r="18"/>'
    '<circle cx="20" cy="20" r="12" fill="none" stroke-dasharray="2,2"/>'
    '<circle cx="20" cy="20" r="2" fill="#000"/>'
    '<line x1="20" y1="2" x2="20" y2="20" stroke-width="0.4"/>'
    '<line x1="20" y1="20" x2="38" y2="20" stroke-width="0.4"/>'
    '<line x1="20" y1="20" x2="8" y2="8" stroke-width="0.4"/>'
)

# Car (plan view)
symbols["misc_car_plan"] = svg(
    "Car Plan View", 50, 110,
    STYLE +
    '<rect x="4" y="4" width="42" height="102" rx="8" fill="#f5f5f5"/>'
    # windshield
    '<line x1="8" y1="22" x2="42" y2="22"/>'
    # rear window
    '<line x1="8" y1="88" x2="42" y2="88"/>'
    # wheels
    '<rect x="2" y="12" width="8" height="18" rx="2" fill="#aaa"/>'
    '<rect x="40" y="12" width="8" height="18" rx="2" fill="#aaa"/>'
    '<rect x="2" y="76" width="8" height="18" rx="2" fill="#aaa"/>'
    '<rect x="40" y="76" width="8" height="18" rx="2" fill="#aaa"/>'
)

# Write all SVG files
for fname, content in symbols.items():
    path = OUT / f"{fname}.svg"
    path.write_text(content, encoding="utf-8")

print(f"Written {len(symbols)} SVG files to {OUT}")
for k in sorted(symbols):
    print(f"  {k}.svg")
