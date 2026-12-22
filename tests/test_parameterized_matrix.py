"""
Parameterized Architectural Test Matrix across Plot Sizes, Authorities, and Storeys.
Validates that the ArchiCraft pipeline behaves completely generically without plot-specific hardcoding.
"""

import pytest
import re
import ast
from pathlib import Path
from generation.rag.hybrid_rag import get_bylaw_context, resolve_authority_and_city
from generation.feasibility_engine import FeasibilityEngine
from generation.stair_solver import StairSolver
from generation.structural_gate import StructuralQualityGate

TEST_CASES = [
    # (name, plot_w, plot_l, authority, city, storeys, beds, baths)
    ("3 Marla LDA", 20.0, 33.75, "LDA", "Lahore", 2, 3, 3),
    ("5 Marla LDA", 25.0, 45.0, "LDA", "Lahore", 2, 4, 4),
    ("7 Marla LDA", 30.0, 52.5, "LDA", "Lahore", 2, 4, 4),
    ("8 Marla RDA", 30.0, 60.0, "RDA", "Rawalpindi", 2, 4, 4),
    ("10 Marla LDA", 35.0, 65.0, "LDA", "Lahore", 2, 4, 5),
    ("10 Marla CDA", 35.0, 65.0, "CDA", "Islamabad", 2, 4, 4),
    ("12 Marla DHA Lahore", 40.0, 67.5, "DHA_LAHORE", "Lahore", 2, 5, 5),
    ("1 Kanal LDA", 50.0, 90.0, "LDA", "Lahore", 2, 5, 6),
    ("1 Kanal DHA Islamabad", 50.0, 90.0, "DHA_ISB_RWP", "Islamabad", 2, 5, 5),
    ("2 Kanal LDA", 75.0, 120.0, "LDA", "Lahore", 2, 6, 7),
    ("Non-standard 22x48 Bahria", 22.0, 48.0, "BAHRIA_RWP_ISB", "Rawalpindi", 1, 2, 2),
    ("Non-standard 28x50 RDA", 28.0, 50.0, "RDA", "Rawalpindi", 2, 3, 3),
    ("Non-standard 38x72 CDA 3-Storey", 38.0, 72.0, "CDA", "Islamabad", 3, 5, 5),
]


@pytest.mark.parametrize("name,plot_w,plot_l,authority,city,storeys,beds,baths", TEST_CASES)
def test_parameterized_bylaw_and_feasibility(name, plot_w, plot_l, authority, city, storeys, beds, baths):
    """Verifies that every plot dimension and authority pair resolves bylaws and produces feasible budgets."""
    brief = f"{name}: {plot_w:.0f}x{plot_l:.0f} ft plot in {city} under {authority} with {beds} beds and {baths} baths. Adjust as needed."
    
    ctx = get_bylaw_context(
        brief=brief,
        plot_w=plot_w,
        plot_l=plot_l,
        floors=storeys,
        city=city,
        authority=authority,
    )
    
    assert ctx is not None
    assert ctx.authority == authority
    assert ctx.front_setback_ft > 0
    assert ctx.max_ground_coverage_pct > 0
    
    # Evaluate feasibility
    feas = FeasibilityEngine.evaluate(
        brief=brief,
        plot_w=plot_w,
        plot_l=plot_l,
        storeys=storeys,
        bylaw_context=ctx,
        auto_adjust=True,
    )
    
    assert feas.is_feasible is True
    assert feas.buildable_width_ft > 0
    assert feas.buildable_length_ft > 0
    assert feas.buildable_area_sqft > 0
    
    # Check stair specs
    stair = feas.stair_specs
    if authority == "CDA":
        assert stair["flight_width_ft"] >= 3.25
    else:
        assert stair["flight_width_ft"] >= 3.5
    assert stair["riser_height_in"] <= 7.5
    assert stair["tread_depth_in"] >= 10.0


def test_no_hardcoded_plot_magic_numbers_in_logic():
    """Audits core logic modules to prevent hardcoded plot size checks from creeping in."""
    target_files = [
        Path("generation/feasibility_engine.py"),
        Path("generation/stair_solver.py"),
        Path("generation/structural_gate.py"),
    ]
    
    # Forbidden patterns: checks like `plot_w <= 25`, `plot_w == 35`, `plot_w == 50`, `plot_l == 45`
    forbidden_patterns = [
        re.compile(r"plot_w\s*<=\s*25(\.5)?\b"),
        re.compile(r"plot_w\s*==\s*(25|35|50)\b"),
        re.compile(r"plot_l\s*==\s*(45|65|90)\b"),
        re.compile(r"plot_area\s*<=\s*1500\b"),
        re.compile(r"plot_area\s*<\s*3000\b"),
    ]
    
    for tf in target_files:
        assert tf.exists(), f"File {tf} does not exist"
        with open(tf, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                clean_line = line.split("#")[0].strip()
                for pattern in forbidden_patterns:
                    match = pattern.search(clean_line)
                    assert match is None, (
                        f"Found forbidden hardcoded plot check '{match.group(0)}' in {tf.name}:{line_no}:\n"
                        f"  {line.strip()}"
                    )


class ConditionalPlotHardcodingASTVisitor(ast.NodeVisitor):
    """AST scanner inspecting all conditionals and arithmetic expressions for literal plot dimensions, area thresholds, and marla factors."""
    FORBIDDEN_LITERALS = {25, 25.0, 25.5, 35, 35.0, 45, 45.0, 50, 50.0, 65, 65.0, 90, 90.0, 225, 225.0, 250, 250.0, 600, 600.0, 1125, 2250, 4500}
    TARGET_VAR_NAMES = {
        "plot_w", "plot_width", "plot_width_ft", "plot_l", "plot_length", "plot_length_ft",
        "pw", "pl", "marla", "plot_marla", "build_area", "buildable_area", "plot_area", "area", "area_sqft",
        "covered_area", "floor_cov", "rem_front_w", "frontage", "build_w", "build_l"
    }

    def __init__(self):
        self.violations = []

    def visit_If(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def visit_While(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def visit_IfExp(self, node):
        self._check_test_expression(node.test)
        self.generic_visit(node)

    def visit_BinOp(self, node):
        left_names = {n.id for n in ast.walk(node.left) if isinstance(n, ast.Name)}
        right_names = {n.id for n in ast.walk(node.right) if isinstance(n, ast.Name)}
        all_names = left_names | right_names
        matched_vars = all_names & self.TARGET_VAR_NAMES
        if matched_vars:
            constants = {n.value for n in ast.walk(node) if isinstance(n, ast.Constant)}
            bad_literals = {c for c in constants if isinstance(c, (int, float)) and c in self.FORBIDDEN_LITERALS}
            if bad_literals:
                self.violations.append((node.lineno, f"Literal {bad_literals} used in arithmetic with {matched_vars}"))
        self.generic_visit(node)

    def _check_test_expression(self, test_node):
        if isinstance(test_node, ast.Compare):
            left_names = {n.id for n in ast.walk(test_node.left) if isinstance(n, ast.Name)}
            comp_names = {n.id for comp in test_node.comparators for n in ast.walk(comp) if isinstance(n, ast.Name)}
            all_names = left_names | comp_names

            matched_vars = all_names & self.TARGET_VAR_NAMES
            if matched_vars:
                constants = {n.value for n in ast.walk(test_node) if isinstance(n, ast.Constant)}
                bad_literals = constants & self.FORBIDDEN_LITERALS
                area_vars = matched_vars & {"build_area", "buildable_area", "plot_area", "covered_area"}
                if area_vars:
                    area_constants = {c for c in constants if isinstance(c, (int, float)) and c >= 100.0}
                    bad_literals |= area_constants

                if bad_literals:
                    self.violations.append((test_node.lineno, f"Literal {bad_literals} compared with {matched_vars} in conditional"))


def test_ast_hardcoding_scanner_on_codebase():
    """Scans all generation modules and api_server.py using AST to assert zero conditional plot hardcoding or arithmetic literals."""
    import glob
    target_files = glob.glob("generation/**/*.py", recursive=True) + ["api_server.py"]
    all_violations = {}

    for f in target_files:
        with open(f, "r", encoding="utf-8") as fp:
            tree = ast.parse(fp.read(), filename=f)
            visitor = ConditionalPlotHardcodingASTVisitor()
            visitor.visit(tree)
            if visitor.violations:
                all_violations[f] = visitor.violations

    assert not all_violations, f"Found AST conditional/arithmetic plot hardcoding: {all_violations}"


def test_ast_hardcoding_scanner_catches_deliberate_bad_example():
    """Demonstrates that the AST hardcoding scanner correctly catches bad conditionals."""
    bad_code = """
def bad_check(plot_w, plot_length, build_area, rem_front_w):
    if plot_w <= 25.0:
        return 'compact'
    elif plot_length == 45:
        return 'standard'
    elif build_area < 600.0:
        return 'small_footprint'
    elif rem_front_w < 35.0:
        return 'narrow_frontage'
    return 'large'
"""
    tree = ast.parse(bad_code)
    visitor = ConditionalPlotHardcodingASTVisitor()
    visitor.visit(tree)
    assert len(visitor.violations) == 4, f"Expected 4 violations, got: {visitor.violations}"
    assert any("25" in v[1] for v in visitor.violations)
    assert any("45" in v[1] for v in visitor.violations)
    assert any("600" in v[1] for v in visitor.violations)
    assert any("35" in v[1] for v in visitor.violations)


def test_ast_hardcoding_scanner_catches_deliberate_bad_example_arithmetic():
    """Demonstrates that the AST scanner correctly catches hardcoded plot literals in arithmetic expressions."""
    bad_arithmetic_code = """
def bad_calc(area_sqft, marla, plot_w):
    m = area_sqft / 225.0
    w = plot_w + 35.0
    sqft = marla * 250.0
    return m, w, sqft
"""
    tree = ast.parse(bad_arithmetic_code)
    visitor = ConditionalPlotHardcodingASTVisitor()
    visitor.visit(tree)
    assert len(visitor.violations) == 3, f"Expected 3 arithmetic violations, got: {visitor.violations}"
    assert any("225" in v[1] for v in visitor.violations)
    assert any("35" in v[1] for v in visitor.violations)
    assert any("250" in v[1] for v in visitor.violations)


def test_plot_bracket_fallback_advisory_message():
    """Validates that discrete plot-bracket fallback notes 'nearest band used, not an exact rule'."""
    from generation.rag.rule_retriever import RuleRetriever
    from generation.rag.hybrid_rag import get_bylaw_context

    # Case 1: 12 Marla in DHA Lahore (discrete statutory bands are 5, 10, 20 Marla)
    rules, citations, conflicts, warnings = RuleRetriever.query_rules("DHA_LAHORE", 12.0)
    assert any("nearest band used, not an exact rule" in w for w in warnings), f"Warnings missing fallback note: {warnings}"
    fallback_cits = [c for c in citations if "nearest band used, not an exact rule" in c.clause]
    assert len(fallback_cits) > 0, "Expected citation with nearest band fallback note"

    # Case 2: Full bylaw context citation block formatting
    ctx = get_bylaw_context(brief="12 Marla house in DHA Lahore", plot_w=40.0, plot_l=67.5, authority="DHA_LAHORE")
    cit_block = ctx.get_citation_block()
    assert "nearest band used, not an exact rule" in cit_block, f"Citation block missing advisory: {cit_block}"


def test_cda_habitable_room_width_penalty_and_rejection():
    """Validates Item 1: CDA habitable room width standard is 9.0 ft; 8.0-9.0 ft emits compounding penalty warning; <8.0 ft fails."""
    from generation.plan_geometry_engine import validate_floor

    # Room with 8.5 ft width (CDA penalty zone)
    rooms_warn = [
        {"id": "rm_bed_1", "name": "MASTER BEDROOM", "category": "bedroom", "x_ft": 5.0, "y_ft": 10.0, "w_ft": 8.5, "l_ft": 14.0},
        {"id": "rm_lounge", "name": "TV LOUNGE", "category": "lounge", "x_ft": 5.0, "y_ft": 24.0, "w_ft": 12.0, "l_ft": 14.0},
    ]
    issues_warn = validate_floor(rooms=rooms_warn, doors=[], windows=[], furniture=[], plot_w=30.0, plot_l=60.0, front_sb=10.0, rear_sb=5.0, level=0, side_sb=0.0, bylaw_context={"authority": "CDA"})
    warns = [i for i in issues_warn if i.get("code") == "MIN_ROOM_WIDTH"]
    assert len(warns) == 1, f"Expected 1 MIN_ROOM_WIDTH warning for 8.5 ft in CDA, got: {warns}"
    assert warns[0]["level"] == "warning"
    assert "allowed with compounding penalty" in warns[0]["message"]
    assert "CDA Schedule-2, p.55" in warns[0]["message"]

    # Room with 7.5 ft width (< 8.0 ft: statutory rejection)
    rooms_fail = [
        {"id": "rm_bed_1", "name": "MASTER BEDROOM", "category": "bedroom", "x_ft": 5.0, "y_ft": 10.0, "w_ft": 7.5, "l_ft": 14.0},
    ]
    issues_fail = validate_floor(rooms=rooms_fail, doors=[], windows=[], furniture=[], plot_w=30.0, plot_l=60.0, front_sb=10.0, rear_sb=5.0, level=0, side_sb=0.0, bylaw_context={"authority": "CDA"})
    errors = [i for i in issues_fail if i.get("code") == "MIN_ROOM_WIDTH"]
    assert len(errors) == 1, f"Expected 1 MIN_ROOM_WIDTH error for 7.5 ft in CDA, got: {errors}"
    assert errors[0]["level"] == "error"
    assert "below absolute penalty threshold 8.0 ft" in errors[0]["message"]


def test_excessive_bath_area_cap_on_1_kanal():
    """Validates Item 11: Bath area cap replaces 8% plot area with 12.0% floor covered area (engineering default, unverified)."""
    from generation.plan_geometry_engine import validate_floor

    # 1 Kanal: 50x90 plot. Total covered floor area = 1510 sq ft.
    # Bath of 210 sq ft is 13.9% of covered area (> 12% and > 120 sq ft) -> should trigger warning.
    rooms_oversized_bath = [
        {"id": "rm_bed_1", "name": "MASTER BED", "category": "bedroom", "x_ft": 5.0, "y_ft": 10.0, "w_ft": 20.0, "l_ft": 25.0}, # 500 sq ft
        {"id": "rm_lounge", "name": "MAIN LOUNGE", "category": "lounge", "x_ft": 5.0, "y_ft": 35.0, "w_ft": 25.0, "l_ft": 32.0}, # 800 sq ft
        {"id": "rm_bath_huge", "name": "MASTER BATH", "category": "bath", "x_ft": 30.0, "y_ft": 10.0, "w_ft": 14.0, "l_ft": 15.0}, # 210 sq ft
    ]
    issues = validate_floor(rooms=rooms_oversized_bath, doors=[], windows=[], furniture=[], plot_w=50.0, plot_l=90.0, front_sb=15.0, rear_sb=10.0, level=0, side_sb=0.0, bylaw_context={"authority": "LDA"})
    bath_issues = [i for i in issues if i.get("code") == "EXCESSIVE_BATH_AREA"]
    assert len(bath_issues) == 1, f"Expected 1 EXCESSIVE_BATH_AREA warning, got: {bath_issues}"
    assert "12.0%" in bath_issues[0]["message"]
    assert "engineering default, unverified" in bath_issues[0]["message"]

    # Normal 60 sq ft bathroom (6x10) should not trigger excessive warning
    rooms_normal_bath = [
        {"id": "rm_bed_1", "name": "MASTER BED", "category": "bedroom", "x_ft": 5.0, "y_ft": 10.0, "w_ft": 20.0, "l_ft": 25.0},
        {"id": "rm_lounge", "name": "MAIN LOUNGE", "category": "lounge", "x_ft": 5.0, "y_ft": 35.0, "w_ft": 25.0, "l_ft": 32.0},
        {"id": "rm_bath_normal", "name": "MASTER BATH", "category": "bath", "x_ft": 30.0, "y_ft": 10.0, "w_ft": 6.0, "l_ft": 10.0}, # 60 sq ft
    ]
    issues_norm = validate_floor(rooms=rooms_normal_bath, doors=[], windows=[], furniture=[], plot_w=50.0, plot_l=90.0, front_sb=15.0, rear_sb=10.0, level=0, side_sb=0.0, bylaw_context={"authority": "LDA"})
    bath_norm_issues = [i for i in issues_norm if i.get("code") == "EXCESSIVE_BATH_AREA"]
    assert len(bath_norm_issues) == 0, f"Expected 0 EXCESSIVE_BATH_AREA for normal bath, got: {bath_norm_issues}"


