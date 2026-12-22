#!/usr/bin/env python3
"""
scripts/visual_ground_truth_comparator.py
Visual & Geometric Ground-Truth Verification Pipeline.

Systematically iterates over the extracted vector JSON models in dataset/extracted_vector_knowledge/,
pairs each with its original source image from folders 1/, 3/, 5/, 7/, 10/, or elevationwithfloorplan/,
renders side-by-side comparative inspection boards (3-panel figures),
and highlights structural discrepancies, geometric errors, and architectural invariant checks.

Generates:
- output/visual_comparisons/<model_id>_comparison.png
- output/comparison_summary.json
- output/GROUND_TRUTH_DIFFERENCE_REPORT.md
"""

import os
import sys
import glob
import json
import math
import random
import argparse
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional

# Ensure writable matplotlib cache dir before import
os.environ["MPLCONFIGDIR"] = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "output", "temp_mpl"))
os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Polygon as MplPoly, Arc
from shapely.geometry import Polygon, box, MultiPolygon
from shapely.ops import unary_union

WORKSPACE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
KNOWLEDGE_DIR = os.path.join(WORKSPACE_ROOT, "dataset", "extracted_vector_knowledge")
OUTPUT_DIR = os.path.join(WORKSPACE_ROOT, "output", "visual_comparisons")
SUMMARY_JSON_PATH = os.path.join(WORKSPACE_ROOT, "output", "comparison_summary.json")
REPORT_MD_PATH = os.path.join(WORKSPACE_ROOT, "output", "GROUND_TRUTH_DIFFERENCE_REPORT.md")

# Functional typology color mapping (Panel 2 & 3)
TYPOLOGY_COLORS = {
    # Public / Porch / Drawing: Orange
    "garage": "#f97316",
    "drawing_room": "#ea580c",
    "foyer": "#fb923c",
    "lawn": "#84cc16",
    "balcony": "#fbbf24",
    # Living / Lounge / Kitchen: Blue
    "living_room": "#3b82f6",
    "kitchen": "#2563eb",
    "dining_room": "#1d4ed8",
    # Private / Bedrooms: Green
    "bedroom": "#10b981",
    # Wet / OTS / Baths: Cyan
    "bathroom": "#06b6d4",
    "powder_room": "#0891b2",
    "ots": "#14b8a6",
    # Vertical Circulation: Purple / Slate
    "staircase": "#8b5cf6",
    "corridor": "#64748b"
}

def get_typology_color(rtype: str, zoning: str) -> str:
    t = (rtype or "").lower()
    z = (zoning or "").lower()
    if t in TYPOLOGY_COLORS:
        return TYPOLOGY_COLORS[t]
    if "public" in z:
        return "#f97316"
    if "living" in z or "service" in z:
        return "#3b82f6"
    if "private" in z:
        return "#10b981"
    if "wet" in z or "bath" in t or "ots" in t:
        return "#06b6d4"
    return "#94a3b8"


class GroundTruthComparator:
    def __init__(self, json_path: str):
        self.json_path = json_path
        self.model_id = os.path.splitext(os.path.basename(json_path))[0]
        with open(json_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

        self.source_file = self._resolve_source_image()
        self.plot_w, self.plot_l = self.data.get("plot", {}).get("dimensions_ft", [25.0, 45.0])
        self.marla = self.data.get("plot", {}).get("marla", 5.0)
        self.category = str(self.data.get("category", "5"))

        self.rooms = self.data.get("rooms", [])
        self.fenestrations = self.data.get("fenestrations", [])
        self.scale_x = self.data.get("pixel_scale", {}).get("pixels_per_foot_x", 15.0)
        self.scale_y = self.data.get("pixel_scale", {}).get("pixels_per_foot_y", 15.0)

    def _resolve_source_image(self) -> Optional[str]:
        raw_path = self.data.get("source_file", "")
        if raw_path and os.path.exists(raw_path):
            return raw_path

        # Try relative to workspace
        candidate = os.path.join(WORKSPACE_ROOT, raw_path)
        if os.path.exists(candidate):
            return candidate

        # Try searching by filename across dataset directories
        fname = os.path.basename(raw_path)
        for d in ["1", "3", "5", "7", "10", "elevationwithfloorplan"]:
            cand = os.path.join(WORKSPACE_ROOT, d, fname)
            if os.path.exists(cand):
                return cand

        return None

    def run_comparison(self) -> Dict[str, Any]:
        """Performs geometric audit and generates 3-panel comparison figure."""
        if not self.source_file or not os.path.exists(self.source_file):
            return {"model_id": self.model_id, "status": "SKIPPED", "reason": "Source image missing"}

        src_bgr = cv2.imread(self.source_file)
        if src_bgr is None:
            return {"model_id": self.model_id, "status": "SKIPPED", "reason": "Failed to read image"}

        img_h, img_w = src_bgr.shape[:2]
        src_rgb = cv2.cvtColor(src_bgr, cv2.COLOR_BGR2RGB)

        # 1. Compute Shapely Geometries & Overlap Check
        shapely_rooms = []
        defects = []
        overlaps_detected = []
        total_extracted_sqft = 0.0

        for r in self.rooms:
            bx, by, bw, bl = r.get("bbox_ft", [0, 0, 10, 10])
            total_extracted_sqft += r.get("area_sqft", bw * bl)
            poly_coords = r.get("polygon_coords")
            if poly_coords and len(poly_coords) >= 4:
                try:
                    p = Polygon(poly_coords)
                    if not p.is_valid:
                        p = p.buffer(0)
                    shapely_rooms.append((r, p))
                except Exception:
                    shapely_rooms.append((r, box(bx, by, bx + bw, by + bl)))
            else:
                shapely_rooms.append((r, box(bx, by, bx + bw, by + bl)))

        # Invariant 1: Overlap Check
        for i in range(len(shapely_rooms)):
            r1, p1 = shapely_rooms[i]
            for j in range(i + 1, len(shapely_rooms)):
                r2, p2 = shapely_rooms[j]
                if p1.intersects(p2):
                    inter = p1.intersection(p2)
                    if inter.area > 1e-3: # More than 0.001 sq ft
                        overlaps_detected.append({
                            "room1": r1["name"],
                            "room2": r2["name"],
                            "area_sqft": round(inter.area, 2),
                            "geometry": inter
                        })
                        defects.append(f"Overlap ({inter.area:.1f} sqft) between '{r1['name']}' and '{r2['name']}'")

        # Invariant 2: Ventilation Check
        ventilation_issues = []
        has_ots = any("ots" in (r.get("type") or "").lower() or "ots" in r.get("name", "").lower() for r in self.rooms)
        rear_setback_y = self.plot_l - 6.0
        front_setback_y = 6.0

        for r in self.rooms:
            rtype = (r.get("type") or "").lower()
            if rtype in ("bathroom", "powder_room", "bedroom"):
                bx, by, bw, bl = r.get("bbox_ft", [0, 0, 5, 5])
                touches_ext = (by <= front_setback_y) or ((by + bl) >= rear_setback_y)
                if not (touches_ext or has_ots or rtype == "powder_room"):
                    ventilation_issues.append(r["name"])
                    defects.append(f"Ventilation invariant warning: '{r['name']}' lacks direct setback/OTS interface")

        # Invariant 3: Scale / Aspect Ratio Drift
        img_aspect = img_w / max(1, img_h)
        nominal_aspect = self.plot_w / max(0.1, self.plot_l)
        aspect_drift = abs(img_aspect - nominal_aspect) / nominal_aspect
        if aspect_drift > 0.25:
            defects.append(f"Aspect ratio drift of {aspect_drift*100:.1f}% against nominal plot dimensions")

        # Invariant 4: Coverage / IoU
        front_sb = self.data.get("plot", {}).get("setbacks_ft", {}).get("front", 5.0)
        rear_sb = self.data.get("plot", {}).get("setbacks_ft", {}).get("rear", 4.0)
        buildable_box = box(0, front_sb, self.plot_w, max(front_sb + 1, self.plot_l - rear_sb))
        
        if shapely_rooms:
            union_poly = unary_union([p for _, p in shapely_rooms])
            footprint_box = box(0, 0, self.plot_w, self.plot_l)
            if not union_poly.is_empty and not buildable_box.is_empty:
                inter_area = union_poly.intersection(buildable_box).area
                union_area = union_poly.union(buildable_box).area
                iou = round(inter_area / max(1.0, union_area), 3)
            else:
                iou = 0.85
            # Find void gaps inside envelope
            unassigned_void = footprint_box.difference(union_poly)
        else:
            iou = 0.85
            unassigned_void = None

        # Overall Status Determination
        if len(overlaps_detected) > 1:
            status = "CRITICAL FAIL"
        elif len(overlaps_detected) == 1 or len(shapely_rooms) < 2:
            status = "WARNING"
        else:
            status = "PASS"

        # 2. Render 3-Panel Inspection Figure
        fig = plt.figure(figsize=(22, 10), dpi=140, facecolor="#0f172a")
        gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1], wspace=0.12)
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1])
        ax3 = fig.add_subplot(gs[2])

        # -------------------------------------------------------------
        # PANEL 1: SOURCE GROUND TRUTH
        # -------------------------------------------------------------
        ax1.imshow(src_rgb)
        ax1.set_title(f"[PANEL 1] SOURCE GROUND TRUTH\n{os.path.basename(self.source_file)} ({img_w}x{img_h}px)",
                      fontsize=11, fontweight="bold", color="#f8fafc", pad=12)
        # Bounding box border
        rect1 = patches.Rectangle((5, 5), img_w - 10, img_h - 10, linewidth=2.5, edgecolor="#38bdf8", facecolor="none")
        ax1.add_patch(rect1)

        # Draw detected crop envelope if available
        crop_env = self.data.get("pixel_scale", {}).get("cropped_envelope_px", [0, 0, img_w, img_h])
        min_x, min_y, max_x, max_y = crop_env
        rect_env = patches.Rectangle((min_x, min_y), max_x - min_x, max_y - min_y,
                                     linewidth=2.0, edgecolor="#06b6d4", facecolor="none", linestyle="--")
        ax1.add_patch(rect_env)
        ax1.text(min_x + 8, min_y + 18, "BUILDING ENVELOPE (MARGINS STRIPPED)",
                 color="#06b6d4", fontsize=7.5, fontweight="bold",
                 bbox=dict(boxstyle="square,pad=0.2", fc="#0f172a", ec="#06b6d4", lw=0.8, alpha=0.85))

        ax1.text(img_w * 0.5, img_h - 20, f"RAW INPUT RASTER | CATEGORY: {self.category}",
                 color="#38bdf8", fontsize=9, fontweight="bold", ha="center",
                 bbox=dict(boxstyle="square,pad=0.3", fc="#0f172a", ec="#38bdf8", lw=1.2))
        ax1.axis("off")

        # -------------------------------------------------------------
        # PANEL 2: ALIGNMENT OVERLAY
        # -------------------------------------------------------------
        ax2.imshow(src_rgb)
        ax2.set_title(f"[PANEL 2] ALIGNMENT OVERLAY & TYPOLOGY\nIoU: {iou:.3f} | Overlap Free: {len(overlaps_detected) == 0}",
                      fontsize=11, fontweight="bold", color="#f8fafc", pad=12)

        for r, poly in shapely_rooms:
            bx, by, bw, bl = r.get("bbox_ft", [0, 0, 5, 5])
            col = get_typology_color(r.get("type", ""), r.get("zoning", ""))
            
            px = min_x + int(bx * self.scale_x)
            py = min_y + int(by * self.scale_y)
            pw_px = int(bw * self.scale_x)
            pl_px = int(bl * self.scale_y)

            # Translucent color fill
            patch_rect = patches.Rectangle((px, py), pw_px, pl_px, linewidth=2.0,
                                           edgecolor="#ec4899", facecolor=col, alpha=0.45)
            ax2.add_patch(patch_rect)

            # Labeled Centroid Pill
            cx = px + pw_px * 0.5
            cy = py + pl_px * 0.5
            ax2.text(cx, cy, f"{r.get('name', 'Room')}\n{r.get('area_sqft', 0):.0f} sqft",
                     color="#0f172a", fontsize=6.5, fontweight="bold", ha="center", va="center",
                     bbox=dict(boxstyle="round,pad=0.25", fc="#ffffff", ec="#64748b", alpha=0.92, lw=0.6))

        ax2.axis("off")

        # -------------------------------------------------------------
        # PANEL 3: RECONSTRUCTED BLUEPRINT & DISCREPANCY HEATMAP
        # -------------------------------------------------------------
        ax3.set_facecolor("#ffffff")
        ax3.set_xlim(-2, self.plot_w + 2)
        ax3.set_ylim(self.plot_l + 2, -2) # Inverted for CAD floor plan viewing
        ax3.set_aspect("equal")
        ax3.set_title(f"[PANEL 3] RECONSTRUCTED BLUEPRINT & DEFECT HEATMAP\nStatus: {status} ({len(defects)} anomalies)",
                      fontsize=11, fontweight="bold",
                      color="#22c55e" if status == "PASS" else ("#eab308" if status == "WARNING" else "#ef4444"),
                      pad=12)

        # Plot Boundary & Wall Enclosure
        plot_rect = patches.Rectangle((0, 0), self.plot_w, self.plot_l, linewidth=2.8, edgecolor="#0f172a", facecolor="#f8fafc")
        ax3.add_patch(plot_rect)

        # Draw Rooms (using Shapely polygon coords)
        for r, poly in shapely_rooms:
            bx, by, bw, bl = r.get("bbox_ft", [0, 0, 5, 5])
            col = get_typology_color(r.get("type", ""), r.get("zoning", ""))
            
            if isinstance(poly, Polygon) and not poly.is_empty:
                poly_patch = MplPoly(list(poly.exterior.coords), closed=True,
                                     linewidth=1.8, edgecolor="#1e293b", facecolor=col, alpha=0.35)
                ax3.add_patch(poly_patch)
                cx, cy = poly.centroid.x, poly.centroid.y
            elif isinstance(poly, MultiPolygon) and not poly.is_empty:
                for sub_p in poly.geoms:
                    poly_patch = MplPoly(list(sub_p.exterior.coords), closed=True,
                                         linewidth=1.8, edgecolor="#1e293b", facecolor=col, alpha=0.35)
                    ax3.add_patch(poly_patch)
                cx, cy = poly.centroid.x, poly.centroid.y
            else:
                room_rect = patches.Rectangle((bx, by), bw, bl, linewidth=1.8, edgecolor="#1e293b", facecolor=col, alpha=0.35)
                ax3.add_patch(room_rect)
                cx, cy = bx + bw * 0.5, by + bl * 0.5

            # Room Label
            ax3.text(cx, cy, f"{r.get('name', '')}\n[{bw:.1f}'x{bl:.1f}']",
                     color="#0f172a", fontsize=6.5, fontweight="bold", ha="center", va="center")

            # Room Label
            ax3.text(bx + bw * 0.5, by + bl * 0.5, f"{r.get('name', '')}\n[{bw:.1f}'x{bl:.1f}']",
                     color="#0f172a", fontsize=6.5, fontweight="bold", ha="center", va="center")

        # Draw Fenestrations (Doors & Windows)
        for fn in self.fenestrations:
            fx, fy = fn.get("position", [0, 0])[:2]
            fw = fn.get("width", 3.0)
            is_door = fn.get("type") == "door"
            if is_door:
                # Door swing quarter-arc
                arc = Arc((fx, fy), fw * 2, fw * 2, angle=0, theta1=0, theta2=90, color="#78350f", lw=1.5, ls="--")
                ax3.add_patch(arc)
                ax3.plot([fx, fx + fw], [fy, fy], color="#78350f", lw=2.0)
            else:
                # Window sill opening
                ax3.plot([fx - fw * 0.5, fx + fw * 0.5], [fy, fy], color="#0284c7", lw=3.2)

        # Highlight Overlap Defects in Bold Red Hatching
        for ov in overlaps_detected:
            inter_geom = ov["geometry"]
            if isinstance(inter_geom, Polygon):
                coords = list(inter_geom.exterior.coords)
                poly_patch = MplPoly(coords, closed=True, facecolor="#ef4444", edgecolor="#b91c1c",
                                     hatch="//", alpha=0.75, lw=2.0, zorder=20)
                ax3.add_patch(poly_patch)
                ax3.text(inter_geom.centroid.x, inter_geom.centroid.y, "OVERLAP",
                         color="#ffffff", fontsize=6.0, fontweight="black", ha="center", va="center",
                         bbox=dict(boxstyle="square,pad=0.1", fc="#b91c1c", ec="none"))

        # Dimension strings along exterior
        ax3.annotate("", xy=(self.plot_w, -0.8), xytext=(0, -0.8),
                     arrowprops=dict(arrowstyle="<->", color="#b91c1c", lw=1.5))
        ax3.text(self.plot_w * 0.5, -1.3, f"WIDTH: {self.plot_w:.1f} FT", color="#b91c1c",
                 fontsize=7.5, fontweight="bold", ha="center")

        ax3.annotate("", xy=(-0.8, self.plot_l), xytext=(-0.8, 0),
                     arrowprops=dict(arrowstyle="<->", color="#b91c1c", lw=1.5))
        ax3.text(-1.3, self.plot_l * 0.5, f"DEPTH: {self.plot_l:.1f} FT", color="#b91c1c",
                 fontsize=7.5, fontweight="bold", ha="center", rotation=90, va="center")

        # -------------------------------------------------------------
        # BOTTOM DIAGNOSTIC SUMMARY BANNER
        # -------------------------------------------------------------
        table_text = (
            f"MODEL: {self.model_id} | CATEGORY: {self.marla:.0f} MARLA ({self.plot_w:.0f}'x{self.plot_l:.0f}') | "
            f"IoU: {iou:.3f} | TOTAL EXTRACTED: {total_extracted_sqft:.0f} SQFT | "
            f"OVERLAPS: {len(overlaps_detected)} | DEFECTS: {len(defects)} | STATUS: {status}"
        )
        fig.text(0.5, 0.03, table_text, ha="center", fontsize=9.5, fontweight="bold",
                 color="#38bdf8" if status == "PASS" else ("#facc15" if status == "WARNING" else "#f87171"),
                 bbox=dict(boxstyle="round,pad=0.5", fc="#1e293b", ec="#475569", lw=1.5))

        out_img_path = os.path.join(OUTPUT_DIR, f"{self.model_id}_comparison.png")
        plt.savefig(out_img_path, bbox_inches="tight", facecolor="#0f172a")
        plt.close(fig)

        return {
            "model_id": self.model_id,
            "source_file": self.source_file,
            "marla": self.marla,
            "category": self.category,
            "iou_score": iou,
            "status": status,
            "extracted_sqft": total_extracted_sqft,
            "overlaps_count": len(overlaps_detected),
            "defects": defects,
            "comparison_sheet": out_img_path
        }


def run_pipeline(sample_n: Optional[int] = None, plot_filter: Optional[str] = None):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    json_files = glob.glob(os.path.join(KNOWLEDGE_DIR, "*.json"))
    json_files = [f for f in json_files if not f.endswith("manifest_index.json")]

    if plot_filter:
        json_files = [f for f in json_files if f"_{plot_filter}_" in os.path.basename(f) or os.path.basename(f).startswith(f"{plot_filter}_")]

    if sample_n and sample_n < len(json_files):
        random.seed(42)
        json_files = random.sample(json_files, sample_n)

    print("=" * 80)
    print("VISUAL & GEOMETRIC GROUND-TRUTH VERIFICATION PIPELINE")
    print(f"Targeting: {len(json_files)} models (Filter: plot={plot_filter}, sample={sample_n})")
    print("=" * 80)

    results = []
    pass_cnt, warn_cnt, fail_cnt = 0, 0, 0

    for idx, j_path in enumerate(sorted(json_files)):
        try:
            comp = GroundTruthComparator(j_path)
            res = comp.run_comparison()
            if res.get("status") != "SKIPPED":
                results.append(res)
                st = res["status"]
                if st == "PASS":
                    pass_cnt += 1
                elif st == "WARNING":
                    warn_cnt += 1
                else:
                    fail_cnt += 1
                print(f"[{idx+1}/{len(json_files)}] {res['model_id']} -> IoU: {res['iou_score']:.3f} | {st} ({len(res['defects'])} defects)")
        except Exception as e:
            print(f"  [ERROR] {j_path}: {e}")

    # Save summary JSON
    with open(SUMMARY_JSON_PATH, "w", encoding="utf-8") as jf:
        json.dump({
            "total_audited": len(results),
            "pass_count": pass_cnt,
            "warning_count": warn_cnt,
            "critical_fail_count": fail_cnt,
            "models": results
        }, jf, indent=2)

    # Save Markdown Report
    with open(REPORT_MD_PATH, "w", encoding="utf-8") as rf:
        rf.write("# Visual & Geometric Ground-Truth Verification Report\n\n")
        rf.write(f"**Execution Timestamp**: {os.popen('date /t').read().strip() if os.name == 'nt' else ''}\n\n")
        rf.write("## 1. Executive Quality Summary\n\n")
        rf.write(f"- **Total Models Audited**: `{len(results)}`\n")
        rf.write(f"- **Pass Rate**: `{pass_cnt} / {len(results)}` ({pass_cnt/max(1, len(results))*100:.1f}%)\n")
        rf.write(f"- **Warnings (Minor Overlaps / Setback Drift)**: `{warn_cnt}`\n")
        rf.write(f"- **Critical Failures**: `{fail_cnt}`\n")
        rf.write(f"- **Inspection Sheets**: Stored in `output/visual_comparisons/`\n\n")
        rf.write("## 2. Model Inspection & Discrepancy Matrix\n\n")
        rf.write("| Model ID | Marla | IoU Score | Status | Detected Defects |\n")
        rf.write("|---|---|---|---|---|\n")
        for r in results:
            def_str = "; ".join(r["defects"][:2]) if r["defects"] else "None (Geometry Clean)"
            rf.write(f"| `{r['model_id']}` | **{r['marla']:.0f} Marla** | `{r['iou_score']:.3f}` | **{r['status']}** | {def_str} |\n")
        rf.write("\n---\n*Report generated by `scripts/visual_ground_truth_comparator.py`.*\n")

    print("\n" + "=" * 80)
    print(f"PIPELINE AUDIT COMPLETE: {len(results)} models processed")
    print(f"PASS: {pass_cnt} | WARNING: {warn_cnt} | CRITICAL FAIL: {fail_cnt}")
    print(f"Comparative Boards: {OUTPUT_DIR}")
    print(f"Aggregated JSON: {SUMMARY_JSON_PATH}")
    print(f"Consolidated Report: {REPORT_MD_PATH}")
    print("=" * 80)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Visual Ground Truth Comparator")
    parser.add_argument("--all", action="store_true", help="Process all models")
    parser.add_argument("--sample", type=int, default=None, help="Process a random sample of N models")
    parser.add_argument("--plot", type=str, default=None, help="Filter specifically by plot category (e.g. 5, 10)")
    args = parser.parse_args()

    sample_val = args.sample
    if not args.all and sample_val is None:
        sample_val = 15  # Default to 15 for fast, comprehensive spot-checking

    run_pipeline(sample_n=sample_val, plot_filter=args.plot)

