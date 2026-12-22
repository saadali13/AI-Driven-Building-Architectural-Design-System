"""Society rules used by a design: CDA / Bahria table rows (needs check) instead of guessed defaults, and a report
with the source of every number."""
from generation import program_solver as ps
from generation.rules_applied import secondary_setbacks, report


def test_cda_1_kanal_uses_schedule1_detached_row():
    rows = secondary_setbacks("CDA", 500.0, 50.0, 20.0)
    assert rows["front_setback_ft"]["rule_id"] == "R0324"
    assert {rows["side1_setback_ft"]["value"], rows["side2_setback_ft"]["value"]} == {"5"}
    site = ps.make_site(50, 90, "CDA", "house", 2)
    assert site.bylaw["front"] == 15.0 and site.bylaw["rear"] == 10.0
    assert site.bylaw["side"] == 5.0 and site.bylaw["one_side"] is False
    assert site.ctx.source_quality == "secondary_needs_check"


def test_cda_10_marla_one_side_and_bahria_rows():
    s = ps.make_site(35, 65, "CDA", "house", 2)
    assert s.bylaw["side"] == 4.0 and s.bylaw["one_side"] is True
    b = ps.make_site(35, 65, "BAHRIA_RWP_ISB", "house", 2)
    assert b.bylaw["side"] == 5.0 and b.bylaw["one_side"] is True


def test_report_lists_sources_and_status():
    lay = ps.solve("10 marla 35x65 house in LDA, 3 bedrooms, 2 storeys", 35, 65, storeys=2, authority="LDA",
                   max_evals=30, explore_alternatives=False, verify_options=False)
    assert lay.get("success")
    rep = lay["rules_applied"]
    assert rep["authority"] == "LDA" and rep["items"]
    front = next(i for i in rep["items"] if i["parameter"] == "front_setback_ft")
    assert front["verified"] and front["rule_id"] and front["met"] is True
    assert front["links"].get("official", "").startswith("https://lda.gop.pk")
    again = report(lay)
    assert again["count"] == rep["count"]
