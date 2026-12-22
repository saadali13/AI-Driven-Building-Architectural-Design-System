"""R24: Normalise any plot size, resolve area-bracket bylaws, and design or reject gracefully."""

import os
import sys
from pathlib import Path

os.environ.setdefault("ARCHAI_LLM_OFF", "1")
os.environ.setdefault("ARCHAI_USE_SQLITE", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generation.brief_parser import normalise_plot_size  # noqa: E402
from generation.program_solver import solve  # noqa: E402
from generation.rag.hybrid_rag import get_bylaw_context  # noqa: E402

CASES = [
    ("22x50", "LDA 22x50, 2 storey, 2 bedrooms, kitchen, TV lounge, car porch", 22.0, 50.0, 2, "LDA"),
    ("25x45", "LDA 25x45, 2 storey, 2 bedrooms, kitchen, TV lounge, car porch", 25.0, 45.0, 2, "LDA"),
    ("31x61", "LDA 31x61, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch", 31.0, 61.0, 2, "LDA"),
    ("36x58", "LDA 36x58, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch", 36.0, 58.0, 2, "LDA"),
    ("38.5x70 corner", "CDA 38.5x70 corner plot, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch", 38.5, 70.0, 2, "CDA"),
    ("40x80", "LDA 40x80, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch", 40.0, 80.0, 2, "LDA"),
    ("50x90", "LDA 50x90, 2 storey, 5 bedrooms, drawing room, dining, TV lounge, kitchen, car porch", 50.0, 90.0, 2, "LDA"),
    ("60x100", "LDA 60x100, 2 storey, 5 bedrooms, drawing room, dining, TV lounge, kitchen, car porch", 60.0, 100.0, 2, "LDA"),
    ("7.5 marla", "LDA 7.5 marla, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch", 0.0, 0.0, 2, "LDA"),
    ("12x25 too small", "LDA 12x25, 2 storey, 2 bedrooms, kitchen, lounge", 12.0, 25.0, 2, "LDA"),
]


def test_r24_ten_plot_sizes_and_rules_applied():
    for label, brief, pw, pl, storeys, auth in CASES:
        norm = normalise_plot_size(brief, plot_w=pw, plot_l=pl)
        w, l = norm["width_ft"], norm["length_ft"]
        ctx = get_bylaw_context(brief, w, l, storeys, authority=auth)
        res = solve(brief, w, l, storeys=storeys, authority=auth, explore_alternatives=True)

        if label == "12x25 too small":
            assert res["success"] is False
            assert res["status"] == "NO_VALID_DESIGN"
            assert res.get("suggestions") or res.get("message")
            outcome = f"rejected ({res.get('status')})"
        else:
            assert res["success"] is True or res.get("status") == "NEEDS_USER_CHOICE", f"{label} failed: {res.get('message')}"
            if res["success"]:
                assert res["validation"]["status"] == "PASS"
                ra = res.get("rules_applied") or {}
                items = ra.get("items") or []
                assert len(items) >= 3
                for item in items:
                    assert item.get("rule") and item.get("value") and item.get("source_clause")
                if not norm["is_standard_size"]:
                    assert any("Non-standard plot" in a for a in (res.get("assumptions") or [])), label
                outcome = "design ok"
            else:
                outcome = "choice"

        print(
            f"[R24] {label} | norm={w:g}x{l:g} ({norm['area_sqft']:.0f} sqft, {norm['marla']:.2f}m, std={norm['is_standard_size']}) "
            f"| bracket={ctx.bracket_label or 'default'} | sb=({ctx.front_setback_ft:g}/{ctx.rear_setback_ft:g}/{ctx.side_setback_ft:g}) "
            f"| cov={ctx.max_ground_coverage_pct:g}% | {outcome}"
        )


def test_r24_unlisted_authority_assumption_and_non_standard_near_miss():
    ctx = get_bylaw_context("36x58, 2 storey, 3 bedrooms, kitchen, lounge", 36.0, 58.0, 2)
    assert ctx.authority_assumed is True
    assert any("confirm" in a.lower() for a in ctx.assumptions)
    assert any("Non-standard plot" in a for a in ctx.assumptions)

    # Near-miss handling on non-standard 22x50 with impossible 5 bedrooms
    res = solve(
        "LDA 22x50, 2 storey, 5 bedrooms, drawing room, dining, kitchen, TV lounge, car porch",
        22.0,
        50.0,
        storeys=2,
        authority="LDA",
        explore_alternatives=True,
    )
    assert res["success"] is False
    assert res.get("feasible_alternatives") or res.get("suggestions")
