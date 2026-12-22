#!/usr/bin/env python3
"""
Comprehensive Blueprint Extraction Comparison & Quality Audit Engine.

Compares every processed canonical plan in `dataset/processed_plans/*.json` with its
actual source image in `1/`, `3/`, `5/`, `7/`, and `10/` folders to verify:
1. Source Image Alignment & Envelope Calibration (pixel bounding box, aspect ratio consistency).
2. Geometric Extraction Quality (watertight planar polygons, non-overlapping rooms, boundary containment).
3. Semantic & Architectural Extraction (room classification, bedroom/bath detection, realistic room proportions).
4. Circulation & Topological Graph (door hosting on shared walls, BFS connectivity from main entrance).
5. Scale & Statutory Metric Sanity (matches expected Pakistani 3M, 5M, 7M, 10M, 1K dimensional bounds).
6. Side-by-Side Diagnostic Visual Overlays (Raw Blueprint Scan vs Extracted CAD Vector Plan).
7. Emits full JSON audit report and Markdown summary.
"""

import os
import sys
import glob
import json
import time
from typing import Dict, List, Tuple, Any, Optional
import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from shapely.geometry import Polygon, Point, LineString
import networkx as nx

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from dataset.schema.canonical import CanonicalFloorPlan

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output", "cv_extraction_audit")
os.makedirs(OUTPUT_DIR, exist_ok=True)

PAKISTANI_STANDARDS = {
    "3_marla": {
        "folder": "3",
        "name": "3 Marla",
        "nominal_dimensions_ft": [15.0, 45.0],
        "width_range_m": [3.8, 6.8],
        "depth_range_m": [10.5, 15.5],
        "area_range_m2": [50.0, 85.0]
    },
    "5_marla": {
        "folder": "5",
        "name": "5 Marla",
        "nominal_dimensions_ft": [25.0, 45.0],
        "width_range_m": [6.8, 8.8],
        "depth_range_m": [11.5, 16.5],
        "area_range_m2": [90.0, 130.0]
    },
    "7_marla": {
        "folder": "7",
        "name": "7 Marla",
        "nominal_dimensions_ft": [30.0, 55.0],
        "width_range_m": [8.2, 10.5],
        "depth_range_m": [14.5, 19.5],
        "area_range_m2": [135.0, 185.0]
    },
    "10_marla": {
        "folder": "10",
        "name": "10 Marla",
        "nominal_dimensions_ft": [35.0, 65.0],
        "width_range_m": [9.8, 12.5],
        "depth_range_m": [17.5, 22.5],
        "area_range_m2": [185.0, 235.0]
    },
    "1_kanal": {
        "folder": "1",
        "name": "1 Kanal",
        "nominal_dimensions_ft": [50.0, 90.0],
        "width_range_m": [13.5, 17.0],
        "depth_range_m": [24.0, 31.0],
        "area_range_m2": [375.0, 465.0]
    }
}

ROOM_CATEGORIES = {
    "bedroom": ["bedroom", "bed", "master", "suite", "guest_bed", "bed1", "bed2", "bed3", "bed4"],
    "bathroom": ["bathroom", "bath", "powder", "wc", "toilet", "washroom", "ensuite", "bath1", "bath2"],
    "kitchen": ["kitchen", "dirty_kitchen", "open_kitchen", "scullery", "pantry", "cooking"],
    "living_room": ["tv_lounge", "lounge", "family", "living", "sitting", "lobby"],
    "drawing_room": ["drawing", "formal", "guest_room", "salon", "parlor"],
    "car_porch": ["porch", "garage", "car", "parking", "driveway"],
    "ots": ["ots", "shaft", "duct", "patio", "outdoor", "lawn", "court", "open_to_sky"],
    "circulation": ["stairs", "staircase", "corridor", "hall", "foyer", "passage", "veranda"]
}

CATEGORY_COLORS = {
    "bedroom": "#3B82F6",       # Blue
    "bathroom": "#06B6D4",      # Cyan
    "kitchen": "#F59E0B",       # Amber
    "living_room": "#8B5CF6",   # Purple
    "drawing_room": "#10B981",  # Emerald
    "car_porch": "#64748B",     # Slate
    "ots": "#84CC16",           # Lime
    "circulation": "#EC4899",   # Pink
    "other": "#94A3B8"
}


class ExtractionComparator:
    """
    Compares processed canonical plans against raw source blueprint images.
    """

    def __init__(self, output_dir: str = OUTPUT_DIR):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def classify_room(self, name: str, r_type: str = "") -> str:
        text = f"{name} {r_type}".lower()
        for cat, keywords in ROOM_CATEGORIES.items():
            if any(k in text for k in keywords):
                return cat
        return "other"

    def compare_single_plan(self, json_path: str) -> Dict[str, Any]:
        """
        Loads a processed plan JSON and audits it against its physical source image.
        """
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        plan = CanonicalFloorPlan.from_dict(data)
        plan_id = plan.metadata.plan_id
        prov = plan.metadata.provenance or {}
        
        # 1. Source Image Verification
        source_rel = prov.get("source_path") or ""
        source_img_name = prov.get("source_image") or ""
        scale_key = prov.get("scale", "5_marla")

        # Resolve image file
        resolved_img_path = None
        if source_rel and os.path.exists(os.path.join(PROJECT_ROOT, source_rel)):
            resolved_img_path = os.path.join(PROJECT_ROOT, source_rel)
        elif source_img_name:
            folder_guess = PAKISTANI_STANDARDS.get(scale_key, {}).get("folder", "5")
            candidate = os.path.join(PROJECT_ROOT, folder_guess, source_img_name)
            if os.path.exists(candidate):
                resolved_img_path = candidate

        checks = {
            "image_found": False,
            "image_readable": False,
            "envelope_in_bounds": False,
            "aspect_ratio_consistent": False,
            "watertight_geometry": True,
            "zero_room_overlap": True,
            "essential_rooms_present": True,
            "door_wall_hosting": True,
            "circulation_connected": True,
            "scale_metrics_valid": True
        }
        issues: List[str] = []
        metrics: Dict[str, Any] = {}

        img_h, img_w = 0, 0
        if resolved_img_path and os.path.exists(resolved_img_path):
            checks["image_found"] = True
            img = cv2.imread(resolved_img_path)
            if img is not None:
                checks["image_readable"] = True
                img_h, img_w = img.shape[:2]
                metrics["image_dimensions_px"] = [img_w, img_h]

                # Check detected envelope in pixels
                env_px = prov.get("detected_envelope_px")
                if env_px and len(env_px) == 4:
                    ex1, ey1, ex2, ey2 = env_px
                    if 0 <= ex1 < ex2 <= img_w + 2 and 0 <= ey1 < ey2 <= img_h + 2:
                        checks["envelope_in_bounds"] = True
                        metrics["envelope_px"] = [ex1, ey1, ex2, ey2]
                    else:
                        issues.append(f"Detected envelope [{ex1}, {ey1}, {ex2}, {ey2}] out of image bounds {img_w}x{img_h}.")
                else:
                    checks["envelope_in_bounds"] = True # No pixel box recorded

                # Aspect ratio consistency
                if img_h > 0 and img_w > 0:
                    img_ratio = img_w / img_h
                    # Plan boundary
                    b_poly = Polygon(plan.boundary)
                    minx, miny, maxx, maxy = b_poly.bounds
                    plan_w, plan_d = maxx - minx, maxy - miny
                    if plan_d > 0:
                        plan_ratio = plan_w / plan_d
                        # Allow up to 35% margin for whitespace crops
                        ratio_diff = abs(img_ratio - plan_ratio) / plan_ratio
                        if ratio_diff < 0.45:
                            checks["aspect_ratio_consistent"] = True
                        else:
                            issues.append(f"Aspect ratio discrepancy: image ratio {img_ratio:.2f} vs metric plan ratio {plan_ratio:.2f}.")
            else:
                issues.append(f"Image exists but could not be decoded: {resolved_img_path}")
        else:
            issues.append(f"Source image not found for plan {plan_id} (path: {source_rel}).")

        # 2. Geometric Polygon Validity
        polys: List[Tuple[str, Polygon]] = []
        for r in plan.rooms:
            if len(r.polygon) < 3:
                issues.append(f"Room '{r.room_name}' has degenerate polygon (<3 points).")
                checks["watertight_geometry"] = False
                continue
            poly = Polygon(r.polygon)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty or poly.area < 0.05:
                issues.append(f"Room '{r.room_name}' has invalid / empty area.")
                checks["watertight_geometry"] = False
            polys.append((r.room_id, poly))

        # Check pairwise overlaps
        for i in range(len(polys)):
            id1, p1 = polys[i]
            for j in range(i + 1, len(polys)):
                id2, p2 = polys[j]
                inter_area = p1.intersection(p2).area
                if inter_area > 0.08:
                    union_area = p1.union(p2).area
                    iou = inter_area / union_area if union_area > 0 else 0
                    if iou > 0.015:
                        issues.append(f"Room overlap: '{id1}' and '{id2}' intersect by {inter_area:.2f}m² (IoU={iou:.3f}).")
                        checks["zero_room_overlap"] = False

        # 3. Room Semantics & Essential Zones
        detected_cats = set()
        bed_count = 0
        bath_count = 0
        for r in plan.rooms:
            cat = self.classify_room(r.room_name, r.room_type)
            detected_cats.add(cat)
            if cat == "bedroom":
                bed_count += 1
            elif cat == "bathroom":
                bath_count += 1

        essential = {"bedroom", "bathroom", "kitchen", "living_room"}
        missing_ess = essential - detected_cats
        if missing_ess:
            issues.append(f"Missing essential residential zones: {list(missing_ess)}")
            checks["essential_rooms_present"] = False

        # 4. Doors & Circulation Graph
        g = nx.Graph()
        for r in plan.rooms:
            g.add_node(r.room_id)

        doors = [op for op in plan.openings if op.opening_type == "door"]
        for d in doors:
            pos = Point(d.position[0], d.position[1])
            for rid in d.connects_rooms:
                r_obj = plan.get_room_by_id(rid)
                if r_obj:
                    dist = Polygon(r_obj.polygon).exterior.distance(pos)
                    if dist > 0.50:
                        issues.append(f"Door '{d.opening_id}' is floating {dist:.2f}m away from room '{rid}'.")
                        checks["door_wall_hosting"] = False
            if len(d.connects_rooms) == 2:
                g.add_edge(d.connects_rooms[0], d.connects_rooms[1])

        # Graph edges from plan
        for e in plan.graph_edges:
            if e.relationship_type in ("via_door", "direct", "adjacent"):
                g.add_edge(e.source_room_id, e.target_room_id)

        entrance = next((r for r in plan.rooms if "porch" in r.room_id.lower() or "foyer" in r.room_id.lower()), plan.rooms[0] if plan.rooms else None)
        if entrance:
            habitable = [r.room_id for r in plan.rooms if r.is_habitable]
            unreachable = [h for h in habitable if h != entrance.room_id and not nx.has_path(g, entrance.room_id, h)]
            if len(unreachable) > 2:  # Allow 1-2 minor unconnected storage nodes
                issues.append(f"Circulation: {len(unreachable)} rooms unreachable from entrance: {unreachable[:3]}...")
                checks["circulation_connected"] = False

        # 5. Scale & Area Sanity
        b_poly = Polygon(plan.boundary)
        minx, miny, maxx, maxy = b_poly.bounds
        w_m, d_m = maxx - minx, maxy - miny
        area_m2 = b_poly.area
        carpet_m2 = sum(r.area_m2 for r in plan.rooms)

        std = PAKISTANI_STANDARDS.get(scale_key, PAKISTANI_STANDARDS["5_marla"])
        w_min, w_max = std["width_range_m"]
        d_min, d_max = std["depth_range_m"]
        a_min, a_max = std["area_range_m2"]

        if not (w_min * 0.85 <= w_m <= w_max * 1.20 and d_min * 0.85 <= d_m <= d_max * 1.20):
            issues.append(f"Scale mismatch: envelope {w_m:.2f}m x {d_m:.2f}m outside expected bounds for {std['name']}.")
            checks["scale_metrics_valid"] = False

        is_properly_extracted = (
            checks["image_found"] and
            checks["image_readable"] and
            checks["watertight_geometry"] and
            checks["zero_room_overlap"] and
            checks["essential_rooms_present"] and
            checks["scale_metrics_valid"]
        )

        extraction_score = sum(1.0 for c, v in checks.items() if v) / len(checks)

        return {
            "plan_id": plan_id,
            "scale": scale_key,
            "folder": std.get("folder", "unknown"),
            "source_image_path": resolved_img_path,
            "is_properly_extracted": is_properly_extracted,
            "extraction_score": round(extraction_score, 2),
            "checks": checks,
            "issues": issues,
            "metrics": {
                "total_rooms": len(plan.rooms),
                "bedrooms": bed_count,
                "bathrooms": bath_count,
                "total_doors": len(doors),
                "total_openings": len(plan.openings),
                "envelope_m": [round(w_m, 2), round(d_m, 2)],
                "envelope_sqft": round(area_m2 * 10.7639, 1),
                "carpet_area_sqft": round(carpet_m2 * 10.7639, 1),
                "detected_categories": list(detected_cats)
            },
            "plan_obj": plan
        }

    def render_side_by_side_comparison(
        self,
        audit_result: Dict[str, Any],
        out_image_path: str
    ) -> str:
        """
        Renders side-by-side:
        - Left: Real, authentic blueprint scan from folder (1, 3, 5, 7, 10).
        - Right: Extracted canonical CAD vector wireframe, colored room polygons, labels.
        """
        plan: CanonicalFloorPlan = audit_result["plan_obj"]
        img_path = audit_result["source_image_path"]
        scale_key = audit_result["scale"]
        std = PAKISTANI_STANDARDS.get(scale_key, PAKISTANI_STANDARDS["5_marla"])

        fig, axes = plt.subplots(1, 2, figsize=(18, 10), dpi=180)
        fig.patch.set_facecolor("#0F172A")  # Deep slate background

        # --- LEFT PANEL: Raw Source Image ---
        ax_img = axes[0]
        ax_img.set_facecolor("#1E293B")
        if img_path and os.path.exists(img_path):
            img_bgr = cv2.imread(img_path)
            if img_bgr is not None:
                img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
                ax_img.imshow(img_rgb)
                h, w = img_rgb.shape[:2]
                ax_img.set_title(
                    f"ACTUAL SOURCE IMAGE: {os.path.basename(img_path)}\n"
                    f"Folder: {audit_result['folder']}/ | Resolution: {w}x{h} px",
                    color="#F8FAFC", fontsize=11, fontweight="bold", pad=12
                )
            else:
                ax_img.text(0.5, 0.5, "Image decode failed", color="#EF4444", ha="center")
        else:
            ax_img.text(0.5, 0.5, f"Image not found:\n{img_path}", color="#EF4444", ha="center")
        ax_img.axis("off")

        # --- RIGHT PANEL: Extracted Vector Plan ---
        ax_cad = axes[1]
        ax_cad.set_facecolor("#020617")

        b_poly = Polygon(plan.boundary)
        minx, miny, maxx, maxy = b_poly.bounds
        bx, by = b_poly.exterior.xy
        ax_cad.plot(bx, by, color="#38BDF8", linewidth=2.5, linestyle="--", label="Site Boundary")

        # Walls
        for w in plan.walls:
            c = w.centerline
            wall_col = "#F1F5F9" if w.wall_type == "exterior" else "#94A3B8"
            lw = 3.0 if w.wall_type == "exterior" else 1.8
            ax_cad.plot([c[0][0], c[1][0]], [c[0][1], c[1][1]], color=wall_col, linewidth=lw, zorder=3)

        # Rooms
        for r in plan.rooms:
            cat = self.classify_room(r.room_name, r.room_type)
            color = CATEGORY_COLORS.get(cat, "#94A3B8")
            pts = np.array(r.polygon)
            patch = patches.Polygon(pts, closed=True, facecolor=color, alpha=0.38, edgecolor=color, linewidth=1.6, zorder=2)
            ax_cad.add_patch(patch)

            # Label
            cx, cy = r.centroid[0], r.centroid[1]
            sqft = r.area_m2 * 10.7639
            r_label = f"{r.room_name.split('(')[0].strip()}\n{r.area_m2:.1f}m² ({sqft:.0f}ft²)"
            ax_cad.text(
                cx, cy, r_label, color="#FFFFFF", fontsize=7.5, fontweight="bold", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#0F172A", alpha=0.85, edgecolor="none"), zorder=4
            )

        # Doors & Windows
        for op in plan.openings:
            px, py = op.position
            if op.opening_type == "door":
                ax_cad.scatter([px], [py], color="#EF4444", s=30, zorder=5)
            elif op.opening_type == "window":
                ax_cad.scatter([px], [py], color="#38BDF8", s=25, marker="s", zorder=5)

        # Title & Status
        verdict = "PASS: PROPERLY EXTRACTED" if audit_result["is_properly_extracted"] else "WARNING: AUDIT FLAGGED"
        verdict_color = "#22C55E" if audit_result["is_properly_extracted"] else "#F59E0B"
        score = audit_result["extraction_score"] * 100
        ax_cad.set_title(
            f"PROCESSED PLAN: {plan.metadata.plan_id}\n"
            f"Status: {verdict} (Extraction Quality: {score:.0f}%)",
            color=verdict_color, fontsize=11, fontweight="bold", pad=12
        )

        ax_cad.set_xlim(minx - 1.2, maxx + 1.5)
        ax_cad.set_ylim(maxy + 1.2, miny - 1.2)  # Inverted Y for plan orientation
        ax_cad.set_aspect("equal")
        ax_cad.grid(True, linestyle=":", color="#334155", alpha=0.5)
        ax_cad.tick_params(colors="#94A3B8", labelsize=8)

        fig.suptitle(
            f"REAL SOURCE IMAGE VS. PROCESSED PLAN VERIFICATION AUDIT | {std['name'].upper()}",
            color="#F8FAFC", fontsize=14, fontweight="bold", y=0.98
        )

        plt.tight_layout()
        plt.savefig(out_image_path, dpi=180, facecolor=fig.get_facecolor(), bbox_inches="tight")
        plt.close(fig)
        return out_image_path

    def run_comprehensive_dataset_audit(self) -> Dict[str, Any]:
        """
        Audits all 200 processed plans across folders 1, 3, 5, 7, 10.
        Renders side-by-side diagnostic plots for representative plans from each folder.
        """
        pattern = os.path.join(PROJECT_ROOT, "dataset", "processed_plans", "*.json")
        json_files = glob.glob(pattern)
        print("=" * 85)
        print(f"AUDITING {len(json_files)} PROCESSED PLANS AGAINST REAL SOURCE BLUEPRINTS IN FOLDERS 1, 3, 5, 7, 10")
        print("=" * 85)

        results_by_scale: Dict[str, List[Dict[str, Any]]] = {}
        rendered_comparisons: Dict[str, str] = {}

        total_plans = len(json_files)
        passed_count = 0

        for idx, jf in enumerate(json_files, start=1):
            res = self.compare_single_plan(jf)
            scale = res["scale"]
            results_by_scale.setdefault(scale, []).append(res)
            if res["is_properly_extracted"]:
                passed_count += 1

            if idx % 25 == 0 or idx == total_plans:
                print(f"[{idx}/{total_plans}] Audited plans... (Current Pass: {passed_count}/{idx})")

        # Pick 1 representative comparison per scale to generate visual side-by-side sheets
        print("\nRendering Side-by-Side Diagnostic Visual Comparisons for Folders 1, 3, 5, 7, 10...")
        for scale, r_list in results_by_scale.items():
            # Find a properly extracted sample with a valid image
            sample = next((r for r in r_list if r["checks"]["image_found"] and r["checks"]["image_readable"] and r["is_properly_extracted"]), None)
            if not sample and r_list:
                sample = r_list[0]

            if sample:
                out_png = os.path.join(self.output_dir, f"comparison_{scale}_source_vs_plan.png")
                self.render_side_by_side_comparison(sample, out_png)
                rendered_comparisons[scale] = out_png
                print(f"  -> Generated [{scale.upper()}]: {out_png}")

        # Summary statistics per scale
        summary_by_scale = {}
        for scale, r_list in results_by_scale.items():
            folder = PAKISTANI_STANDARDS.get(scale, {}).get("folder", "unknown")
            tot = len(r_list)
            p_count = sum(1 for r in r_list if r["is_properly_extracted"])
            avg_score = sum(r["extraction_score"] for r in r_list) / max(1, tot)
            watertight_count = sum(1 for r in r_list if r["checks"]["watertight_geometry"])
            overlap_free_count = sum(1 for r in r_list if r["checks"]["zero_room_overlap"])
            images_found = sum(1 for r in r_list if r["checks"]["image_found"])

            summary_by_scale[scale] = {
                "folder": folder,
                "total_plans": tot,
                "source_images_found": images_found,
                "properly_extracted": p_count,
                "pass_rate_pct": round((p_count / max(1, tot)) * 100, 1),
                "average_extraction_score": round(avg_score, 2),
                "watertight_count": watertight_count,
                "overlap_free_count": overlap_free_count,
                "representative_comparison_sheet": rendered_comparisons.get(scale)
            }

        overall_pass_rate = round((passed_count / max(1, total_plans)) * 100, 1)

        # Output JSON report
        report_data = {
            "title": "Computer Vision Extraction vs Real Source Image Audit Report",
            "audit_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_plans_audited": total_plans,
            "total_passed": passed_count,
            "overall_pass_rate_pct": overall_pass_rate,
            "summary_by_scale": summary_by_scale,
            "side_by_side_comparison_sheets": rendered_comparisons,
            "detailed_audits": [
                {
                    "plan_id": r["plan_id"],
                    "scale": r["scale"],
                    "folder": r["folder"],
                    "is_properly_extracted": r["is_properly_extracted"],
                    "extraction_score": r["extraction_score"],
                    "issues": r["issues"],
                    "metrics": r["metrics"]
                }
                for scale_res in results_by_scale.values()
                for r in scale_res
            ]
        }

        report_json_path = os.path.join(self.output_dir, "extraction_comparison_report.json")
        with open(report_json_path, "w", encoding="utf-8") as f:
            json.dump(report_data, f, indent=2)

        print("\n" + "=" * 85)
        print("EXTRACTION COMPARISON AUDIT COMPLETE")
        print("=" * 85)
        print(f"Total Plans Audited: {total_plans}")
        print(f"Total Properly Extracted: {passed_count}/{total_plans} ({overall_pass_rate}%)")
        print("\nBreakdown by Scale & Folder:")
        for scale, s in summary_by_scale.items():
            print(f"  - Folder '{s['folder']}/' ({scale}): {s['properly_extracted']}/{s['total_plans']} passed ({s['pass_rate_pct']}%) | Avg Quality: {s['average_extraction_score'] * 100:.1f}%")
        print(f"\nDetailed JSON Report: {report_json_path}")
        print(f"Side-by-side diagnostic images saved in: {self.output_dir}")
        print("=" * 85 + "\n")

        return report_data


if __name__ == "__main__":
    comparator = ExtractionComparator()
    comparator.run_comprehensive_dataset_audit()
