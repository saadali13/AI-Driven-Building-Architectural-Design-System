"""
generation/layout_intent.py - the RAG step of ArchiCraft AI.

  user brief ──► structured brief (rules + LLM reading)                       (brief_parser / read_brief)
       │
       ├──► hybrid retrieval (vector + BM25, RRF): bylaw rules, design guidelines, real Pakistani plan cards
       │                                                                        (generation/rag/vector_store.py)
       ▼
  LLM (small Gemini model, JSON only) gets: the structured brief + the retrieved context
       ──► LAYOUT INTENT: storeys, bedrooms per floor, porch / stair side, air-well, zoning, the reference
           layouts it followed, the rule ids it relied on, and - when the brief cannot be built - suggestions
       ▼
  program solver uses the intent (programme + variant preference) and checks every bylaw / geometry rule
       ──► 2D plans ──► front elevation (from the plan) ──► 3D model (from the plan) ──► cost

Without an API key / network the same retrieved reference layouts give a rule-based intent (marked as such),
so the system always works. Citations: only rule ids that were retrieved AND have status "verified_quote".
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Any, Dict, List, Optional

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
CACHE_DIR = os.path.join(ROOT, "output", "llm_cache")
RULES_PATH = os.path.join(ROOT, "data", "rules", "rules_table.jsonl")
CARDS_PATH = os.path.join(ROOT, "data", "plan_cards", "plan_cards.jsonl")

_VERIFIED: Optional[Dict[str, Dict[str, Any]]] = None
_CARDS: Optional[Dict[str, Dict[str, Any]]] = None


def _knowledge_overlay(kind, rows):
    """Regulation / cost changes approved in the admin console (store.knowledge), laid over the source rows.
    Never fails a design: on any problem the source rows are used unchanged."""
    try:
        from store import knowledge as _k
        return _k.overlay_rules(rows) if kind == "rule" else _k.overlay_costs(rows)
    except Exception:
        return rows


from generation.rag.rule_retriever import BINDING_STATUS  # noqa: E402

_ALL_RULES: Optional[list] = None


def _verified_rules() -> Dict[str, Dict[str, Any]]:
    """Rules the engine builds to only (a checked quote, or a table read on the authority's own page). Approved console changes apply (a change without a quote is not verified)."""
    global _ALL_RULES
    if _ALL_RULES is None:
        _ALL_RULES = [json.loads(l) for l in open(RULES_PATH, encoding="utf-8") if l.strip()]
    return {r["rule_id"]: r for r in _knowledge_overlay("rule", _ALL_RULES) if r.get("status") in BINDING_STATUS}


def _cards() -> Dict[str, Dict[str, Any]]:
    global _CARDS
    if _CARDS is None:
        _CARDS = {}
        for l in open(CARDS_PATH, encoding="utf-8"):
            if l.strip():
                c = json.loads(l)
                if c.get("use_as_reference", True) and not c.get("exclude_from_stats_as_reference"):
                    _CARDS[c["card_id"]] = c
    return _CARDS


# ---------------------------------------------------------------------------------------------
# 1. retrieval context
# ---------------------------------------------------------------------------------------------
def _backend(store) -> str:
    try:
        return store.get().info.get("backend")
    except (OSError, ValueError, KeyError, ImportError):
        return "words only (no vector index)"


def design_context(brief: str, plot_w: float, plot_l: float, authority: str, storeys: Optional[int],
                   beds: Optional[int]) -> Dict[str, Any]:
    from generation.rag.vector_store import hybrid_search, VectorStore
    from generation.engineering_defaults import DEFAULT_MARLA_SQFT
    marla = round(plot_w * plot_l / DEFAULT_MARLA_SQFT, 1)
    from generation.rag.rule_cards import NAMES
    auth_words = NAMES.get(authority, authority)
    q_rules = f"{auth_words} {marla:g} marla plot setback coverage storeys height rules"
    q_plan = f"{marla:g} marla house plan {beds or ''} bedrooms {storeys or ''} storey {brief[:300]}"
    q_norm = f"room size ventilation daylight kitchen bedroom stair {brief[:200]}"
    from generation.rag.retrieval_v2 import _fits
    rules = []
    for h in hybrid_search(q_rules, k=20, collections=["rules", "regulations"], authority=authority):
        ids = (h.get("citation") or {}).get("rule_ids")
        if not ids:
            rules.append(h)
            continue
        # a card holds all the rules of one plot size: this plot's card is opened into its rules, the others say nothing here
        rows = [_verified_rules().get(i) for i in ids]
        if all(r and _fits(r, authority, marla) for r in rows):
            rules += [{"id": f"rules:{r['rule_id']}", "via": h["via"],
                       "text": f"{r['authority']} {r['plot_label']}: {r['parameter']} = {r['value']} {r.get('value_unit') or ''} ({r.get('condition') or 'no condition'})"} for r in rows]
    rules = list({h["id"]: h for h in rules}.values())[:12]
    # more candidates, then only reference-approved cards, closest plot size first (retrieval order breaks ties)
    plans = hybrid_search(q_plan, k=20, collections=["plan_cards"])
    _cd = _cards()
    plans = [h for h in plans if h["id"].split(":", 1)[1] in _cd]
    plans = sorted(enumerate(plans), key=lambda t: (abs(float(_cd[t[1]["id"].split(":", 1)[1]].get("plot_marla") or 0)
                                                        - marla), t[0]))
    plans = [h for _, h in plans][:3]
    norms = hybrid_search(q_norm, k=5, collections=["guidelines", "codes"])
    verified = _verified_rules()
    rule_rows = []
    for h in rules:
        rid = h["id"].split(":", 1)[1] if h["id"].startswith("rules:") else None
        r = verified.get(rid) if rid else None
        rule_rows.append({"id": rid or h["id"], "text": h["text"][:300], "via": h["via"],
                          "citable": bool(r), "clause": (r or {}).get("clause"), "page": (r or {}).get("pdf_page"),
                          "quote": (r or {}).get("quote"), "document": (r or {}).get("document")})
    cards = _cards()
    plan_rows = []
    for h in plans:
        cid = h["id"].split(":", 1)[1]
        c = cards.get(cid)
        if not c:
            continue
        plan_rows.append({"card_id": cid, "plot": f"{c.get('plot_width_ft')} x {c.get('plot_depth_ft')} ft",
                          "marla": c.get("plot_marla"), "floor": c.get("floor"), "counts": c.get("counts"),
                          "zones": [(r.get("type"), (r.get("zone") or [None, None])) for r in c.get("rooms", [])][:18],
                          "text": c.get("text", "")[:500], "via": h["via"], "source": c.get("source")})
    norm_rows = [{"id": h["id"], "text": h["text"][:260], "via": h["via"]} for h in norms]
    return {"query": {"rules": q_rules, "plans": q_plan, "norms": q_norm},
            "embedding_backend": _backend(VectorStore),
            "rules": rule_rows, "reference_layouts": plan_rows, "norms": norm_rows}


# ---------------------------------------------------------------------------------------------
# 2. the LLM: structured layout intent
# ---------------------------------------------------------------------------------------------
INTENT_SCHEMA_TEXT = """{
  "feasible": true | false,
  "storeys": integer (1-3),
  "bedrooms_per_floor": {"0": int, "1": int, "2": int},
  "porch_side": "left" | "right" | null,
  "stair_side": "left" | "right" | null,
  "airwell": true | false | null,
  "zoning": [{"floor": int, "zone": "front" | "middle" | "rear" | "roof", "rooms": ["DRAWING ROOM", ...]}],
  "pakistani_practice": ["one short line per convention used, e.g. 'drawing room at the front beside the porch'"],
  "reference_layouts_used": ["card ids from REFERENCE LAYOUTS only"],
  "rules_used": ["rule ids from RULES only"],
  "if_not_feasible_suggest": ["concrete smaller change, e.g. 'build 3 storeys', '4 bedrooms instead of 5'"],
  "rationale": "two sentences"
}"""


def _prompt(brief: str, structured: Dict[str, Any], ctx: Dict[str, Any]) -> str:
    rules = "\n".join(f"- {r['id']}: {r['text']}" for r in ctx["rules"] if r.get("citable")) or "- (none retrieved)"
    plans = "\n".join(f"- {p['card_id']}: {p['text']}" for p in ctx["reference_layouts"]) or "- (none)"
    norms = "\n".join(f"- {n['text']}" for n in ctx["norms"])
    return f"""You are a Pakistani residential architect planning the LAYOUT (zoning only) of a house.
A deterministic solver will draw and check the plan; you decide storeys, bedrooms per floor and zoning.
Use ONLY the rules and reference layouts below. Follow common Pakistani practice (drawing room near the
entrance/porch, kitchen next to the lounge, attached baths, stair from the lounge, servant quarter on the roof
when there are upper floors). If the brief cannot fit within the rules, set feasible=false and suggest the
smallest changes (more storeys within the rules, fewer rooms, smaller porch). Return JSON only, exactly:
{INTENT_SCHEMA_TEXT}

CLIENT BRIEF:
{brief}

STRUCTURED BRIEF (read by the system):
{json.dumps(structured, ensure_ascii=False)[:1500]}

RULES (retrieved; cite their ids):
{rules}

REFERENCE LAYOUTS (real Pakistani plans; follow their zoning):
{plans}

DESIGN NORMS:
{norms}
"""


def _validate(raw: Dict[str, Any], ctx: Dict[str, Any], storeys_max: int) -> Dict[str, Any]:
    from pydantic import BaseModel, Field, ValidationError
    from typing import Literal

    class Zone(BaseModel):
        floor: int = 0
        zone: str = "middle"
        rooms: List[str] = Field(default_factory=list)

    class Intent(BaseModel):
        feasible: bool = True
        storeys: int = Field(2, ge=1, le=3)
        bedrooms_per_floor: Dict[str, int] = Field(default_factory=dict)
        porch_side: Optional[Literal["left", "right"]] = None
        stair_side: Optional[Literal["left", "right"]] = None
        airwell: Optional[bool] = None
        zoning: List[Zone] = Field(default_factory=list)
        pakistani_practice: List[str] = Field(default_factory=list)
        reference_layouts_used: List[str] = Field(default_factory=list)
        rules_used: List[str] = Field(default_factory=list)
        if_not_feasible_suggest: List[str] = Field(default_factory=list)
        rationale: str = ""
    try:
        it = Intent(**raw).model_dump()
    except ValidationError as e:
        return {"valid": False, "error": str(e)[:300]}
    it["storeys"] = min(it["storeys"], storeys_max)
    # only ids that were retrieved may be kept (and only verified rules may be cited)
    citable = {r["id"] for r in ctx["rules"] if r.get("citable")}
    cards = {p["card_id"] for p in ctx["reference_layouts"]}
    dropped = [x for x in it["rules_used"] if x not in citable] + [x for x in it["reference_layouts_used"] if x not in cards]
    it["rules_used"] = [x for x in it["rules_used"] if x in citable]
    it["reference_layouts_used"] = [x for x in it["reference_layouts_used"] if x in cards]
    it["bedrooms_per_floor"] = {str(k): max(0, int(v)) for k, v in it["bedrooms_per_floor"].items()
                                if str(k).isdigit() and int(k) < it["storeys"]}
    it["dropped_unretrieved_ids"] = dropped
    it["valid"] = True
    return it


def _call_llm(prompt: str, api_key: Optional[str]) -> Optional[Dict[str, Any]]:
    """One small JSON call (cached by prompt hash). Returns None when no key / no network."""
    key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:24]
    path = os.path.join(CACHE_DIR, f"intent_{key}.json")
    if os.path.exists(path):
        try:
            d = json.load(open(path, encoding="utf-8"))
            d["_cached"] = True
            return d
        except Exception:
            pass
    try:
        from generation.gemini_cad_engine import GeminiConfig, genai, types
        k = (api_key or GeminiConfig.get_api_key() or "").strip()
        if not k:
            return None
        client = genai.Client(api_key=k, http_options=types.HttpOptions(api_version="v1beta", timeout=60000))
        model = os.environ.get("ARCHAI_INTENT_MODEL", "gemini-3.1-flash-lite")
        resp = client.models.generate_content(
            model=model, contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2,
                                               max_output_tokens=2048))
        raw = (resp.text or "").strip()
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
        d = json.loads(raw)
        if isinstance(d, dict):
            d["_model"] = model
            os.makedirs(CACHE_DIR, exist_ok=True)
            json.dump(d, open(path, "w", encoding="utf-8"), indent=1)
            return d
    except Exception as e:
        print(f"[layout intent] LLM not used: {str(e)[:140]}")
    return None


def _offline_intent(ctx: Dict[str, Any], storeys: int, beds: int) -> Dict[str, Any]:
    """No LLM: the retrieved reference layouts decide the split of bedrooms and the porch / stair side."""
    plans = ctx["reference_layouts"]
    gf = [p for p in plans if p["floor"] == "ground"]
    porch_side = stair_side = None
    if gf:
        for t, z in gf[0]["zones"]:
            if t == "car_porch" and z and len(z) > 1 and z[1] in ("left", "right"):
                porch_side = z[1]
            if t == "staircase" and z and len(z) > 1 and z[1] in ("left", "right"):
                stair_side = z[1]
    per = {}
    if storeys >= 2 and beds:
        g_ref = (gf[0]["counts"] or {}).get("bedrooms") if gf else None
        g = min(beds - 1, max(1, int(g_ref))) if g_ref else max(1, beds // storeys)
        per = {"0": g}
        rest = beds - g
        for lv in range(1, storeys):
            n = -(-rest // (storeys - lv))
            per[str(lv)] = n
            rest -= n
    return {"valid": True, "feasible": True, "storeys": storeys, "bedrooms_per_floor": per,
            "porch_side": porch_side, "stair_side": stair_side, "airwell": None, "zoning": [],
            "pakistani_practice": ["ground floor keeps the drawing room by the porch; family bedrooms upstairs"
                                   if storeys >= 2 else "single storey: all bedrooms at the rear"],
            "reference_layouts_used": [p["card_id"] for p in plans[:2]],
            "rules_used": [r["id"] for r in ctx["rules"] if r.get("citable")][:4],
            "if_not_feasible_suggest": [], "rationale": "Rule-based intent from the retrieved reference layouts "
                                                        "(no LLM available).",
            "source": "reference layouts (offline, no LLM)"}


def plan_layout(brief: str, structured: Dict[str, Any], plot_w: float, plot_l: float, authority: str,
                storeys: int, beds: int, api_key: Optional[str] = None, storeys_max: int = 3,
                repair_reasons: Optional[List[str]] = None, variant_index: int = 0) -> Dict[str, Any]:
    ctx = design_context(brief, plot_w, plot_l, authority, storeys, beds)
    prompt = _prompt(brief, structured, ctx)
    if variant_index:
        prompt += f"\n# variant_index={int(variant_index)}\n"
    if repair_reasons:
        prompt += "\nTHE SOLVER COULD NOT BUILD THE PREVIOUS PLAN: " + "; ".join(repair_reasons[:4]) + \
                  "\nChange the zoning / bedrooms per floor so it fits, staying within the rules.\n"
    # Never spend Gemini credits on variant > 0; only variant 0 (or elevation/3D) calls the LLM.
    raw = None if (os.environ.get("ARCHAI_LLM_OFF") or int(variant_index or 0) > 0) else _call_llm(prompt, api_key)
    if raw:
        it = _validate(raw, ctx, storeys_max)
        if it.get("valid"):
            it["source"] = f"LLM ({raw.get('_model')}){' cached' if raw.get('_cached') else ''}"
        else:
            it = dict(_offline_intent(ctx, storeys, beds), llm_rejected=it.get("error"))
    else:
        it = _offline_intent(ctx, storeys, beds)
    it["context"] = {"embedding_backend": ctx["embedding_backend"], "queries": ctx["query"],
                     "rules": [{k: r[k] for k in ("id", "via", "citable", "clause", "page")} for r in ctx["rules"]],
                     "reference_layouts": [{k: p[k] for k in ("card_id", "plot", "floor", "via")}
                                           for p in ctx["reference_layouts"]],
                     "norms": [{k: n[k] for k in ("id", "via")} for n in ctx["norms"]]}
    return it


def apply_intent(prog, intent: Dict[str, Any]):
    """The solver's programme with the intent's storeys / bedroom split (only when consistent with the brief)."""
    import dataclasses
    p = prog
    try:      # marks the programme as the engine's own (not an alternative the client picked)
        object.__setattr__(p, "from_intent", True)
    except Exception:
        pass
    if not intent or not intent.get("valid"):
        return p, None
    if not prog.storeys_stated and intent.get("storeys"):
        p = dataclasses.replace(p, storeys=int(intent["storeys"]))
        try:
            object.__setattr__(p, "from_intent", True)
        except Exception:
            pass
    # the bedroom split per floor is shown with the design but not forced on the solver (forcing it narrows
    # the search and made valid briefs slower / fail); the client's own split, when stated, is always kept
    prefer = {k: intent.get(k) for k in ("porch_side", "stair_side", "airwell") if intent.get(k) is not None}
    return p, prefer or None
