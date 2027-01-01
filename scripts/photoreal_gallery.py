"""Makes the AI visualisation (photo-like 3D and elevation) for every website gallery design.
    python scripts/photoreal_gallery.py [5m 7m ...] [--force]   (--force makes new pictures even if cached)
Needs GEMINI_API_KEY in .env and internet. Uses the designs that scripts/build_gallery.py drew in
_backup_archive/2026-12-06_gallery/gallery_build/gallery_<key>/. Writes frontend-v2/public/gallery/<key>/photo_3d.webp and
photo_elevation.webp and adds "photo3d" / "photo_elevation" to manifest.json. Prints no key."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
from PIL import Image  # noqa: E402
from generation.photoreal import render_photoreal  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from build_gallery import ITEMS  # noqa: E402

force = "--force" in sys.argv
only = [a for a in sys.argv[1:] if not a.startswith("--")]
gal = os.path.join(ROOT, "frontend-v2", "public", "gallery")
man_path = os.path.join(gal, "manifest.json")
man = json.load(open(man_path, encoding="utf-8"))
by_id = {it["id"]: it for it in man["items"]}
for key, plot, iid, W, L, auth, style, *_ in ITEMS:
    if only and key not in only:
        continue
    d = os.path.join(ROOT, "_backup_archive", "2026-12-06_gallery", "gallery_build", f"gallery_{key}")
    if not os.path.isdir(d):
        print(key, "not built yet: run scripts/build_gallery.py first")
        continue
    for kind, name, field in (("3d", "photo_3d", "photo3d"), ("elevation", "photo_elevation", "photo_elevation")):
        r = render_photoreal(d, kind, style=style, storeys=2, city=auth, force=force)
        print(key, kind, {k: v for k, v in r.items() if k != "path"})
        if r.get("success"):
            im = Image.open(r["path"]).convert("RGB")
            if im.width > 2000:
                im = im.resize((2000, int(im.height * 2000 / im.width)), Image.LANCZOS)
            im.save(os.path.join(gal, key, name + ".webp"), "WEBP", quality=90, method=6)
            if iid in by_id:
                by_id[iid][field] = f"/gallery/{key}/{name}.webp"
        elif r.get("quota_problem"):
            sys.exit("Stopped: " + r["error"])
        elif r.get("key_problem"):
            sys.exit("Gemini key refused - stop and paste a new key with setx GEMINI_API_KEY")
json.dump(man, open(man_path, "w", encoding="utf-8"), indent=2)
