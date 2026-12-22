"""Refine with another society: same layout when its setbacks allow it, said plainly when they are the same."""
import pytest

from generation import layout_editor as le
from generation import program_solver as ps


def test_authority_request_reads_messages():
    assert le.authority_request("apply CDA setbacks") == "CDA"
    assert le.authority_request("same layout but use DHA Lahore rules") == "DHA_LAHORE"
    assert le.authority_request("change society to bahria") == "BAHRIA_RWP_ISB"
    assert le.authority_request("make the kitchen bigger") is None
    assert le.authority_request("which society is this?") is None


@pytest.fixture(scope="module")
def lda_design():
    lay = ps.solve("10 marla 35x65 house in LDA, 3 bedrooms, 2 storeys", 35, 65, storeys=2, authority="LDA",
                   max_evals=30, explore_alternatives=False, verify_options=False)
    assert lay.get("success")
    return lay


def test_same_setbacks_keep_layout_and_say_so(lda_design):
    res = le.edit(lda_design, "apply RDA setbacks")        # RDA = LDA for 35x65: 10 / 7 / 5 one side
    assert res["status"] == "APPLIED"
    assert res["same_setbacks"] is True
    assert "same setbacks" in res["summary"]
    assert res["layout"]["authority"] == "RDA"
    rooms = lambda lay: sorted((r["name"], r["x_ft"], r["y_ft"]) for f in lay["floors"] for r in f["rooms"])
    assert rooms(res["layout"]) == rooms(lda_design)


def test_same_authority_is_asked(lda_design):
    res = le.edit(lda_design, "apply LDA rules")
    assert res["status"] == "NEEDS_USER_CHOICE"


def test_smaller_house_on_bigger_plot_with_own_setback():
    b = "10 marla plot 35x65 in LDA, but build only a 5 marla house, front setback 15 ft, rest of the plot lawn, 3 bedrooms, 2 storeys"
    lay = ps.solve(b, 35, 65, storeys=2, authority="LDA", max_evals=30, explore_alternatives=False, verify_options=False)
    assert lay.get("success")
    m = lay["site_plan"]["measured"]
    assert m["front"] >= 15.0 - 0.3
    assert m["footprint_sqft"] >= 1125 * 0.85
    assert lay["program"]["cars"] >= 1          # "only a 5 marla house" limits the size, not the room list
