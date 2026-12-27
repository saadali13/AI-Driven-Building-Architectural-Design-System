"""Builds the ready-made designs of the Templates page, with the AI switched OFF (no Gemini calls, no credits).

    python scripts/build_templates.py            # build what is missing or whose brief has changed
    python scripts/build_templates.py --force    # build all again
    python scripts/build_templates.py tpl_5m_spanish

deploy/update.sh runs it on the server after every update, inside the API container, so the page never waits for
somebody to build them by hand. Each design is made by the same engine as a user's design (rules, solver, validator,
drawings, 3D, cost) and kept under instance/templates/<id>.json. A template that does not give a finished design is
reported and left as it is: the page then offers its brief instead.
"""
import ast
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import generation.ai_provider as _ap  # noqa: E402
import generation.gemini_config as _gc  # noqa: E402  (loads .env; the AI keys are removed right after)

for _k in list(os.environ):
    if _k.startswith(("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "ARCHAI_AI_KEYS")):
        os.environ.pop(_k, None)
os.environ["ARCHAI_LLM_OFF"] = "1"
# some engine steps read .env again on every call: not in this run, so no step can find a key
_gc._load_env_file = lambda *a, **k: None
for _f in ("gemini_keys", "claude_keys", "all_keys"):
    if hasattr(_ap, _f):
        setattr(_ap, _f, lambda *a, **k: [])
for _f in ("gemini_key", "claude_key", "active_key"):
    if hasattr(_ap, _f):
        setattr(_ap, _f, lambda *a, **k: "")

from store import admin_api_b2, db  # noqa: E402
from store import template_designs as TD  # noqa: E402


def static_templates():
    """ARCHITECTURAL_TEMPLATES from api_server.py, read without starting the server."""
    with open(os.path.join(ROOT, "api_server.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "ARCHITECTURAL_TEMPLATES" for t in node.targets):
            return ast.literal_eval(node.value)
    return []


def templates():
    """What the page shows: the administrator's published list, which starts as the built-in one."""
    admin_api_b2.set_static_templates(static_templates())
    admin_api_b2._seed_templates()
    return admin_api_b2._public_templates_uncached()


def is_current(t):
    d = TD.load_design(t["id"])
    return bool(d and TD.built_info(t["id"]) and (d.get("template_brief") or d.get("brief")) == t.get("prompt"))


def set_validation(tid, res):
    cons = res.get("consistency") if isinstance(res.get("consistency"), dict) else {}
    cost = res.get("design_cost") if isinstance(res.get("design_cost"), dict) else {}
    val = {"status": str(res.get("status") or "UNKNOWN"), "consistency_ok": cons.get("ok"), "project_id": res.get("project_id"),
           "images": res.get("images"), "front_elevation": res.get("front_elevation"), "scene3d_url": res.get("scene3d_url"),
           "total_cost_pkr": (cost.get("summary") or {}).get("grand_total_pkr"), "message": "built with scripts/build_templates.py (AI off)"}
    with db.connect() as con:
        con.execute("UPDATE admin_templates SET validation=?, validated_at=?, validation_job_id=NULL WHERE id=?",
                    (json.dumps(val, default=str), time.time(), tid))


def main(argv):
    if _gc.GeminiConfig.get_api_key():
        sys.exit("An AI key is still visible: stopped so no credits are used.")
    force, only = "--force" in argv, [a for a in argv if not a.startswith("--")]
    from generation.gemini_cad_engine import synthesize_from_prompt
    bad = 0
    for t in templates():
        tid = t["id"]
        if only and tid not in only:
            continue
        if not force and is_current(t):
            print(f"{tid}: ready")
            continue
        t0 = time.time()
        try:
            res = synthesize_from_prompt(t.get("prompt") or "", api_key=None)
            ok = bool(res.get("project_id") and res.get("images")) and \
                str(res.get("status") or "").upper() not in ("NEEDS_USER_CHOICE", "NO_VALID_DESIGN", "FAIL", "FAILED")
            why = str(res.get("message") or "")[:200]
            if ok:
                res["project_title"], res["template_brief"] = t.get("name"), t.get("prompt")
                TD.save_design(tid, res)
                set_validation(tid, res)
        except Exception as e:
            ok, res, why = False, {}, f"{type(e).__name__}: {str(e)[:200]}"
        bad += 0 if ok else 1
        print(f"{tid}: {'built' if ok else 'NOT built'} in {time.time() - t0:.0f} s" + ("" if ok else f" ({res.get('status')}: {why})"), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
