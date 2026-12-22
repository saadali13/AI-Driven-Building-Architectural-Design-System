from generation.gemini_cad_engine import plain_problems


def test_engine_messages_become_plain_sentences():
    out = plain_problems([
        "Ground Floor (Level 0): gf_tv_lounge (TV LOUNGE) touches CAR PORCH for 3.5 ft and its door takes that wall - no window fits",
        "furniture not placed because the layout already has errors",
        "Ground Floor (Level 0): [R0076 LDA Clause 5.2.2(a)(ii), p.34, verified_quote] gf_kitchen (KITCHEN) area 39.0 sq ft "
        "is below statutory minimum 50 sq ft"])
    assert out[0].startswith("The TV Lounge would get no window") and "3.5 ft" in out[0]
    assert out[1] == "The Kitchen would be 39 sq ft, under the 50 sq ft legal minimum."
    assert len(out) == 2 and not any("gf_" in x or "Level 0" in x for x in out)
