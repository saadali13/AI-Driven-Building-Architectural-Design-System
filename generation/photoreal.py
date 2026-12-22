"""Photoreal visualisation of a finished design (AI render).

The technical drawings (plan_elevation, scene3d) stay the source of truth: they come from the floor
plans and are what the client gets checked by an architect. This module turns one of those pictures
(the front elevation or a 3D view) into a photograph-like render with a Gemini image model
("Nano Banana"), keeping the geometry: same storeys, same openings, same proportions.

The result is labelled "AI visualisation" everywhere it is shown. It is cached next to the design,
so asking again for the same picture costs nothing.

Model: ARCHAI_IMAGE_MODEL (default gemini-3.1-flash-image, then gemini-2.5-flash-image).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import time
from typing import Any, Dict, List, Optional

DEFAULT_MODELS = ["gemini-3.1-flash-image", "gemini-2.5-flash-image"]
SOURCES = {
    # kind -> (file name prefixes tried in order, what the picture is)
    "elevation": (["_front_elevation_2d_", "elevation_"], "a flat orthographic front elevation drawing"),
    "3d": (["_3d_view_front_right", "_3d_view_front_left", "_3d_front_right", "view3d"], "a simple 3D massing render"),
}

STYLE_WORDS = {
    "spanish": "authentic Spanish Revival villa: warm off-white textured stucco walls, red-orange terracotta barrel "
               "(clay) roof tiles on the stair tower and on sloping eaves over the windows and balconies, round "
               "arched windows and doors with cream stone surrounds, dark wrought-iron balcony railings and window "
               "grilles, rustic stained-wood doors and wooden garage gate panels, wall lanterns, timber pergola on "
               "the roof terrace, terracotta floor tiles, bougainvillea and potted palms",
    "mediterranean": "Spanish Mediterranean villa: white stucco, terracotta roof tiles, arches, wrought iron, wood "
                     "accents, bougainvillea",
    "modern": "modern Pakistani contemporary house: smooth white and warm-grey plaster, charcoal aluminium window "
              "frames, large glazing, flat roof with thin parapet, wooden cladding and vertical fins, frosted glass "
              "railings, warm cove lights under the slabs, stone-clad boundary wall with wooden gate",
    "classical": "neo-classical house: off-white plaster, cornices, columns with capitals, balustrades, symmetrical",
    "pakistani": "Pakistani classic house: Margalla stone cladding, white plaster, wooden windows, chhajja sun-shades",
    "brick": "exposed red brick with white plaster bands, timber details and black steel railings",
    "tropical": "tropical modern house: white plaster, teak wood screens, deep overhangs, lush planting",
}

def _style_words(style: str) -> str:
    s = (style or "").lower()
    for k in ("tropical", "brick", "pakistani", "classical", "mediterranean", "spanish", "modern"):
        if k in s:
            return STYLE_WORDS[k]
    return f"{style} style house" if style else "contemporary Pakistani house"


def build_prompt(kind: str, style: str, storeys: int, city: str = "") -> str:
    what = SOURCES.get(kind, SOURCES["elevation"])[1]
    view = ("a straight-on, eye-level street photograph of the front facade (no perspective distortion, camera "
            "centred on the house)" if kind == "elevation" else
            "a three-quarter street-level photograph from the same camera angle as the input")
    place = f" in {city}, Pakistan" if city else " in a Pakistani housing society (DHA / Bahria Town)"
    return (
        f"The input image is {what} of a {storeys}-storey house. Turn it into {view}{place}. "
        f"Architecture: {_style_words(style)}.\n"
        "STRICT RULES - keep the building exactly as drawn: the same number of storeys, the same outline and "
        "roof-line, every window, door, balcony, arch and railing in the same position and the same size, the same "
        "boundary wall and gate. Do not add or remove floors, windows or doors. Do not move anything.\n"
        "Make it look real: real materials with texture (plaster, stone, brick, tiles, glass with reflections), soft "
        "late-afternoon sunlight with correct shadows under slabs, sun-shades and balconies. Give every slab "
        "projection and balcony a believable support (brackets, beams or columns) and a decorative edge. Replace "
        "the simple boxes with real detail: window frames and grilles, door panels, railings, lights. Replace the "
        "geometric green blobs with real trees (olive, ashoka, palm), hedges, flowering shrubs and potted plants. "
        "Real street: asphalt road with markings, paver footpath, kerb. A clear blue sky with light clouds. "
        "Professional architectural photography (V-Ray / Lumion quality), sharp, high detail.\n"
        "Remove every drawing annotation: no text, no labels, no dimension lines, no level markers, no title, no "
        "watermark. No people, no cars on the road.\n"
        "Return exactly ONE photograph of this ONE house (never a collage, never variations side by side); the house "
        "fills most of the frame."
    )


def _find_source(proj_dir: str, kind: str) -> Optional[str]:
    prefixes = SOURCES.get(kind, SOURCES["elevation"])[0]
    files = sorted(f for f in os.listdir(proj_dir) if f.lower().endswith(".png") and "photoreal" not in f)
    for pre in prefixes:
        for f in files:
            if pre in f:
                return os.path.join(proj_dir, f)
    return None


def _crop_drawing(png_path: str):
    """The elevation sheet has level labels, dimensions and a title around the house: keep only the picture
    area (the sky box) so the model does not copy the annotations."""
    from PIL import Image
    im = Image.open(png_path).convert("RGB")
    w, h = im.size
    # the drawing sits on near-white paper; the house + sky box is the large non-paper region
    px = im.load()
    def paper(c):
        return c[0] > 244 and c[1] > 244 and c[2] > 240
    cols = [x for x in range(0, w, 4) if sum(0 if paper(px[x, y]) else 1 for y in range(0, h, 8)) > h / 8 * 0.45]
    rows = [y for y in range(0, h, 4) if sum(0 if paper(px[x, y]) else 1 for x in range(0, w, 8)) > w / 8 * 0.30]
    if cols and rows and (max(cols) - min(cols)) > w * 0.25 and (max(rows) - min(rows)) > h * 0.25:
        im = im.crop((max(0, min(cols) - 4), max(0, min(rows) - 4), min(w, max(cols) + 4), min(h, max(rows) + 4)))
    return im


def _drop_title_strip(im):
    """Removes the white caption strip under a 3D view (56 of 1156 px) when it is there."""
    w, h = im.size
    band = round(h * 56 / 1156)
    if band < 8:
        return im
    strip = im.crop((0, h - band + 3, w, h - 3)).convert("L").resize((64, 4))
    vals = list(strip.getdata()) if hasattr(strip, "getdata") else []
    if vals and sum(vals) / len(vals) > 235:
        return im.crop((0, 0, w, h - band))
    return im


def render_photoreal(proj_dir: str, kind: str = "elevation", style: str = "", storeys: int = 2, city: str = "",
                     api_key: Optional[str] = None, force: bool = False, cached_only: bool = False,
                     models: Optional[List[str]] = None) -> Dict[str, Any]:
    """Returns {"success", "path", "model", "cached", "error"}. Never raises for a model failure."""
    kind = "3d" if kind in ("3d", "view3d", "render3d") else "elevation"
    src = _find_source(proj_dir, kind)
    if not src:
        return {"success": False, "error": f"No {kind} picture in this design yet."}
    prompt = build_prompt(kind, style, storeys, city)
    h = hashlib.sha1((prompt + str(os.path.getmtime(src)) + os.path.basename(src)).encode()).hexdigest()[:10]
    out = os.path.join(proj_dir, f"photoreal_{kind}_{h}.png")
    if os.path.exists(out) and not force:
        return {"success": True, "path": out, "cached": True, "model": None}
    if cached_only:   # opening a tab only shows a picture made before: no model call, no cost
        return {"success": False, "not_cached": True, "error": "No AI picture yet."}

    try:
        from google import genai
        from google.genai import types
    except Exception as e:  # pragma: no cover
        return {"success": False, "error": f"Gemini SDK not available: {e}"}
    # every configured Gemini key (GEMINI_API_KEY, GEMINI_API_KEY_1.._9, GOOGLE_API_KEY, ARCHAI_AI_KEYS), newest
    # first: image models need a key whose project has billing, which is often the last one added
    keys: List[str] = [api_key.strip()] if api_key else []
    try:
        from generation.gemini_config import _load_env_file
        _load_env_file(force=True)
        from generation.ai_provider import gemini_keys
        keys += list(reversed(gemini_keys()))
    except Exception:
        keys += [os.environ.get("GEMINI_API_KEY", "")]
    keys = [k for k in dict.fromkeys(k.strip() for k in keys if k) if len(k) >= 12]
    if not keys:
        return {"success": False, "error": "The AI render needs a Gemini API key on the server."}

    img = _crop_drawing(src) if kind == "elevation" else None
    if img is None:
        from PIL import Image
        img = Image.open(src).convert("RGB")
        img = _drop_title_strip(img)      # the 3D view's white caption strip must not reach the photo
    env_model = os.environ.get("ARCHAI_IMAGE_MODEL", "").strip()
    tried: List[str] = []
    quota_hit = key_bad = False
    for ki, key in enumerate(keys):
        client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=120000))
        tried = []
        for model in models or ([env_model] if env_model else []) + DEFAULT_MODELS:
            if model in tried:
                continue
            tried.append(model)
            t0 = time.perf_counter()
            try:
                resp = client.models.generate_content(
                    model=model, contents=[img, prompt],
                    config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]))
                data = None
                for cand in (resp.candidates or []):
                    for part in (getattr(cand.content, "parts", None) or []):
                        if getattr(part, "inline_data", None) is not None and part.inline_data.data:
                            data = part.inline_data.data
                            break
                    if data:
                        break
                if not data:
                    continue
                from PIL import Image
                Image.open(io.BytesIO(data)).convert("RGB").save(out, "PNG")
                meta = {"model": model, "source": os.path.basename(src), "kind": kind, "style": style,
                        "seconds": round(time.perf_counter() - t0, 1), "label": "AI visualisation"}
                with open(out[:-4] + ".json", "w", encoding="utf-8") as f:
                    json.dump(meta, f)
                return {"success": True, "path": out, "cached": False, "model": model, "key_number": ki + 1,
                        "keys_configured": len(keys)}
            except Exception as e:
                msg = str(e)
                if "RESOURCE_EXHAUSTED" in msg or " 429" in msg or msg.startswith("429"):
                    # image models have no free tier: a 429 here means the key has no image quota / no billing.
                    # Stop at once (trying the next model only spends time and makes the same error).
                    quota_hit = True
                    break
                if "API key" in msg or "API_KEY" in msg or "PERMISSION_DENIED" in msg:
                    key_bad = True
                    break
                print(f"[photoreal] {model} failed: {msg[:200]}")
                continue
    if quota_hit:
        return {"success": False, "quota_problem": True,
                "error": f"AI pictures need a Gemini API key with billing enabled (image models have no free tier). "
                         f"None of the {len(keys)} configured key(s) has image quota. Turn on billing in Google AI "
                         f"Studio for one key, then try again."}
    if key_bad and len(keys) == 1:
        return {"success": False, "error": "The Gemini API key was refused. Ask the admin for a new key.",
                "key_problem": True}
    return {"success": False, "error": "The AI render model did not return a picture. Try again later.",
            "tried": tried}
