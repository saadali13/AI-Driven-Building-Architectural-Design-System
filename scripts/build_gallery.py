"""Rebuilds the website gallery (frontend-v2/public/gallery) from the CURRENT engine.
    python scripts/build_gallery.py [5m 7m 10m 1k]
No Gemini calls: the band solver plans the house, then the normal render package draws it.
The old pictures are copied to _backup_archive/2026-12-06_gallery/gallery_old/ first. Writes manifest.json and the style pictures of the
New Design page (frontend-v2/public/styles).
All pictures of a house come from ONE layout in one run. An AI picture (photo_3d / photo_elevation) made from an earlier
layout no longer shows the same house, so its link is dropped here; scripts/photoreal_gallery.py makes new ones."""
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
import matplotlib  # noqa: E402
matplotlib.use("Agg")

ITEMS = [
    ("3m", "3 Marla", "3_marla", 20, 35, "LDA", "modern minimal white", "Modern Minimal White",
     "A 3 marla (20x35 ft) house, 2 storeys, 2 bedrooms with attached baths, TV lounge, kitchen, no car porch, "
     "modern minimal white style, in LDA Lahore", "Lahore (LDA) · 2 storey · 2 bed"),
    ("5m", "5 Marla", "5_marla", 25, 45, "CDA", "modern minimal white", "Modern Minimal White",
     "A 5 marla (25x45 ft) house, 2 storeys, 3 bedrooms with attached baths, TV lounge, kitchen, 1-car porch, "
     "modern minimal white style, in CDA Islamabad", "Islamabad (CDA) · 2 storey · 3 bed"),
    ("7m", "7 Marla", "7_marla", 30, 55, "LDA", "spanish villa", "Spanish Revival Villa",
     "A 7 marla (30x55 ft) house, 2 storeys, 4 bedrooms with attached baths, drawing room, TV lounge, kitchen, "
     "1-car porch, Spanish villa style, in LDA Lahore", "Lahore (LDA) · 2 storey · 4 bed"),
    ("8m", "8 Marla", "8_marla", 30, 60, "Bahria Town", "traditional brick vernacular", "Traditional Brick Vernacular",
     "An 8 marla (30x60 ft) house, 2 storeys, 4 bedrooms with attached baths, drawing room, TV lounge, kitchen, "
     "1-car porch, traditional exposed brick style, in Bahria Town Lahore", "Bahria Town Lahore · 2 storey · 4 bed"),
    ("10m", "10 Marla", "10_marla", 35, 65, "DHA", "modern box frame", "Modern Box-Frame",
     "A 10 marla (35x65 ft) house, 2 storeys, 4 bedrooms with attached baths, drawing room, TV lounge, "
     "kitchen, 2-car porch, modern style, in DHA Islamabad", "DHA Islamabad · 2 storey · 4 bed"),
    ("12m", "12 Marla", "12_marla", 40, 68, "Bahria Town", "modern stone and wood", "Modern Stone & Wood",
     "A 12 marla (40x68 ft) house, 2 storeys, 4 bedrooms with attached baths, drawing room, TV lounge, kitchen, "
     "2-car porch, modern stone and wood style, in Bahria Town Rawalpindi", "Bahria Town · 2 storey · 4 bed"),
    ("1k", "1 Kanal", "1_kanal", 50, 90, "CDA", "pakistani classic", "Pakistani Classic",
     "A 1 kanal (50x90 ft) house, 2 storeys, 5 bedrooms with attached baths, drawing room, dining room, TV lounge, "
     "kitchen, 2-car porch, servant quarter, Pakistani classic style, in CDA Islamabad",
     "Islamabad (CDA) · 2 storey · 5 bed"),
    ("1kc", "1 Kanal", "1_kanal_classical", 50, 90, "Bahria Town", "spanish mediterranean", "Spanish Mediterranean",
     "A 1 kanal (50x90 ft) house, 2 storeys, 5 bedrooms with attached baths, drawing room, dining room, TV lounge, "
     "kitchen, 2-car porch, Spanish Mediterranean style, in Bahria Town Rawalpindi", "Bahria Town · 2 storey · 5 bed"),
    ("2k", "2 Kanal", "2_kanal", 75, 120, "DHA", "tropical modern", "Tropical Modern",
     "A 2 kanal (75x120 ft) house, 2 storeys, 6 bedrooms with attached baths, drawing room, dining room, family "
     "lounge, kitchen, home office, gym, 3-car porch, servant quarter, tropical modern style, in DHA Lahore",
     "DHA Lahore · 2 storey · 6 bed"),
    ("10mc", "10 Marla corner", "10_marla_corner", 35, 65, "LDA", "modern stone and wood", "Modern Stone & Wood",
     "A 10 marla (35x65 ft) corner plot house, link road on the left side, 2 storeys, 4 bedrooms with attached baths, drawing room, "
     "TV lounge, kitchen, 1-car porch, modern stone and wood style, in LDA Lahore", "Lahore (LDA) · corner plot · 4 bed"),
    ("10ms", "10 Marla single storey", "10_marla_single", 35, 65, "LDA", "modern box frame", "Modern Box-Frame",
     "A 10 marla (35x65 ft) house, single storey, 2 bedrooms with attached baths, drawing room, TV lounge, kitchen, "
     "1-car porch, modern style, in LDA Lahore", "Lahore (LDA) · single storey · 2 bed"),
]


# gallery house -> style id on the New Design page (frontend-v2/src/features/homeowner/briefText.ts)
STYLE_PICTURE = {"5m": "minimal", "7m": "spanish", "8m": "brick", "10m": "boxframe", "12m": "stonewood",
                 "1k": "classic", "1kc": "mediterranean", "2k": "tropical"}


def main(only):
    from PIL import Image
    import generation.gemini_cad_engine as g
    from generation.program_solver import solve
    gal = os.path.join(ROOT, "frontend-v2", "public", "gallery")
    bak = os.path.join(ROOT, "_backup_archive", "2026-12-06_gallery", "gallery_old")
    if not os.path.exists(bak):
        shutil.copytree(gal, bak)
    out_root = os.path.join(ROOT, "_backup_archive", "2026-12-06_gallery", "gallery_build")
    os.makedirs(out_root, exist_ok=True)
    man_path = os.path.join(gal, "manifest.json")
    manifest = json.load(open(man_path, encoding="utf-8"))
    by_id = {it["id"]: it for it in manifest["items"]}
    for key, plot, iid, W, L, auth, style, style_name, brief, summary in ITEMS:
        if only and key not in only:
            continue
        t = time.time()
        lay = solve(brief, W, L, None, auth, style=style)
        if not lay.get("success"):
            print(key, "NOT BUILT:", lay.get("problems"))
            continue
        from generation import angle_planner
        link = angle_planner.corner_house(lay)
        if link:                                          # as the site does: the corner room looks at both roads
            lay = angle_planner.apply(lay, "angle")
        pid = f"gallery_{key}"
        pkg = g.render_design_package(lay, style, pid, out_root=out_root)
        imgs = pkg["images"]
        d = os.path.join(gal, key)
        os.makedirs(d, exist_ok=True)
        pick = {"plan": imgs.get("ground_furnishing"), "plan_first": imgs.get("first_furnishing"),
                "elevation": imgs.get("elevation"), "3d_front_right": imgs.get("view3d_front_right"),
                "3d_front_left": imgs.get("view3d_front_left")}
        for name, web in pick.items():
            if not web:
                continue
            src = os.path.join(pkg["proj_dir"], os.path.basename(web))
            im = Image.open(src).convert("RGB")
            if name.startswith("3d_"):     # drop the white title strip under the 3D view (56 of 1156 px)
                im = im.crop((0, 0, im.width, im.height - round(im.height * 56 / 1156)))
            if im.width > 2200:                       # sharp on retina, not huge
                im = im.resize((2200, int(im.height * 2200 / im.width)), Image.LANCZOS)
            im.save(os.path.join(d, name + ".webp"), "WEBP", quality=90, method=6)
            im.save(os.path.join(d, name + ".png"), "PNG", optimize=True)
        if key == "10m":    # the landing page's 3D house (frontend-v2/public/hero/scene3d_10m.json)
            from generation.scene3d import write_scene
            fs = json.load(open(os.path.join(pkg["proj_dir"], "front_spec.json"), encoding="utf-8"))
            write_scene(lay, os.path.join(ROOT, "frontend-v2", "public", "hero", "scene3d_10m.json"),
                        fs["recipe_key"], front=fs)
        try:     # the style the engine actually drew (the brief's words may map to a neighbouring recipe)
            style_name = json.load(open(os.path.join(pkg["proj_dir"], "front_spec.json"),
                                        encoding="utf-8")).get("style_name") or style_name
        except Exception:
            pass
        words = style_name.split()                    # "Modern Tropical Modern" -> "Tropical Modern"
        if len(words) > 2 and words[0].startswith(words[-1]):
            style_name = " ".join(words[1:])
        item = by_id.get(iid, {"id": iid})
        item.update(plot=plot, size=f"{W}' x {L}'", style=style_name, summary=summary, source_project=pid,
                    plan=f"/gallery/{key}/plan.webp", plan_first=f"/gallery/{key}/plan_first.webp",
                    elevation=f"/gallery/{key}/elevation.webp", view3d=f"/gallery/{key}/3d_front_right.webp",
                    view3d_alt=f"/gallery/{key}/3d_front_left.webp", built=time.strftime("%Y-%m-%d"))
        if link == "left":                                # the first picture looks from the road junction
            item["view3d"], item["view3d_alt"] = item["view3d_alt"], item["view3d"]
        for stale in ("photo3d", "photo_elevation"):
            item.pop(stale, None)
        by_id[iid] = item
        sid = STYLE_PICTURE.get(key)
        if sid:                                       # 4:3 cut round the house for the style picker
            im = Image.open(os.path.join(d, "3d_front_right.png")).convert("RGB")
            w4 = int(im.height * 4 / 3)
            x0 = max(0, (im.width - w4) // 2)
            os.makedirs(os.path.join(ROOT, "frontend-v2", "public", "styles"), exist_ok=True)
            im.crop((x0, 0, min(im.width, x0 + w4), im.height)).resize((480, 360), Image.LANCZOS).save(
                os.path.join(ROOT, "frontend-v2", "public", "styles", sid + ".webp"), "WEBP", quality=84, method=6)
        print(key, "built in", round(time.time() - t, 1), "s")
    manifest["items"] = [by_id[i[2]] for i in ITEMS if i[2] in by_id]
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)


if __name__ == "__main__":
    main(sys.argv[1:])
