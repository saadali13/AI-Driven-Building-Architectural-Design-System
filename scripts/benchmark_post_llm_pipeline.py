"""
Benchmark runner for Post-LLM Pipeline across 3 saved projects:
1. 10 Marla (e0f863)
2. 5 Marla (04f852)
3. 1 Kanal (a7744e)

Measures wall time, CPU time, memory, file count, MB written to disk,
candidate positions in furniture placement, and SQLite / BM25 access counts.
"""

import os
import sys
import json
import time
import shutil

# Ensure workspace root in sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generation.timing_instrument import (
    activate_timing,
    reset_metrics,
    get_metrics,
    time_stage,
)
from generation.gemini_cad_engine import (
    parse_script,
    _render_design_package,
    render_design_package,
)
from generation.plan_geometry_engine import analyse_layout
from generation.structural_gate import StructuralQualityGate
from generation import massing_render
from api_server import CostEstimator

PROJECTS = [
    {
        "name": "10 Marla (e0f863)",
        "id": "archi_35x65_modern_con_e0f863",
        "w": 35.0,
        "l": 65.0,
        "style": "Modern Contemporary",
        "bedrooms": 4,
        "bathrooms": 4,
    },
    {
        "name": "5 Marla (25x45)",
        "id": "archi_25x45_modern_con_04f852",
        "w": 25.0,
        "l": 45.0,
        "style": "Modern Contemporary",
        "bedrooms": 3,
        "bathrooms": 3,
    },
    {
        "name": "1 Kanal (50x90)",
        "id": "archi_50x90_modern_con_a7744e",
        "w": 50.0,
        "l": 90.0,
        "style": "Modern Contemporary",
        "bedrooms": 5,
        "bathrooms": 5,
    },
]


def run_benchmark():
    results = {}
    bench_dir_root = os.path.join(tempfile.gettempdir(), "archicraft_benchmarks")
    os.makedirs(bench_dir_root, exist_ok=True)

    for pcfg in PROJECTS:
        pid = pcfg["id"]
        pname = pcfg["name"]
        print(f"\n=======================================================")
        print(f"Running benchmark for {pname} [{pid}]")
        print(f"=======================================================")

        src_dir = os.path.join("output", "web_generated", pid)
        script_file = os.path.join(src_dir, "design.archi")
        with open(script_file, "r", encoding="utf-8") as f:
            script_text = f.read()

        out_bench = os.path.join(bench_dir_root, pid)
        if os.path.exists(out_bench):
            shutil.rmtree(out_bench)
        os.makedirs(out_bench, exist_ok=True)

        # Clear timing log if present
        log_file = os.path.join(tempfile.gettempdir(), f"timing_{pid}.jsonl")
        if os.path.exists(log_file):
            os.remove(log_file)

        reset_metrics()
        activate_timing(True, project_id=pid)

        t_start_total = time.perf_counter()

        # 1. Script Parse
        with time_stage("script_parse", pid):
            parsed = parse_script(script_text, pcfg["w"], pcfg["l"])

        # 2. Geometry Analysis (Room coordinates, doors, windows, walls, furniture)
        layout = {
            "project_title": f"{pcfg['w']}x{pcfg['l']} Benchmark",
            "floors": parsed["floors"],
        }
        with time_stage("geometry_analysis", pid):
            geo = analyse_layout(
                layout,
                pcfg["w"],
                pcfg["l"],
                front_sb=parsed["script_setbacks"].get("front", 0.0),
                rear_sb=parsed["script_setbacks"].get("rear", 0.0),
                bedrooms=pcfg["bedrooms"],
                bathrooms=pcfg["bathrooms"],
            )

        # 3. Structural Gate Evaluation
        floor_dict = {}
        for fi, fl in enumerate(geo.get("floors", [])):
            lbl = "roof" if fl.get("roof") else ("ground" if fi == 0 else "first")
            floor_dict[lbl] = fl.get("rooms", [])

        with time_stage("structural_gate_evaluation", pid):
            struct_eval = StructuralQualityGate.evaluate(
                floors=floor_dict,
                plot_w=pcfg["w"],
                plot_d=pcfg["l"],
                bylaw_authority="LDA",
            )

        # 4. Render Design Package (2D Sheets, Rooftop, Composite, 4 Elevations, 3D views)
        pkg = render_design_package(geo, pcfg["style"], project_id=pid, out_root=bench_dir_root)

        # 5. Disk IO Save (save design.archi, layout_geometry.json, layout_ai.json)
        with time_stage("disk_io_save", pid):
            with open(os.path.join(out_bench, "design.archi"), "w", encoding="utf-8") as f_s:
                f_s.write(script_text)
            with open(os.path.join(out_bench, "layout_geometry.json"), "w", encoding="utf-8") as f_geo:
                json.dump(geo, f_geo, indent=2, default=str)
            with open(os.path.join(out_bench, "layout_ai.json"), "w", encoding="utf-8") as f_ai:
                json.dump([{"round": 1, "status": "benchmark_replay"}], f_ai, indent=2)

        # 6. 3D Nodes Generation
        with time_stage("3d_nodes_generation", pid):
            three_d_nodes = massing_render.three_d_nodes(geo)

        # 7. BOQ Calculation
        total_covered = sum(
            round(float(r.get("w_ft", 0)) * float(r.get("l_ft", 0)))
            for fl in geo.get("floors", [])
            for r in fl.get("rooms", [])
            if r.get("type") not in ("outdoor", "ots", "pool")
        )
        with time_stage("boq_calculation", pid):
            boq = CostEstimator.calculate(
                covered_area_sqft=total_covered,
                floors=max(1, len([f for f in geo["floors"] if not f.get("roof")])),
                bedrooms=pcfg["bedrooms"],
                bathrooms=pcfg["bathrooms"],
                budget_tier="balanced",
                currency="PKR",
                city="Lahore",
            )

        # 8. Final Structural Gate
        with time_stage("final_structural_gate", pid):
            final_struct = StructuralQualityGate.evaluate(
                floors=floor_dict,
                plot_w=pcfg["w"],
                plot_d=pcfg["l"],
                bylaw_authority="LDA",
            )

        t_end_total = time.perf_counter()
        total_wall_s = t_end_total - t_start_total

        # Measure files and MB written
        files_written = 0
        bytes_written = 0
        for root, _, files in os.walk(out_bench):
            for file in files:
                fpath = os.path.join(root, file)
                files_written += 1
                bytes_written += os.path.getsize(fpath)
        mb_written = round(bytes_written / (1024.0 * 1024.0), 2)

        metrics = get_metrics()

        # Read timing records
        timing_records = []
        if os.path.exists(log_file):
            with open(log_file, "r", encoding="utf-8") as f_log:
                for line in f_log:
                    if line.strip():
                        timing_records.append(json.loads(line))

        # Consolidate timing records by stage (excluding container 'render_design_package' to avoid double-counting)
        stage_times = {}
        for r in timing_records:
            stg = r["stage"]
            if stg == "render_design_package":
                continue
            stage_times[stg] = stage_times.get(stg, 0.0) + r["wall_ms"]

        post_llm_total_ms = sum(stage_times.values())

        # Sort stages slowest first
        sorted_stages = sorted(stage_times.items(), key=lambda x: x[1], reverse=True)

        results[pname] = {
            "project_id": pid,
            "total_wall_s": round(total_wall_s, 2),
            "post_llm_total_ms": round(post_llm_total_ms, 2),
            "stages": [
                {
                    "stage": s,
                    "wall_ms": round(w, 2),
                    "wall_s": round(w / 1000.0, 3),
                    "pct": round((w / post_llm_total_ms) * 100.0, 1) if post_llm_total_ms > 0 else 0.0,
                }
                for s, w in sorted_stages
            ],
            "files_written": files_written,
            "mb_written": mb_written,
            "candidate_positions_tested": metrics["candidate_positions_tested"],
            "sqlite_loads_disk": metrics["sqlite_loads_disk"],
            "sqlite_loads_memory": metrics["sqlite_loads_memory"],
            "bm25_loads_disk": metrics["bm25_loads_disk"],
            "bm25_loads_memory": metrics["bm25_loads_memory"],
        }

    # Print Report
    print("\n\n=======================================================")
    print("TASK A3 BENCHMARK REPORT - POST-LLM PIPELINE TIMING")
    print("=======================================================\n")
    for pname, res in results.items():
        print(f"### {pname} (Project ID: {res['project_id']})")
        print(f"Total Post-LLM Wall Time: {res['total_wall_s']} s ({res['post_llm_total_ms']} ms)")
        print(f"Files written to disk: {res['files_written']} files ({res['mb_written']} MB)")
        print(f"Furniture placement candidate positions tested: {res['candidate_positions_tested']:,}")
        print(f"SQLite loads: {res['sqlite_loads_disk']} disk / {res['sqlite_loads_memory']} memory")
        print(f"BM25 loads: {res['bm25_loads_disk']} disk / {res['bm25_loads_memory']} memory\n")

        print("| Stage Name | Wall Time (s) | Wall Time (ms) | % of Post-LLM Time |")
        print("| :--- | :--- | :--- | :--- |")
        for s in res["stages"]:
            print(f"| `{s['stage']}` | {s['wall_s']:.3f} s | {s['wall_ms']:.1f} ms | {s['pct']:.1f}% |")
        print("\n" + "-" * 55 + "\n")

    # Save summary JSON
    summary_path = os.path.join("output", "logs", "benchmark_post_llm_summary.json")
    with open(summary_path, "w", encoding="utf-8") as f_sum:
        json.dump(results, f_sum, indent=2)
    print(f"Summary saved to {summary_path}")


if __name__ == "__main__":
    run_benchmark()
