"""
tests/test_cost_data_estimates.py: Unit tests for data-driven cost estimation engine.
Verifies data loading, regional city factors, exact source IDs, and BOQ arithmetic.
"""

import os
import pytest
from generation.cost_data_engine import CostDataEngine, REGIONAL_CITY_FACTORS

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_cost_data_engine_loading():
    """Verify costs and quantity factors load from data/d4_costs and data/d5_boq."""
    engine = CostDataEngine.get_instance()
    assert len(engine.costs_by_id) >= 80, "Must load all published cost rows"
    assert len(engine.factors_by_id) >= 60, "Must load all engineering BOQ factors"
    assert "cost_001" in engine.costs_by_id
    assert "cost_039" in engine.costs_by_id
    assert "cost_040" in engine.costs_by_id
    assert "qf_001" in engine.factors_by_id
    assert "qf_010" in engine.factors_by_id


def test_regional_city_factors():
    """Verify mandated regional city multipliers."""
    engine = CostDataEngine.get_instance()
    assert engine.get_city_factor("Lahore") == 1.00
    assert engine.get_city_factor("Islamabad") == 1.05
    assert engine.get_city_factor("Karachi") == 1.02
    assert engine.get_city_factor("Rawalpindi") == 1.05


def test_boq_arithmetic_and_source_ids_lahore():
    """Verify arithmetic precision, line totals, and source row IDs for Lahore."""
    engine = CostDataEngine.get_instance()
    res = engine.estimate_cost(
        covered_area_sqft=3650.0,
        floors=2,
        bedrooms=4,
        bathrooms=4,
        city="Lahore",
        quality_tier="standard",
        contingency_percent=7.5,
    )

    items = res["line_items"]
    totals = res["totals"]
    params = res["parameters"]

    assert params["city_factor"] == 1.00
    assert len(items) == 7

    # Check each item has verified source row citations
    for it in items:
        assert it["source_cost_id"].startswith("cost_")
        assert it["source_factor_id"] != ""
        assert it["line_total_pkr"] == round(it["quantity"] * it["adjusted_rate_pkr"])

    # Verify specific items
    brick_item = next(it for it in items if it["id"] == "bricks")
    assert brick_item["source_cost_id"] == "cost_041"
    assert brick_item["source_factor_id"] == "qf_010"
    assert brick_item["quantity"] == round(3650 * 16.5)

    steel_item = next(it for it in items if it["id"] == "steel")
    assert steel_item["source_cost_id"] == "cost_040"
    assert steel_item["source_factor_id"] == "qf_020"
    assert steel_item["quantity"] == round(3650 * 0.00385, 2)

    # Check subtotal and grand total arithmetic
    computed_subtotal = sum(it["line_total_pkr"] for it in items)
    assert totals["subtotal_pkr"] == computed_subtotal

    expected_contingency = round(computed_subtotal * 0.075)
    assert totals["contingency_pkr"] == expected_contingency
    assert totals["grand_total_pkr"] == computed_subtotal + expected_contingency
    assert totals["cost_per_sqft_pkr"] == round(totals["grand_total_pkr"] / 3650.0, 2)


def test_regional_scaling_islamabad_vs_lahore():
    """Verify that Islamabad rates scale by 1.05x compared to Lahore."""
    engine = CostDataEngine.get_instance()
    res_lhe = engine.estimate_cost(covered_area_sqft=2000.0, city="Lahore")
    res_isb = engine.estimate_cost(covered_area_sqft=2000.0, city="Islamabad")

    subtotal_lhe = res_lhe["totals"]["subtotal_pkr"]
    subtotal_isb = res_isb["totals"]["subtotal_pkr"]

    ratio = subtotal_isb / subtotal_lhe
    assert 1.04 <= ratio <= 1.06, f"Islamabad should scale by approximately 1.05x (got {ratio:.4f})"
