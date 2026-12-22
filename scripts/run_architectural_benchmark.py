"""
Reproducible Architectural Geometry Benchmark Runner.
Evaluates the AI Floor Plan Extraction & Reconstruction Agent on verified ground-truth reference plans.
Maintains strict separation between the Development split and the Held-Out Evaluation split.
Reports architectural geometry metrics (Precision, Recall, F1, IoU, Room/Door accuracy)
alongside pixel similarity metrics (SSIM, Edge IoU, MAE, PSNR).
"""

import os
import sys
import json
import csv
import time
import numpy as np

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from cv_agent.pipeline import ExtractionVerificationPipeline

def run_benchmark():
    start_time = time.time()
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    gt_path = os.path.join(base_dir, "dataset", "ground_truth_dataset.json")

    if not os.path.isfile(gt_path):
        raise FileNotFoundError(f"Ground truth dataset not found at {gt_path}")

    with open(gt_path, "r", encoding="utf-8") as f:
        gt_data = json.load(f)

    plans = gt_data.get("plans", [])
    pipeline = ExtractionVerificationPipeline(base_dir=base_dir)

    print(f"\n================================================================================")
    print(f"      ARCHITECTURAL GEOMETRY INDEPENDENT VALIDATION BENCHMARK (v2.0)            ")
    print(f"================================================================================")
    print(f"Total Reference Plans: {len(plans)}")
    print(f"Dev Split Plans:      {sum(1 for p in plans if p.get('split') == 'dev')}")
    print(f"Held-Out Test Plans:  {sum(1 for p in plans if p.get('split') == 'test')}")
    print(f"Source Folders:       {', '.join(gt_data.get('source_folders', []))}\n")

    records = []

    for idx, plan in enumerate(plans, 1):
        rel_path = f"{plan['folder']}/{plan['filename']}".replace("\\", "/")
        split_type = plan.get("split", "dev").upper()
        item = {
            "filename": plan["filename"],
            "folder": plan["folder"],
            "relative_path": rel_path,
            "image_type": plan.get("image_type", "floor_plan") if plan["folder"] != "elevationwithfloorplan" else "elevation_with_floorplan"
        }
        print(f"[{idx:02d}/{len(plans):02d}] Processing [{split_type}] {rel_path}...", end="", flush=True)
        res = pipeline.process_image(item)
        res["split"] = plan.get("split", "dev")
        res["plan_id"] = plan.get("plan_id", f"GT_{idx}")
        res["category_label"] = plan.get("category_label", "Residential")
        records.append(res)
        print(f" Score: {res['quality_score']}/100 | SSIM: {res['ssim']:.3f} | EdgeIoU: {res['edge_iou']:.3f} | Geo-F1: {res.get('geometry_f1', 0.0):.3f} | Verdict: {res['verdict']}")

    # -------------------------------------------------------------
    # Compute Aggregate & Split-Specific Statistics
    # -------------------------------------------------------------
    def compute_stats(recs):
        if not recs:
            return {}
        scores = [r["quality_score"] for r in recs]
        ssims = [r["ssim"] for r in recs]
        edge_ious = [r["edge_iou"] for r in recs]
        maes = [r["pixel_mae"] for r in recs]
        geo_f1s = [r.get("geometry_f1", 0.0) for r in recs]
        geo_precs = [r.get("geometry_precision", 0.0) for r in recs]
        geo_recs = [r.get("geometry_recall", 0.0) for r in recs]
        wall_conts = [r.get("wall_continuity", 0.0) for r in recs]
        wall_precs = [r.get("wall_segment_precision", 0.0) for r in recs]
        wall_recs = [r.get("wall_segment_recall", 0.0) for r in recs]
        wall_f1s = [r.get("wall_segment_f1", 0.0) for r in recs]
        wall_errs = [r.get("wall_centerline_error_px", 0.0) for r in recs]
        door_attaches = [r.get("door_jamb_attachment_ratio", 0.0) for r in recs]
        room_watertights = [r.get("room_watertight_ratio", 1.0) for r in recs]
        room_maes = [r.get("room_count_absolute_error", 0) for r in recs if r.get("room_count_absolute_error") is not None]
        stair_accs = [r.get("staircase_accuracy", 1.0) for r in recs]

        return {
            "count": len(recs),
            "quality_score_mean": round(float(np.mean(scores)), 2),
            "quality_score_std": round(float(np.std(scores)), 2),
            "ssim_mean": round(float(np.mean(ssims)), 4),
            "ssim_std": round(float(np.std(ssims)), 4),
            "edge_iou_mean": round(float(np.mean(edge_ious)), 4),
            "edge_iou_std": round(float(np.std(edge_ious)), 4),
            "pixel_mae_mean": round(float(np.mean(maes)), 2),
            "geometry_f1_mean": round(float(np.mean(geo_f1s)), 4),
            "geometry_precision_mean": round(float(np.mean(geo_precs)), 4),
            "geometry_recall_mean": round(float(np.mean(geo_recs)), 4),
            "wall_continuity_mean": round(float(np.mean(wall_conts)), 4),
            "wall_segment_precision_mean": round(float(np.mean(wall_precs)), 4),
            "wall_segment_recall_mean": round(float(np.mean(wall_recs)), 4),
            "wall_segment_f1_mean": round(float(np.mean(wall_f1s)), 4),
            "wall_centerline_error_px_mean": round(float(np.mean(wall_errs)), 2),
            "door_jamb_attachment_mean": round(float(np.mean(door_attaches)), 4),
            "door_jamb_validity_mean": round(float(np.mean(door_attaches)), 4),
            "room_watertight_ratio_mean": round(float(np.mean(room_watertights)), 4),
            "room_count_mae_mean": round(float(np.mean(room_maes)), 2) if room_maes else 0.0,
            "staircase_accuracy_mean": round(float(np.mean(stair_accs)), 4)
        }

    overall_stats = compute_stats(records)
    dev_records = [r for r in records if r["split"] == "dev"]
    test_records = [r for r in records if r["split"] == "test"]
    dev_stats = compute_stats(dev_records)
    test_stats = compute_stats(test_records)

    # Per-folder breakdown
    folder_stats = {}
    for f in gt_data.get("source_folders", []):
        f_recs = [r for r in records if r["folder"] == f]
        folder_stats[f] = compute_stats(f_recs)

    from cv_agent.geometry_validator import METRIC_DEFINITIONS

    benchmark_summary = {
        "benchmark_name": "Antigravity Architectural Geometry Independent Validation (Phase 3)",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total_runtime_s": round(time.time() - start_time, 2),
        "metric_definitions": METRIC_DEFINITIONS,
        "overall_summary": overall_stats,
        "dev_split_summary": dev_stats,
        "test_heldout_split_summary": test_stats,
        "per_folder_summary": folder_stats,
        "detailed_results": records
    }

    # Save JSON report
    reports_dir = os.path.join(base_dir, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    json_path = os.path.join(reports_dir, "architectural_geometry_benchmark.json")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(benchmark_summary, jf, indent=2)

    # Save CSV report
    csv_path = os.path.join(reports_dir, "architectural_geometry_benchmark.csv")
    csv_fields = [
        "plan_id", "split", "folder", "filename", "category_label", "verdict",
        "quality_score", "ssim", "edge_iou", "pixel_mae",
        "geometry_precision", "geometry_recall", "geometry_f1",
        "wall_continuity", "wall_segment_precision", "wall_segment_recall", "wall_segment_f1",
        "wall_centerline_error_px", "door_jamb_attachment_ratio", "room_watertight_ratio",
        "room_count_absolute_error", "room_adjacency_accuracy", "staircase_accuracy",
        "rooms_detected", "walls_detected", "doors_detected", "windows_detected", "stairs_detected",
        "discrepancies"
    ]
    with open(csv_path, "w", newline="", encoding="utf-8") as cf:
        writer = csv.DictWriter(cf, fieldnames=csv_fields, extrasaction="ignore")
        writer.writeheader()
        for r in records:
            writer.writerow(r)

    print("\n" + "=" * 80)
    print("                      BENCHMARK RESULTS SUMMARY (PHASE 3)                       ")
    print("=" * 80)
    print(f"Overall Plans ({overall_stats['count']}):")
    print(f"  * Quality Score:             {overall_stats['quality_score_mean']} +/- {overall_stats['quality_score_std']} / 100")
    print(f"  * SSIM:                      {overall_stats['ssim_mean']} +/- {overall_stats['ssim_std']}")
    print(f"  * Edge IoU:                  {overall_stats['edge_iou_mean']} +/- {overall_stats['edge_iou_std']}")
    print(f"  * Architectural Geo F1:      {overall_stats['geometry_f1_mean']}")
    print(f"  * Wall Segment Precision:    {overall_stats['wall_segment_precision_mean'] * 100:.1f}%")
    print(f"  * Wall Segment Recall:       {overall_stats['wall_segment_recall_mean'] * 100:.1f}%")
    print(f"  * Wall Segment F1:           {overall_stats['wall_segment_f1_mean']}")
    print(f"  * Wall Centerline Error:     {overall_stats['wall_centerline_error_px_mean']} px")
    print(f"  * Wall Continuity:           {overall_stats['wall_continuity_mean'] * 100:.1f}%")
    print(f"  * Door Jamb Attachment:      {overall_stats['door_jamb_attachment_mean'] * 100:.1f}%")
    print(f"  * Room Watertight Ratio:     {overall_stats['room_watertight_ratio_mean'] * 100:.1f}%")
    print(f"  * Room Count MAE:            {overall_stats['room_count_mae_mean']} rooms")
    print(f"  * Staircase Accuracy:        {overall_stats['staircase_accuracy_mean'] * 100:.1f}%\n")

    print(f"Development Set ({dev_stats['count']} plans):")
    print(f"  * Quality Score: {dev_stats['quality_score_mean']} | Edge IoU: {dev_stats['edge_iou_mean']} | Geo F1: {dev_stats['geometry_f1_mean']}")
    print(f"  * Wall F1: {dev_stats['wall_segment_f1_mean']} | Centerline Error: {dev_stats['wall_centerline_error_px_mean']}px | Door Attachment: {dev_stats['door_jamb_attachment_mean']*100:.1f}%\n")

    print(f"Held-Out Evaluation Set ({test_stats['count']} plans - STRICTLY INDEPENDENT):")
    print(f"  * Quality Score: {test_stats['quality_score_mean']} | Edge IoU: {test_stats['edge_iou_mean']} | Geo F1: {test_stats['geometry_f1_mean']}")
    print(f"  * Wall F1: {test_stats['wall_segment_f1_mean']} | Centerline Error: {test_stats['wall_centerline_error_px_mean']}px | Door Attachment: {test_stats['door_jamb_attachment_mean']*100:.1f}%\n")

    print("Reports written to:")
    print(f"  - {json_path}")
    print(f"  - {csv_path}")
    print("=" * 80 + "\n")

    return benchmark_summary

if __name__ == "__main__":
    run_benchmark()
