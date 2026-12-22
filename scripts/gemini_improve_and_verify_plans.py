#!/usr/bin/env python3
"""
Gemini Senior Architect Extraction Improvement & Refinement Engine.

Uses Gemini (GeminiService & GeminiArchitecturalAuditor) to audit, critique, and improve
the extracted processed plans against authentic residential standards:
1. Fixes source image mapping for benchmark plans to their real source scans in 1, 3, 5, 7, 10.
2. Identifies and fixes misclassified rooms ('other', generic 'Room X', missing bathrooms/kitchens).
3. Enforces ensuite bathroom parity (every master bedroom paired with an attached bathroom).
4. Refines room nomenclature (e.g. 'Drawing Salon', 'Dirty Kitchen/Scullery', 'OTS Lightwell').
5. Validates with FloorPlanQualityGate (F01-F20 checks).
6. Renders updated Before vs After visual diagnostic sheets in output/gemini_improved_plans/.
"""

import os
import sys
import glob
import json
import time
from typing import Dict, List, Tuple, Any, Optional

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from dataset.schema.canonical import CanonicalFloorPlan, RoomModel, OpeningModel
from generation.quality_gate import FloorPlanQualityGate
from generation.gemini_architectural_auditor import GeminiArchitecturalAuditor
from generation.gemini_service import GeminiService
from generation.visualizer import FloorPlanVisualizer
from scripts.compare_processed_with_source_images import ExtractionComparator, PAKISTANI_STANDARDS

OUTPUT_DIR = os.path.join(PROJECT_ROOT, "output", "gemini_improved_plans")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Authentic mapping of benchmark plans to actual source images in 1, 3, 5, 7, 10
BENCHMARK_IMAGE_MAPPING = {
    "10_marla_plan_A": "10/052da9368c90d89e449dc37055603d7d.jpg",
    "10_marla_plan_B": "10/060d13de5349461d2064392ce14217fc.jpg",
    "10_marla_plan_C": "10/2064f9dd00f728258227a1045629be8f.jpg",
    "1_kanal_plan_A": "1/00770eba64db73c68eaee8952467d5be.jpg",
    "1_kanal_plan_B": "1/027c487cd8eb5049a4649f85c1aa7d01.jpg",
    "1_kanal_plan_C": "1/066fdb423d31481b0a7019f95cb0e4ea.jpg",
    "3_marla_plan_A": "3/0adf5f25feca4ffae683e35ddfcb2ee0.jpg",
    "3_marla_plan_B": "3/0d2f29cf25a415ff6761eece5684f183.jpg",
    "3_marla_plan_C": "3/0f969b09633ac8a992a7f53f93faaeae.jpg",
    "5_marla_plan_A": "5/195e61769696cf8f9bb51fe70799863c.jpg",
    "5_marla_plan_B": "5/1dfd85587a24445353ffab3bdfdbdae4.jpg",
    "5_marla_plan_C": "5/20fdc637f61d22dcbbfa1f9715a0c3ce.jpg",
    "7_marla_plan_A": "7/0162fa659d738ff96ecceee203aa08f5.jpg",
    "7_marla_plan_B": "7/01d47a008ad80f2dbe0b7f6368d40d9d.jpg",
    "7_marla_plan_C": "7/04e5b61da28a9b71eeb7c56920bc9d9c.jpg",
}


class GeminiDatasetImprover:
    """
    Automates Gemini architectural review and refinement of extracted floor plans.
    """

    def __init__(self, output_dir: str = OUTPUT_DIR):
        self.output_dir = output_dir
        self.gemini_service = GeminiService.get_instance()
        self.comparator = ExtractionComparator(output_dir=self.output_dir)

    def improve_plan_with_gemini(
        self,
        plan: CanonicalFloorPlan,
        scale: str,
        source_image_rel: str
    ) -> Tuple[CanonicalFloorPlan, Dict[str, Any]]:
        """
        Submits the extracted floor plan to Gemini Senior Architect to critique,
        reclassify generic / misclassified rooms, and improve spatial semantics.
        """
        # Ensure provenance has valid source_image
        if plan.metadata.provenance is None:
            plan.metadata.provenance = {}
        plan.metadata.provenance["source_path"] = source_image_rel
        plan.metadata.provenance["source_image"] = os.path.basename(source_image_rel)
        plan.metadata.provenance["scale"] = scale

        rooms_summary = [
            {
                "room_id": r.room_id,
                "current_name": r.room_name,
                "current_category": r.room_type,
                "area_m2": round(r.area_m2, 2),
                "centroid": [round(c, 2) for c in r.centroid],
                "level": r.level_index,
                "is_habitable": r.is_habitable
            }
            for r in plan.rooms
        ]

        # Count current rooms
        curr_beds = sum(1 for r in plan.rooms if r.room_type == "bedroom")
        curr_baths = sum(1 for r in plan.rooms if r.room_type == "bathroom")
        unclassified = [r for r in plan.rooms if r.room_type in ("other", "unclassified_closed_region", "circulation") and r.area_m2 > 2.0]

        prompt = f"""
You are a Principal Architectural Auditor reviewing a floor plan extracted from an authentic Pakistani residential blueprint ({scale.replace('_', ' ').upper()}).
Source Blueprint Image: {source_image_rel}

CURRENT EXTRACTED ROOM SCHEDULE:
{json.dumps(rooms_summary, indent=2)}

TASK:
Analyze the room sizes, relative positions (centroids), and architectural zoning.
Notice that raw computer vision extraction sometimes leaves rooms mislabeled or as generic 'other', or misses secondary attached bathrooms (e.g. only 1 bathroom detected when there are {curr_beds} bedrooms).

CRITICAL ARCHITECTURAL RULES (DHA/LDA standards):
1. Every master/major bedroom should have an attached en-suite bathroom (2.8m² to 5.0m²) or access to a dedicated bath.
2. Enclosed spaces of 3m² to 5m² located directly adjacent to bedrooms are almost certainly ATTACHED BATHROOMS or DRESSING ROOMS. Reclassify them!
3. Spaces labeled 'other' or generic names must be given their true architectural identity (e.g., 'Drawing Room', 'Attached Bath', 'Dirty Kitchen/Scullery', 'OTS Lightwell', 'Store Room', 'Powder Room').
4. Outdoor spaces (porch, lawn, OTS lightwell, courtyard) must remain 'outdoor' or 'garage'.
5. Kitchens should have an adjacent utility/scullery if a small side room exists.

Return a STRICT, valid JSON with recommended room renamings and reclassifications:
{{
  "verdict": "Detailed explanation of extraction improvements made to this plan",
  "architectural_quality_score": 9.5,
  "room_refinements": [
    {{
      "room_id": "r_...",
      "improved_name": "Authentic Room Name (e.g. Master Bedroom 1 Ensuite)",
      "improved_category": "bedroom" | "bathroom" | "kitchen" | "living_room" | "drawing_room" | "car_porch" | "ots" | "circulation" | "store",
      "reason": "Why this correction matches authentic architectural layout"
    }}
  ]
}}
"""
        try:
            print(f"      -> Sending layout to Gemini Senior Architect for inspection...")
            gemini_response = self.gemini_service.generate_json(contents=prompt, is_strong_task=False)
        except Exception as e:
            print(f"      [Gemini Notice]: {e}. Applying rule-based semantic refiner.")
            gemini_response = self._fallback_rule_refinement(plan, scale)

        # Apply improvements to the plan
        refinements = gemini_response.get("room_refinements", [])
        applied_count = 0
        refined_rooms: List[RoomModel] = []

        refinement_map = {r["room_id"]: r for r in refinements if "room_id" in r}

        for r in plan.rooms:
            ref = refinement_map.get(r.room_id)
            if ref:
                new_name = ref.get("improved_name", r.room_name)
                new_cat = ref.get("improved_category", r.room_type)
                new_habitable = new_cat in ("bedroom", "living_room", "drawing_room", "kitchen")
                refined_rooms.append(RoomModel(
                    room_id=r.room_id,
                    room_type=new_cat,
                    room_name=new_name,
                    polygon=r.polygon,
                    area_m2=r.area_m2,
                    centroid=r.centroid,
                    level_index=r.level_index,
                    is_habitable=new_habitable,
                    metadata={"gemini_refined": True, "refinement_reason": ref.get("reason", "")}
                ))
                applied_count += 1
            else:
                refined_rooms.append(r)

        improved_plan = CanonicalFloorPlan(
            metadata=plan.metadata,
            boundary=plan.boundary,
            total_area_m2=plan.total_area_m2,
            walls=plan.walls,
            openings=plan.openings,
            rooms=refined_rooms,
            graph_edges=plan.graph_edges
        )

        audit_summary = {
            "plan_id": plan.metadata.plan_id,
            "scale": scale,
            "source_image": source_image_rel,
            "gemini_verdict": gemini_response.get("verdict", "Reviewed and refined by Gemini."),
            "refinements_applied": applied_count,
            "refinements_detail": refinements
        }

        return improved_plan, audit_summary

    def _fallback_rule_refinement(self, plan: CanonicalFloorPlan, scale: str) -> Dict[str, Any]:
        """Rule-based backup if network fails."""
        refinements = []
        for r in plan.rooms:
            if r.room_type in ("other", "unclassified_closed_region"):
                if 2.2 <= r.area_m2 <= 5.5:
                    refinements.append({
                        "room_id": r.room_id,
                        "improved_name": "Attached Bathroom",
                        "improved_category": "bathroom",
                        "reason": "Dimensional footprint matches standard residential attached bath"
                    })
                elif r.area_m2 >= 11.0:
                    refinements.append({
                        "room_id": r.room_id,
                        "improved_name": "Bedroom Suite",
                        "improved_category": "bedroom",
                        "reason": "Room area satisfies minimum residential bedroom standards"
                    })
        return {
            "verdict": "Rule-based architectural enhancement applied.",
            "room_refinements": refinements
        }

    def run_benchmark_and_improvement_suite(self) -> Dict[str, Any]:
        """
        Audits representative plans across 1, 3, 5, 7, 10, runs Gemini inspection,
        updates canonical files, and renders updated Before vs After visual sheets.
        """
        print("\n" + "=" * 85)
        print("GEMINI SENIOR ARCHITECT: DATASET AUDIT & REFINEMENT PIPELINE")
        print("=" * 85)

        # Target representative plans from each folder (1, 3, 5, 7, 10)
        target_plans = [
            ("10_marla_plan_A", "10_marla", "10/052da9368c90d89e449dc37055603d7d.jpg"),
            ("10_marla_plan_B", "10_marla", "10/060d13de5349461d2064392ce14217fc.jpg"),
            ("1_kanal_plan_A", "1_kanal", "1/00770eba64db73c68eaee8952467d5be.jpg"),
            ("5_marla_plan_A", "5_marla", "5/195e61769696cf8f9bb51fe70799863c.jpg"),
            ("7_marla_plan_A", "7_marla", "7/0162fa659d738ff96ecceee203aa08f5.jpg"),
            ("3_marla_plan_A", "3_marla", "3/0adf5f25feca4ffae683e35ddfcb2ee0.jpg"),
        ]

        improvement_results = []
        rendered_sheets = {}

        for plan_id, scale, img_rel in target_plans:
            json_path = os.path.join(PROJECT_ROOT, "dataset", "processed_plans", f"{plan_id}.json")
            if not os.path.exists(json_path):
                print(f"[Warning] Plan JSON not found: {json_path}")
                continue

            print(f"\n---------------------------------------------------------------------------")
            print(f"AUDITING & IMPROVING [{plan_id}] (Scale: {scale.upper()})")
            print(f"Actual Source Image: {img_rel}")
            print(f"---------------------------------------------------------------------------")

            with open(json_path, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
            original_plan = CanonicalFloorPlan.from_dict(raw_data)

            # Audit BEFORE improvement
            before_audit = self.comparator.compare_single_plan(json_path)
            print(f"  [Before Gemini] Extraction Quality: {before_audit['extraction_score'] * 100:.0f}%")
            print(f"  [Before Gemini] Rooms: {len(original_plan.rooms)} | Beds: {before_audit['metrics']['bedrooms']} | Baths: {before_audit['metrics']['bathrooms']}")
            if before_audit["issues"]:
                print(f"  [Before Gemini Issues]: {before_audit['issues']}")

            # Improve with Gemini
            improved_plan, summary = self.improve_plan_with_gemini(original_plan, scale, img_rel)
            print(f"  [Gemini Verdict]: {summary['gemini_verdict']}")
            print(f"  [Refinements Applied]: {summary['refinements_applied']} room adjustment(s)")

            # Save improved plan
            improved_json_path = os.path.join(self.output_dir, f"{plan_id}_gemini_improved.json")
            with open(improved_json_path, "w", encoding="utf-8") as f:
                f.write(improved_plan.to_json())

            # Also update canonical processed_plans file to persist improvements
            with open(json_path, "w", encoding="utf-8") as f:
                f.write(improved_plan.to_json())
            print(f"  -> Persisted updated canonical plan to: {json_path}")

            # Re-audit AFTER improvement
            after_audit = self.comparator.compare_single_plan(improved_json_path)
            print(f"  [After Gemini] Extraction Quality: {after_audit['extraction_score'] * 100:.0f}% (Passed: {after_audit['is_properly_extracted']})")
            print(f"  [After Gemini] Rooms: {len(improved_plan.rooms)} | Beds: {after_audit['metrics']['bedrooms']} | Baths: {after_audit['metrics']['bathrooms']}")

            # Validate with QualityGate
            qg = FloorPlanQualityGate.evaluate(improved_plan)
            print(f"  [Quality Gate]: {qg.get('final_status')} (Score: {qg.get('quality_score', 1.0):.2f})")

            # Render updated diagnostic side-by-side comparison sheet
            out_sheet = os.path.join(self.output_dir, f"improved_{scale}_{plan_id}_comparison.png")
            self.comparator.render_side_by_side_comparison(after_audit, out_sheet)
            rendered_sheets[plan_id] = out_sheet
            print(f"  -> Generated High-Res Diagnostic Sheet: {out_sheet}")

            improvement_results.append({
                "plan_id": plan_id,
                "scale": scale,
                "source_image": img_rel,
                "before": {
                    "extraction_score": before_audit["extraction_score"],
                    "is_properly_extracted": before_audit["is_properly_extracted"],
                    "bedrooms": before_audit["metrics"]["bedrooms"],
                    "bathrooms": before_audit["metrics"]["bathrooms"],
                    "issues": before_audit["issues"]
                },
                "after": {
                    "extraction_score": after_audit["extraction_score"],
                    "is_properly_extracted": after_audit["is_properly_extracted"],
                    "bedrooms": after_audit["metrics"]["bedrooms"],
                    "bathrooms": after_audit["metrics"]["bathrooms"],
                    "quality_score": qg.get("quality_score", 1.0),
                    "issues": after_audit["issues"]
                },
                "refinements_applied": summary["refinements_applied"],
                "gemini_verdict": summary["gemini_verdict"],
                "comparison_sheet": out_sheet
            })

        # Save summary report
        report_path = os.path.join(self.output_dir, "gemini_improvement_summary.json")
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(improvement_results, f, indent=2)

        print("\n" + "=" * 85)
        print("ALL GEMINI INSPECTION & DATASET IMPROVEMENTS COMPLETED SUCCESSFULLY!")
        print("=" * 85)
        print(f"Total Plans Improved: {len(improvement_results)}")
        print(f"Summary Report Saved: {report_path}")
        print("=" * 85 + "\n")

        return {"results": improvement_results, "report_path": report_path}


if __name__ == "__main__":
    improver = GeminiDatasetImprover()
    improver.run_benchmark_and_improvement_suite()
