"""
Real End-to-End Generation of 4 Requests with Gemini CAD Engine.
Generates:
1. 5 Marla single storey, Lahore (LDA)
2. 10 Marla, 4 bedrooms, double storey with car porch, Lahore (LDA)
3. 1 Kanal, 5 bedrooms, double storey, Islamabad (CDA)
4. 10 Marla, double storey, DHA Lahore

Verifies:
- 2D sheets (ground, upper/rooftop)
- Front elevation CAD render
- 3D nodes
- BOQ cost estimate with sources
- DXF, SVG, PDF exports
"""

import os
import sys
import json
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from generation.gemini_cad_engine import synthesize_from_prompt, read_brief
from api_server import ArchitecturalExporters, OUTPUT_DIR


PROMPTS = [
    {
        "name": "5_marla_single_storey_lda",
        "prompt": "5 Marla single storey, Lahore (LDA)",
        "expected_auth": "LDA",
        "expected_floors": 1,
    },
    {
        "name": "10_marla_4bed_double_storey_lda",
        "prompt": "10 Marla, 4 bedrooms, double storey with car porch, Lahore (LDA)",
        "expected_auth": "LDA",
        "expected_floors": 2,
    },
    {
        "name": "1_kanal_5bed_double_storey_cda",
        "prompt": "1 Kanal, 5 bedrooms, double storey, Islamabad (CDA)",
        "expected_auth": "CDA",
        "expected_floors": 2,
    },
    {
        "name": "10_marla_double_storey_dha",
        "prompt": "10 Marla, double storey, DHA Lahore",
        "expected_auth": "DHA",
        "expected_floors": 2,
    },
]


def run_single(p_info):
    name = p_info["name"]
    prompt = p_info["prompt"]
    print("\n" + "=" * 70, flush=True)
    print(f"RUNNING: {prompt}", flush=True)
    print("=" * 70, flush=True)

    t0 = time.time()
    # 1. Read Brief
    print("1. Reading brief...", flush=True)
    reading = read_brief(prompt)
    print(f"   Read by: {reading.get('read_by')}, Plot: {reading.get('plot')}, Storeys: {reading.get('storeys')}", flush=True)

    # 2. Synthesize Design
    print("2. Synthesizing design with Gemini CAD Engine...", flush=True)
    design = synthesize_from_prompt(prompt, reading=reading, budget_tier="balanced")
    elapsed = time.time() - t0
    print(f"   Synthesized in {elapsed:.1f}s", flush=True)

    pid = design.get("project_id") or "archi_output"
    print(f"   Project ID: {pid}", flush=True)

    # Check validation
    v = design.get("validation", {})
    status = v.get("status", "UNKNOWN")
    errors = v.get("errors", [])
    warnings = v.get("warnings", [])
    print(f"   Validation Status: {status} (Errors: {len(errors)}, Warnings: {len(warnings)})", flush=True)
    for err in errors[:5]:
        print(f"     [ERROR] {err.get('code')}: {err.get('message')}", flush=True)

    # Check deliverables
    images = design.get("images", {})
    print(f"   Images generated: {list(images.keys())}", flush=True)

    three_d = design.get("three_d_model", {})
    nodes = three_d.get("nodes", [])
    print(f"   3D Nodes count: {len(nodes)}", flush=True)

    boq = design.get("cost_estimate", {})
    grand_total = boq.get("grand_total", 0)
    compliance = boq.get("compliance_sources", [])
    print(f"   BOQ Grand Total: PKR {grand_total:,.0f} | Compliance Sources: {len(compliance)}", flush=True)

    # 3. Generate Exports
    print("3. Generating DXF, SVG, and PDF exports...", flush=True)
    dxf_content = ArchitecturalExporters.generate_dxf(design)
    svg_content = ArchitecturalExporters.generate_svg(design)
    pdf_res = ArchitecturalExporters.generate_pdf(design)

    out_folder = os.path.join(OUTPUT_DIR, "four_requests_test", name)
    os.makedirs(out_folder, exist_ok=True)

    dxf_file = os.path.join(out_folder, f"{name}.dxf")
    with open(dxf_file, "w", encoding="utf-8") as f:
        f.write(dxf_content)

    svg_file = os.path.join(out_folder, f"{name}.svg")
    with open(svg_file, "w", encoding="utf-8") as f:
        f.write(svg_content)

    pdf_file = os.path.join(out_folder, f"{name}.pdf")
    if isinstance(pdf_res, str) and os.path.exists(pdf_res):
        import shutil
        shutil.copy2(pdf_res, pdf_file)
        pdf_size = os.path.getsize(pdf_file)
    elif isinstance(pdf_res, bytes):
        with open(pdf_file, "wb") as f:
            f.write(pdf_res)
        pdf_size = len(pdf_res)
    else:
        with open(pdf_file, "w", encoding="utf-8") as f:
            f.write(str(pdf_res))
        pdf_size = os.path.getsize(pdf_file)

    print(f"   Saved exports in: {out_folder}", flush=True)
    print(f"     DXF: {len(dxf_content)} chars | SVG: {len(svg_content)} chars | PDF: {pdf_size} bytes", flush=True)

    return {
        "name": name,
        "prompt": prompt,
        "elapsed_sec": round(elapsed, 1),
        "status": status,
        "errors": [e.get("code") for e in errors],
        "warnings_count": len(warnings),
        "floors": design.get("floors") if isinstance(design.get("floors"), int) else len(design.get("floors", [])),
        "images_count": len(images),
        "nodes_count": len(nodes),
        "boq_total": grand_total,
        "dxf_size": len(dxf_content),
        "svg_size": len(svg_content),
        "pdf_size": pdf_size,
    }


def main():
    results = []
    for p in PROMPTS:
        try:
            res = run_single(p)
            results.append(res)
        except Exception as e:
            print(f"[FATAL] Failed on {p['prompt']}: {e}", flush=True)
            import traceback
            traceback.print_exc()
            results.append({"name": p["name"], "prompt": p["prompt"], "error": str(e)})

    print("\n" + "=" * 70, flush=True)
    print("SUMMARY OF FOUR REAL GENERATIONS", flush=True)
    print("=" * 70, flush=True)
    for r in results:
        print(json.dumps(r, indent=2), flush=True)


if __name__ == "__main__":
    main()
