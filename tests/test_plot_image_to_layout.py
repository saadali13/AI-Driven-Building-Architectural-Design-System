"""Plot image -> brief sentence -> read_brief -> solver: the layout uses the exact plot sides (vision mocked, no AI call)."""
import base64
import pytest

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 100).decode()


@pytest.mark.parametrize("w,l", [(35, 65), (32.5, 67.5)])
def test_image_dimensions_reach_layout(monkeypatch, w, l):
    for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "DATABASE_URL"):
        monkeypatch.delenv(k, raising=False)
    from generation import prompt_assist as P, gemini_cad_engine as G, program_solver as S
    monkeypatch.setattr(G, "extract_requirements_llm", lambda *a, **k: {"plot_width_ft": 30, "plot_length_ft": 60})
    r = P.read_plot_image(PNG, "image/png", vision=lambda d, m: {"width_ft": l, "length_ft": w, "confidence": "high",
                                                                    "shape": "rectangle"})   # sides given swapped
    assert (r["width_ft"], r["length_ft"]) == (w, l)
    brief = r["brief_sentence"] + "\nDouble storey house, 4 bedrooms with attached baths, kitchen, car porch."
    plot = G.read_brief(brief)["plot"]
    assert (plot["width_ft"], plot["length_ft"], plot["source"]) == (w, l, "prompt")   # wrong AI reading ignored
    lay = S.solve(brief, plot["width_ft"], plot["length_ft"], storeys=2, max_evals=6)
    rooms = [rm for f in lay["floors"] for rm in f["rooms"]]
    assert (lay["plot_width_ft"], lay["plot_length_ft"]) == (w, l)
    assert max(rm["x_ft"] + rm["w_ft"] for rm in rooms) <= w + 0.01
    assert max(rm["y_ft"] + rm["l_ft"] for rm in rooms) <= l + 0.01


def test_area_only_image_is_flagged_as_assumed(monkeypatch):
    from generation import prompt_assist as P
    from generation.brief_parser import read_site
    r = P.read_plot_image(PNG, "image/png", vision=lambda d, m: {"area_text": "1 Kanal", "confidence": "medium"})
    assert r["warnings"] and r["width_ft"] is None
    assert read_site(r["brief_sentence"])["plot_source"] == "marla_typical"
