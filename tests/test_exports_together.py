"""Downloads made at the same moment: every file is whole, and the pages are not all held in memory (27 Dec 2026: a few people
pressing Download together took 3.4 GB and stopped the server, and some PDFs came out broken)."""
import threading

import pytest

PIL = pytest.importorskip("PIL.Image")
from generation import design_export as dx  # noqa: E402


@pytest.fixture
def design(tmp_path):
    for n in ("x_ground_floor_plan.png", "x_first_floor_plan.png", "x_front_elevation_2d.png"):
        PIL.new("RGB", (900, 600), "white").save(tmp_path / n)
    return tmp_path, {"project_title": "T", "plot_width_ft": 35, "plot_length_ft": 65, "floors": []}


def test_many_pdfs_at_once_are_all_whole(design, monkeypatch):
    d, layout = design
    monkeypatch.setattr(dx, "_plan_images", lambda p, furn: [] if furn else sorted(str(x) for x in d.glob("*_plan.png")))
    out, got, bad = str(d / "set.pdf"), [], []

    def one():
        try:
            got.append(dx.exported(lambda t: dx.export_pdf(str(d), layout, t, watermark=True), out))
        except Exception as e:  # noqa: BLE001
            bad.append(repr(e))
    ts = [threading.Thread(target=one) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not bad and len(got) == 6
    assert all(g[:5] == b"%PDF-" and b"%%EOF" in g[-64:] and g.count(b"/Type /Page\n") + g.count(b"/Type /Page/") + g.count(b"/Type /Page ") >= 4 for g in got)
    assert [p.name for p in d.glob("*.pdf")] == ["set.pdf"]        # nothing half-made is left behind
