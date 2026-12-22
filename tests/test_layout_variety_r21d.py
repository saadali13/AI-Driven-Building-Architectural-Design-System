"""R21d: Structural layout variety & <=70% ground-floor room adjacency similarity tests."""

import os
import sys
from pathlib import Path

os.environ.setdefault("ARCHAI_LLM_OFF", "1")
os.environ.setdefault("ARCHAI_USE_SQLITE", "1")

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generation.program_solver import (  # noqa: E402
    _gf_adjacency_similarity,
    layout_options,
    solve,
)

SIX_BRIEFS = [
    (
        "5 marla",
        "5 marla 25x45, 2 storey, 2 bedrooms, kitchen, TV lounge, car porch",
        25.0,
        45.0,
        2,
        "LDA",
    ),
    (
        "7 marla",
        "7 marla 30x55, 2 storey, 3 bedrooms, drawing room, TV lounge, kitchen, car porch",
        30.0,
        55.0,
        2,
        "LDA",
    ),
    (
        "10 marla",
        "10 marla 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch",
        35.0,
        65.0,
        2,
        "CDA",
    ),
    (
        "1 kanal",
        "1 kanal 50x90, 2 storey, 5 bedrooms, drawing room, dining, TV lounge, kitchen, dirty kitchen, car porch",
        50.0,
        90.0,
        2,
        "CDA",
    ),
    (
        "corner plot",
        "10 marla corner plot 35x65, 2 storey, dual road access, 3 bedrooms, drawing room, TV lounge, kitchen, car porch",
        35.0,
        65.0,
        2,
        "CDA",
    ),
    (
        "north-facing",
        "10 marla north-facing plot 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch",
        35.0,
        65.0,
        2,
        "CDA",
    ),
]


def _gf_center(lay, substr):
    gf = next((fl for fl in lay.get("floors") or [] if int(fl.get("level", 0)) == 0), {})
    for r in gf.get("rooms") or []:
        if substr in str(r.get("name", "")).upper():
            return round(float(r.get("x_ft", 0.0)) + float(r.get("w_ft", 0.0)) / 2.0, 1)
    return None


def test_six_briefs_structural_variety_and_similarity_limit():
    for label, brief, pw, pl, storeys, auth in SIX_BRIEFS:
        res = layout_options(brief, pw, pl, storeys=storeys, authority=auth)
        assert res["success"] is True, f"{label} failed: {res}"
        opts = res["options"]
        assert 1 <= len(opts) <= 3

        solved = []
        for o in opts:
            vidx = o["variant_index"]
            assert vidx in (0, 1, 2)
            s = solve(brief, pw, pl, storeys=storeys, authority=auth, variant_index=vidx, explore_alternatives=False)
            assert s["success"] is True
            assert s["validation"]["status"] == "PASS"
            solved.append((o["label"], o["concept"]["id"], s))

        sims = []
        for i in range(len(solved)):
            for j in range(i + 1, len(solved)):
                sim = _gf_adjacency_similarity(solved[i][2], solved[j][2])
                sims.append(f"{solved[i][0]} vs {solved[j][0]} = {sim:.1%}")
                assert sim <= 0.70, f"{label}: {solved[i][0]} vs {solved[j][0]} similarity {sim:.3f} > 0.70"

        positions = [
            f"{lbl}({cid}): stair_x={_gf_center(s, 'STAIR')}, kitchen_x={_gf_center(s, 'KITCHEN')}, porch_x={_gf_center(s, 'PORCH')}"
            for lbl, cid, s in solved
        ]
        print(f"[R21d] {label}: count={len(opts)} | " + " | ".join(sims or ["single option"]) + " || " + " ; ".join(positions))
        if len(opts) < 3:
            assert "note" in res


def test_no_padding_when_similarity_threshold_strict():
    res = layout_options(
        "10 marla 35x65, 2 storey, 4 bedrooms, drawing room, TV lounge, kitchen, car porch",
        35.0,
        65.0,
        storeys=2,
        authority="CDA",
        max_similarity=0.05,
    )
    assert res["success"] is True
    assert len(res["options"]) == 1
    assert "note" in res
