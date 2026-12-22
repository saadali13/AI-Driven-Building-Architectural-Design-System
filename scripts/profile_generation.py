"""Speed 1 profiler: measures where design-generation time goes. Changes no product behaviour.

Usage (from the project root):
    python scripts/profile_generation.py               # 3 briefs x (standard, free) + refine + new variation
    python scripts/profile_generation.py --quick       # brief (a), standard profile only (smoke test)

Each run happens in its own child process so the Gemini profile env var is clean. Keys load through the
project's own loader (generation/gemini_config.py); this script never reads, prints or stores any key.
Results: docs/handoff/2026-12-05_speed-1.results.json (+ a summary table printed at the end).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = ROOT / "output" / "logs"
RESULTS = ROOT / "docs" / "handoff" / "2026-12-05_speed-1.results.json"
if "--prompt" in sys.argv:
    RESULTS = ROOT / "docs" / "handoff" / "custom_profile.results.json"
MARK = "SPEED1_RESULT "
BRIEFS = {
    "a": "5 marla house in Lahore, 2 storeys, 3 bedrooms, kitchen, TV lounge, car porch",
    "b": ("10 marla house in Lahore, 2 storeys, 4 bedrooms with attached baths, drawing room, TV lounge, "
          "kitchen, car porch for 1 car, modern style"),
    "c": ("1 kanal house in DHA Lahore, 2 storeys, 5 bedrooms, drawing room, dining, TV lounge, kitchen, "
          "servant quarter, 2 car porch"),
}
KEY_FAIL = re.compile(r"API key not valid|API_KEY_INVALID|PERMISSION_DENIED|RESOURCE_EXHAUSTED|quota|"
                      r"Valid Google Gemini API Key required", re.I)
SECRET = re.compile(r"(AIza[0-9A-Za-z_\-]{10,}|sk-[0-9A-Za-z_\-]{10,}|postgres(ql)?://\S+)")


def _mask(text):
    return SECRET.sub("<masked>", text or "")


def _offsets():
    out = {}
    if LOG_DIR.exists():
        for p in LOG_DIR.glob("*.jsonl"):
            if p.name.startswith(("timing_", "gemini_calls_")):
                out[p.name] = p.stat().st_size
    return out


def _new_lines(before):
    timing, calls = [], []
    if not LOG_DIR.exists():
        return timing, calls
    for p in LOG_DIR.glob("*.jsonl"):
        if not p.name.startswith(("timing_", "gemini_calls_")):
            continue
        start = before.get(p.name, 0)
        if p.stat().st_size <= start:
            continue
        with open(p, "rb") as f:
            f.seek(start)
            chunk = f.read().decode("utf-8", "replace")
        for line in chunk.splitlines():
            try:
                rec = json.loads(line)
            except Exception:
                continue
            (timing if p.name.startswith("timing_") else calls).append(rec)
    return timing, calls


def _summarise(timing, wraps, calls):
    stages = {}
    for r in list(timing) + list(wraps):
        s = stages.setdefault(r["stage"], {"seconds": 0.0, "count": 0})
        s["seconds"] += float(r.get("wall_ms") or 0) / 1000.0
        s["count"] += 1
    for s in stages.values():
        s["seconds"] = round(s["seconds"], 2)
    models = {}
    errors = {}
    for c in calls:
        m = models.setdefault(str(c.get("model")), {"calls": 0, "seconds": 0.0})
        m["calls"] += 1
        m["seconds"] += float(c.get("latency_ms") or 0) / 1000.0
        st = c.get("http_status")
        if c.get("outcome") != "ok" or (st and int(st) >= 400):
            key = f"{st}:{c.get('outcome')}"
            errors[key] = errors.get(key, 0) + 1
    for m in models.values():
        m["seconds"] = round(m["seconds"], 2)
    purposes = {}
    for c in calls:
        p = str(c.get("purpose"))
        purposes[p] = purposes.get(p, 0) + 1
    return {
        "stages": dict(sorted(stages.items(), key=lambda kv: -kv[1]["seconds"])),
        "gemini_calls": len(calls),
        "gemini_seconds": round(sum(m["seconds"] for m in models.values()), 2),
        "gemini_by_model": models,
        "gemini_by_purpose": purposes,
        "gemini_errors": errors,
    }


def _wrap(mod, name, label, sink):
    orig = getattr(mod, name, None)
    if orig is None:
        return

    def wrapped(*a, **k):
        t = time.perf_counter()
        try:
            return orig(*a, **k)
        finally:
            sink.append({"stage": label, "wall_ms": (time.perf_counter() - t) * 1000.0})

    setattr(mod, name, wrapped)


def child(brief_key, profile, mode):
    if brief_key == "x":
        BRIEFS["x"] = os.environ.get("SPEED1_CUSTOM_PROMPT", "")
    os.environ["ARCHAI_TIMING"] = "1"
    os.environ["ARCHAI_GEMINI_PROFILE"] = profile
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "output" / ".matplotlib"))
    import matplotlib
    matplotlib.use("Agg")
    pid = f"speed1_{brief_key}_{profile}_{mode}_{uuid.uuid4().hex[:6]}"
    t_import = time.perf_counter()
    from generation import timing_instrument as ti
    ti.activate_timing(True, pid)
    from generation import gemini_cad_engine as gce
    import_s = time.perf_counter() - t_import
    wraps = []
    _wrap(gce, "read_brief", "wrap:read_brief (LLM brief reading)", wraps)
    _wrap(gce, "extract_requirements_llm", "wrap:extract_requirements_llm", wraps)
    _wrap(gce, "prepare_design_context", "wrap:prepare_design_context", wraps)
    try:
        import generation.layout_intent as li
        _wrap(li, "plan_layout", "wrap:layout_intent plan_layout (RAG + LLM)", wraps)
    except Exception:
        pass
    try:
        import generation.program_solver as ps
        _wrap(ps, "solve", "wrap:program_solver.solve", wraps)
    except Exception:
        pass
    prompt = BRIEFS[brief_key]
    out = {"brief": brief_key, "profile": profile, "mode": mode, "project_tag": pid,
           "import_seconds": round(import_s, 2),
           "design_engine": os.environ.get("ARCHAI_DESIGN_ENGINE", "typology (default)")}
    res = None
    try:
        if mode == "full":
            before = _offsets()
            t0 = time.perf_counter()
            res = gce.synthesize_from_prompt(prompt)
        else:
            reading = gce.read_brief(prompt, None)
            if not reading.get("ok"):
                raise ValueError("brief could not be read: " + " ".join(reading.get("missing", [])))
            wraps.clear()
            before = _offsets()
            t0 = time.perf_counter()
            kw = {"change_message": "make the kitchen bigger"} if mode == "refine" else {"variant_index": 1}
            res = gce.synthesize_design(
                prompt, plot_width=float(reading["plot"]["width_ft"]), plot_length=float(reading["plot"]["length_ft"]),
                floors=int(reading.get("storeys") or 0), bedrooms=int(reading.get("bedrooms") or 0),
                bathrooms=int(reading.get("bathrooms") or 0), style=reading.get("style") or "Modern Contemporary",
                api_key=None, requirements=reading.get("requirements"),
                setbacks=reading.get("setbacks", {}).get("stated"), **kw)
        out["total_seconds"] = round(time.perf_counter() - t0, 2)
        ok = bool(res.get("success", True)) and str(res.get("status", "")).upper() not in ("NO_VALID_DESIGN", "FAILED")
        out["status"] = "PASS" if ok else (res.get("status") or "FAILED")
        out["result_status_raw"] = res.get("status")
        out["result_error"] = _mask(str(res.get("error") or ""))[:300]
    except Exception as e:
        out["total_seconds"] = round(time.perf_counter() - t0, 2) if "t0" in locals() else None
        out["status"] = "ERROR"
        out["result_error"] = _mask(f"{type(e).__name__}: {e}")[:400]
        if "before" not in locals():
            before = _offsets()
    timing, calls = _new_lines(before)
    out.update(_summarise(timing, wraps, calls))
    out["profile_after_run"] = os.environ.get("ARCHAI_GEMINI_PROFILE")
    out["key_failure"] = bool(KEY_FAIL.search(out.get("result_error") or "")) or any(
        str(c.get("http_status")) in ("401", "403") for c in calls)
    print(MARK + json.dumps(out), flush=True)


def run_child(brief_key, profile, mode, timeout):
    cmd = [sys.executable, str(Path(__file__).resolve()), "--child", brief_key, profile, mode]
    t = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"brief": brief_key, "profile": profile, "mode": mode, "status": "TIMEOUT",
                "total_seconds": round(time.perf_counter() - t, 2)}
    for line in reversed(p.stdout.splitlines()):
        if line.startswith(MARK):
            r = json.loads(line[len(MARK):])
            r["process_seconds"] = round(time.perf_counter() - t, 2)
            return r
    tail = "\n".join((p.stderr or p.stdout or "").splitlines()[-25:])
    return {"brief": brief_key, "profile": profile, "mode": mode, "status": "CRASH",
            "process_seconds": round(time.perf_counter() - t, 2), "result_error": _mask(tail)[-1500:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--child", nargs=3, metavar=("BRIEF", "PROFILE", "MODE"))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per run (default 900)")
    ap.add_argument("--prompt", help="profile this brief only (standard profile, one full run)")
    a = ap.parse_args()
    if a.child:
        child(*a.child)
        return
    if a.prompt:
        BRIEFS["x"] = a.prompt
        os.environ["SPEED1_CUSTOM_PROMPT"] = a.prompt
    plan = [("x", "standard", "full")] if a.prompt else [("a", "standard", "full")] if a.quick else (
        [(b, p, "full") for b in ("a", "b", "c") for p in ("standard", "free")]
        + [("b", "standard", "refine"), ("b", "standard", "variation")])
    results = []
    for i, (b, p, m) in enumerate(plan, 1):
        print(f"[{i}/{len(plan)}] brief {b} | {p} | {m} ...", flush=True)
        r = run_child(b, p, m, a.timeout)
        results.append(r)
        print(f"      -> {r.get('status')}  {r.get('total_seconds')} s  gemini calls {r.get('gemini_calls')}"
              f"  gemini s {r.get('gemini_seconds')}  errors {r.get('gemini_errors') or '-'}", flush=True)
        RESULTS.parent.mkdir(parents=True, exist_ok=True)
        with open(RESULTS, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "runs": results}, f, indent=2)
        if r.get("key_failure"):
            print("STOP: a Gemini key failed (401/403/quota). Put a working key in .env, then run again.")
            break
    print("\nSummary")
    print(f"{'brief':5} {'profile':9} {'mode':9} {'status':8} {'total_s':>8} {'calls':>6} {'gem_s':>7}")
    for r in results:
        print(f"{r.get('brief',''):5} {r.get('profile',''):9} {r.get('mode',''):9} {str(r.get('status','')):8} "
              f"{str(r.get('total_seconds')):>8} {str(r.get('gemini_calls')):>6} {str(r.get('gemini_seconds')):>7}")
    print(f"\nSaved: {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
