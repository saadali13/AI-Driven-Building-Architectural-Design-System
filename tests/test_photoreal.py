"""AI visualisation (generation/photoreal.py): no network - prompt rules, source picture, cache."""
import os

from PIL import Image

from generation import photoreal


def test_prompt_keeps_geometry_and_removes_annotations():
    p = photoreal.build_prompt("elevation", "spanish villa", 2, "Islamabad")
    assert "2-storey" in p and "Islamabad" in p
    assert "Do not add or remove floors" in p and "no text" in p
    assert "terracotta" in p


def test_finds_elevation_and_3d_and_uses_cache(tmp_path):
    d = str(tmp_path)
    Image.new("RGB", (40, 30), "white").save(os.path.join(d, "x_front_elevation_2d_modern.png"))
    Image.new("RGB", (40, 30), "white").save(os.path.join(d, "x_3d_view_front_right.png"))
    assert photoreal._find_source(d, "elevation").endswith("_front_elevation_2d_modern.png")
    assert photoreal._find_source(d, "3d").endswith("_3d_view_front_right.png")
    # a cached render is returned without calling any model
    import hashlib
    src = photoreal._find_source(d, "elevation")
    prompt = photoreal.build_prompt("elevation", "modern", 2, "")
    h = hashlib.sha1((prompt + str(os.path.getmtime(src)) + os.path.basename(src)).encode()).hexdigest()[:10]
    Image.new("RGB", (4, 4)).save(os.path.join(d, f"photoreal_elevation_{h}.png"))
    r = photoreal.render_photoreal(d, "elevation", style="modern", storeys=2)
    assert r["success"] and r["cached"]


def test_no_picture_gives_a_reason(tmp_path):
    r = photoreal.render_photoreal(str(tmp_path), "elevation")
    assert not r["success"] and r["error"]


def test_cached_only_never_calls_a_model(tmp_path, monkeypatch):
    d = str(tmp_path)
    Image.new("RGB", (40, 30), "white").save(os.path.join(d, "x_front_elevation_2d_modern.png"))
    monkeypatch.setattr(photoreal, "_load_env_file", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model call")),
                        raising=False)
    r = photoreal.render_photoreal(d, "elevation", style="modern", cached_only=True)
    assert not r["success"] and r.get("not_cached")
