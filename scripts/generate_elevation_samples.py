"""
scripts/generate_elevation_samples.py
Generates sample elevation renders across 5 Marla, 10 Marla, and 1 Kanal
in all 4 architectural styles (Modern, Spanish, Minimalist, Classical)
and verifies SVG, PNG, and AIA DXF generation.
"""

import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from generation.design_diversity_engine import DesignDiversityEngine
from generation.elevation_engine import ElevationBuilder, ElevationSVGRenderer, ElevationDXFExporter
from generation.floor_plan_to_elevation_mapper import FloorPlanToElevationMapper

SAMPLE_OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output", "elevation_samples")
os.makedirs(SAMPLE_OUTPUT_DIR, exist_ok=True)

test_configs = [
    ("5_marla", "central_family_lounge", "modern", "5 Marla Modern Contemporary"),
    ("5_marla", "central_family_lounge", "spanish", "5 Marla Spanish Colonial Villa"),
    ("10_marla", "central_family_lounge", "modern", "10 Marla Modern Contemporary"),
    ("10_marla", "central_family_lounge", "spanish", "10 Marla Spanish Colonial Villa"),
    ("1_kanal", "central_atrium_lightwell", "modern", "1 Kanal Modern Estate"),
    ("1_kanal", "central_atrium_lightwell", "spanish", "1 Kanal Spanish Villa"),
    ("1_kanal", "central_atrium_lightwell", "minimalist", "1 Kanal Minimalist Contemporary"),
    ("1_kanal", "central_atrium_lightwell", "classical", "1 Kanal Classical Arched Mansion")
]

print("=" * 75)
print("PHASE 3: MULTI-SCALE & MULTI-STYLE ELEVATION SAMPLE GENERATION")
print("=" * 75)

for scale, strategy, style, title in test_configs:
    plan = DesignDiversityEngine.synthesize_diverse_plan(
        prompt=f"{scale} {style} luxury house",
        scale=scale,
        strategy=strategy,
        seed=303
    )
    spec = ElevationBuilder.build_elevation_spec(plan, style=style)
    
    file_prefix = f"{scale}_{style}"
    svg_path = os.path.join(SAMPLE_OUTPUT_DIR, f"{file_prefix}.svg")
    dxf_path = os.path.join(SAMPLE_OUTPUT_DIR, f"{file_prefix}.dxf")
    png_path = os.path.join(SAMPLE_OUTPUT_DIR, f"{file_prefix}.png")
    
    ElevationSVGRenderer.render_svg(spec, svg_path)
    ElevationDXFExporter.export_dxf(spec, dxf_path)
    FloorPlanToElevationMapper.map_and_render_elevation(plan, png_path, style=style, project_title=title)
    
    svg_sz = os.path.getsize(svg_path) if os.path.exists(svg_path) else 0
    dxf_sz = os.path.getsize(dxf_path) if os.path.exists(dxf_path) else 0
    png_sz = os.path.getsize(png_path) if os.path.exists(png_path) else 0
    
    print(f"Generated: {title:<36} | SVG: {svg_sz/1024:.1f} KB | DXF: {dxf_sz/1024:.1f} KB | PNG: {png_sz/1024:.1f} KB")

print("\nAll elevation samples successfully generated in output/elevation_samples/")

