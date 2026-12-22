"""Prompt improvement and plot-image reading (generation/prompt_assist.py). No network: readers are stubbed."""
import base64

from generation import prompt_assist as P


def fake_read(prompt):
    """A tiny stand-in for read_brief: understands '35x65', 'N storey', 'N bedrooms' (a total), 'porch'."""
    import re
    t = prompt.lower()
    m = re.search(r"(\d+)x(\d+)", t)
    beds = re.search(r"(\d+)\s+bedrooms(?!\s*on)", t)
    total = re.search(r"(\d+) bedrooms:", t)
    return {"plot": {"width_ft": float(m.group(1)), "length_ft": float(m.group(2)), "marla": 10.0} if m else {},
            "storeys": 2 if "2 storey" in t else None, "style": None, "conflicts": [], "not_stated": [],
            "requirements": {"bedrooms": int((total or beds).group(1)) if (total or beds) else 0,
                             "cars_stated": "porch" in t, "cars": 2 if "2-car" in t else 1, "kitchen_stated": "kitchen" in t}}


PROMPT = ("10 marla house 35x65, 2 storey for joint family, 2 ground floor bedrooms for parents, "
          "3 first floor bedrooms, 2 kitchens, separate lounge per floor, 2-car porch")


def test_reports_what_was_not_understood_and_suggests_total():
    r = P.improve_prompt(PROMPT, read=fake_read)
    st = {c["text"]: c["status"] for c in r["clauses"]}
    assert st["3 first floor bedrooms"] == "not_understood"
    assert st["2 kitchens"] == "partly" and st["separate lounge per floor"] == "partly"
    assert "5 bedrooms: 2 on ground floor, 3 on first floor" in r["suggested_prompt"]
    assert r["understood_after"] > r["understood_before"]
    assert any(q["topic"] == "location" for q in r["questions"])
    assert any("LDA Lahore" in a for a in r["assumptions"])


def test_suggestion_never_adds_numbers_or_places():
    r = P.improve_prompt(PROMPT, read=fake_read, ai_call=lambda _p: '{"prompt": "1 kanal house 50x90 in DHA Lahore"}')
    assert r["ai_rewrite_rejected"] and "DHA Lahore" not in (r["suggested_prompt"] or "")
    ok = P.improve_prompt("10 marla house 35x65, 2 storey, 4 bedrooms, porch", read=fake_read,
                          ai_call=lambda _p: '{"prompt": "10 marla house 35x65. 2 storey. 4 bedrooms. Car porch."}')
    assert ok["suggested_source"] in ("ai_rewrite_checked", "unchanged", "your_words_grouped")
    assert P._adds_facts("5 marla 25x45", "5 marla 25x45 with 3 bedrooms") == ["number 3"]


def test_vague_prompt_gets_questions_not_a_fake_suggestion():
    r = P.improve_prompt("house with nice vibes and lots of light", read=fake_read)
    assert r["suggested_prompt"] is None and r["clauses"][0]["status"] == "not_understood"
    assert {q["topic"] for q in r["questions"]} >= {"plot", "bedrooms", "storeys"}
    assert not P.improve_prompt("hi", read=fake_read)["success"]


PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 64).decode()


def test_plot_image_values_sentence_and_warnings():
    raw = {"document_type": "allotment_letter", "width_ft": 65, "length_ft": 35, "shape": "rectangle",
           "area_text": "10 Marla", "facing": "north", "corner": True, "society": "DHA Phase 6", "city": "Lahore",
           "evidence": [{"field": "width_ft", "text": "35' x 65'"}], "confidence": "high"}
    r = P.read_plot_image(PNG, "image/png", vision=lambda d, m: raw)
    assert r["success"] and (r["width_ft"], r["length_ft"]) == (35.0, 65.0)          # frontage = shorter side
    assert r["brief_sentence"].startswith("Plot 35x65 ft") and "corner plot" in r["brief_sentence"]
    assert r["stored"] is False and not r["warnings"]
    irr = P.read_plot_image(PNG, "image/png", vision=lambda d, m: dict(raw, shape="irregular", confidence="low"))
    assert len(irr["warnings"]) == 2


def test_plot_image_rejects_bad_files_and_explains_offline():
    assert P.read_plot_image(PNG, "image/gif")["status"] == 422
    assert P.read_plot_image(base64.b64encode(b"%PDF-1.4").decode(), "image/png")["status"] == 422   # content mismatch
    assert P.read_plot_image("@@@", "image/png")["status"] == 422

    def offline(d, m):
        raise RuntimeError("no_key")
    r = P.read_plot_image(PNG, "image/png", vision=offline)
    assert r["status"] == 503 and "type the plot size" in r["error"]


def test_nonsense_values_are_dropped():
    r = P.read_plot_image(PNG, "image/png", vision=lambda d, m: {"width_ft": 2, "length_ft": 99999, "facing": "up"})
    assert r["width_ft"] is None and r["length_ft"] is None and r["facing"] is None and r["warnings"]
