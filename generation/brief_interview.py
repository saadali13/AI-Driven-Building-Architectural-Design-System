"""
AI Civil Architect Interview Bot — Pure Text-Based Conversational Brief Builder
================================================================================

Uses the Gemini LLM (when available) or a deterministic multi-turn fallback to
conduct a 1-on-1 design interview and compile a clean architectural brief.
"""

import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from generation.brief_parser import MARLA_SQFT, parse_brief, read_site
from generation.pakistan_rag import build_planner_context
from generation.prompt_assist import (
    _NUM_WORDS,
    _understood_map,
    _format_new_from_understood,
    _ambiguous_authority,
    _has_design_signal,
    _NEGATABLE_FEATURES,
)

_EXTENDED_NUM_WORDS = {**_NUM_WORDS, "aik": 1, "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10}

_TOPICS: Tuple[str, ...] = (
    "plot_size",
    "location",
    "storeys",
    "rooms",
    "parking_and_outdoor",
    "style",
)

_FILLER_RE = re.compile(
    r"^(?:no|nahi|nah|na|bas|done|that'?s\s+all|thats\s+all|theek\s+hai|ok|okay|"
    r"nothing|none|nope|all\s+good|let\s+the\s+architect\s+decide(?:\s+this\s+part)?)\.?$",
    re.IGNORECASE,
)


def _is_filler(text: str) -> bool:
    t = re.sub(r"\s+", " ", (text or "").strip())
    return not t or bool(_FILLER_RE.match(t))


_CLAUSE_SPLIT_RE = re.compile(
    r"\s*(?:,|;|\n|\b(?:and|but|aur|lekin|magar|with)\b|(?=\bwithout\b))\s*",
    re.IGNORECASE,
)

_NEGATOR_RE = re.compile(
    r"\b(?:no|not(?!\s+sure\b)|without|don'?t\s+(?:need|want)|do\s+not\s+(?:need|want)|not\s+needed|"
    r"nahi\s+chahiye|bhi\s+nahi|nahi|nahin|na)\b|\bkoi\b.*\bnahi\b",
    re.IGNORECASE,
)


def _normalize_clause(clause: str, num_pat: str) -> str:
    c = re.sub(r"\s+", " ", (clause or "").strip())
    if not c or _is_filler(c):
        return ""
    if _NEGATOR_RE.search(c):
        neg_items: List[str] = []
        for canon, pat in _NEGATABLE_FEATURES:
            if re.search(rf"\b{pat}\b", c, re.IGNORECASE):
                neg_items.append(f"no {canon}")
        return ", ".join(neg_items)

    c = re.sub(r"\b(?:actually|sorry|instead|not\s+sure|maybe|sure|zaroor|zarur|definitely|please|thanks|shukriya|ji|haan)\b", " ", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:make\s+it|change\s+(?:it\s+)?to)\b", " ", c, flags=re.IGNORECASE)
    c = re.sub(r"\bchh?ota\s+lawn\b", "small lawn", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:big|large|bara|bari)\s+lawn\b", "large lawn", c, flags=re.IGNORECASE)
    c = re.sub(r"\baadha\s+kanal\b", "10 marla", c, flags=re.IGNORECASE)
    c = re.sub(
        rf"\b({num_pat})\s+(marla|kanal)\b",
        lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} {m.group(2).lower()}",
        c,
        flags=re.IGNORECASE,
    )
    c = re.sub(
        rf"\b({num_pat})\s+manzil\b",
        lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} storey" + ("s" if _EXTENDED_NUM_WORDS[m.group(1).lower()] > 1 else ""),
        c,
        flags=re.IGNORECASE,
    )
    c = re.sub(r"\b(\d+)\s+manzil\b", r"\1 storeys", c, flags=re.IGNORECASE)
    c = re.sub(
        rf"\b({num_pat})\s+kamr[ae]y?\b",
        lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} rooms",
        c,
        flags=re.IGNORECASE,
    )
    c = re.sub(r"\b(\d+)\s+kamr[ae]y?\b", r"\1 rooms", c, flags=re.IGNORECASE)
    c = re.sub(
        rf"\b({num_pat})\s+gar(?:i|iyan|y)\b",
        lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]}-car porch",
        c,
        flags=re.IGNORECASE,
    )
    c = re.sub(r"\b(\d+)\s+gar(?:i|iyan|y)\b", r"\1-car porch", c, flags=re.IGNORECASE)
    c = re.sub(r"\b([a-zA-Z]+)\s+mein\b", r"in \1", c, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", c).strip(" ,")


def _normalize_interview_text(text: str) -> str:
    """Clause-level normalization: negations, Roman Urdu, plot number words, and corrections."""
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw or _is_filler(raw):
        return ""
    num_pat = "|".join(sorted(_EXTENDED_NUM_WORDS.keys(), key=len, reverse=True))
    clauses = [cl.strip() for cl in _CLAUSE_SPLIT_RE.split(raw) if cl and cl.strip()]
    out = [_normalize_clause(cl, num_pat) for cl in clauses]
    out = [x for x in out if x]
    return ", ".join(out)


_PLOT_SPEC_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*(?:marla|kanal|gaz|sq\.?\s*(?:ft|yd))|\d+\s*[x×\*]\s*\d+)\b",
    re.IGNORECASE,
)


def _is_relevant_turn(norm_txt: str) -> bool:
    if not norm_txt or _is_filler(norm_txt):
        return False
    return _has_design_signal(norm_txt, "new") or _has_design_signal(norm_txt, "refine")


def _build_conversation_brief(
    initial_prompt: str,
    history: List[Dict[str, str]],
    answers: Optional[Dict[str, str]] = None,
) -> str:
    """Combines initial prompt and relevant non-filler user messages into normalized English."""
    parts: List[str] = []

    def _add_part(raw_txt: str) -> None:
        norm_txt = _normalize_interview_text(raw_txt)
        if not _is_relevant_turn(norm_txt):
            return
        # If this turn supplies a new plot size, remove earlier plot-size tokens so corrections win
        if _PLOT_SPEC_RE.search(norm_txt):
            cleaned_parts = []
            for p in parts:
                p2 = _PLOT_SPEC_RE.sub("", p).strip(" ,")
                if p2:
                    cleaned_parts.append(p2)
            parts[:] = cleaned_parts
        if norm_txt not in parts:
            parts.append(norm_txt)

    if (initial_prompt or "").strip():
        _add_part(initial_prompt)
    for item in history or []:
        role = str(item.get("role") or "").lower()
        txt = str(item.get("text") or "").strip()
        if role in ("user", "client") and txt:
            _add_part(txt)
    for _, ans in (answers or {}).items():
        if ans:
            _add_part(ans)
    return " ".join(parts).strip()


def _is_skipped(topic: str, skipped: Optional[List[str]]) -> bool:
    for s in skipped or []:
        sl = str(s or "").strip().lower()
        if sl == topic or sl.startswith(topic + "_"):
            return True
    return False


def _canonical_topic(raw_topic: Optional[str], question_text: Optional[str] = None) -> str:
    t = str(raw_topic or "").strip().lower()
    if t in _TOPICS:
        return t
    for cand in _TOPICS:
        if t.startswith(cand):
            return cand
    q = str(question_text or "").lower()
    if "plot" in q or "marla" in q or "kanal" in q:
        return "plot_size"
    if "city" in q or "authority" in q or "located" in q:
        return "location"
    if "storey" in q or "floors" in q:
        return "storeys"
    if "bedroom" in q or "rooms" in q or "kitchen" in q:
        return "rooms"
    if "parking" in q or "porch" in q or "outdoor" in q or "lawn" in q:
        return "parking_and_outdoor"
    if "style" in q or "elevation" in q:
        return "style"
    return t or "unknown"


def _topic_asked_counts(history: List[Dict[str, str]]) -> Dict[str, int]:
    counts: Dict[str, int] = {t: 0 for t in _TOPICS}
    for h in history or []:
        if str(h.get("role") or "").lower() == "architect":
            topic = _canonical_topic(h.get("topic"), h.get("text"))
            if topic in counts:
                counts[topic] += 1
    return counts


def _coverage_map(
    compiled: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    skipped: Optional[List[str]],
    asked_counts: Dict[str, int],
) -> Dict[str, bool]:
    has_plot = bool(site.get("width_ft") and site.get("length_ft"))
    has_city = bool(re.search(
        r"\b(cda|lda|rda|dha|bahria|sbca|islamabad|lahore|rawalpindi|pindi|karachi|peshawar|multan|faisalabad|quetta)\b",
        compiled or "",
        re.IGNORECASE,
    ))
    has_floors = bool(site.get("storeys") or (parsed.get("portion") or {}).get("kind"))
    has_beds = bool(parsed.get("bedrooms") or re.search(r"\b\d+\s*(?:bed\s*rooms?|beds?|bed|rooms?)\b", compiled or "", re.I))
    has_parking = bool(
        parsed.get("cars_stated")
        or parsed.get("porch_stated")
        or parsed.get("no_porch")
        or re.search(r"\b(porch|garage|lawn|terrace|no\s+porch)\b", compiled or "", re.I)
    )
    has_style = bool(site.get("style") or re.search(
        r"\b(modern|contemporary|minimalist|spanish|traditional|classical|colonial)\b",
        compiled or "",
        re.I,
    ))
    detected = {
        "plot_size": has_plot,
        "location": has_city,
        "storeys": has_floors,
        "rooms": has_beds,
        "parking_and_outdoor": has_parking,
        "style": has_style,
    }
    return {
        t: bool(detected[t] or (t != "plot_size" and (_is_skipped(t, skipped) or asked_counts.get(t, 0) >= 2)))
        for t in _TOPICS
    }


def _build_clean_compiled_brief(
    raw_combined: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
) -> str:
    if not raw_combined.strip():
        return ""
    reading = {
        "plot": site,
        "storeys": site.get("storeys"),
        "style": site.get("style"),
        "bedrooms": parsed.get("bedrooms"),
        "bathrooms": parsed.get("bathrooms"),
        "requirements": parsed,
    }
    umap = _understood_map(reading, raw_combined)
    shown = {k: v for k, v in umap.items() if v}
    if not shown:
        return raw_combined
    pairs = _format_new_from_understood(raw_combined, reading, shown)
    if pairs:
        return pairs[0][1]
    return raw_combined


def _fallback_architect_turn(
    compiled: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    turn_count: int,
    skipped: Optional[List[str]] = None,
    asked_counts: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    """Deterministic multi-turn fallback with loop guard."""
    counts = asked_counts or {}
    cov = _coverage_map(compiled, site, parsed, skipped, counts)

    if not cov["plot_size"]:
        reply = (
            "I still need your plot size before I can prepare the brief."
            if counts.get("plot_size", 0) >= 2
            else "What is the size of your plot (in Marla, Kanal, or width x depth in feet)?"
        )
        return {
            "architect_reply": reply,
            "why": "Everything is planned inside the plot, so I need its width and depth or Marla size.",
            "placeholder": "e.g. 5 Marla (25x45 ft), or 10 Marla (35x65 ft)",
            "topic": "plot_size",
            "options": ["5 Marla (25x45 ft)", "7 Marla (30x52.5 ft)", "10 Marla (35x65 ft)", "1 Kanal (50x90 ft)"],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    if not cov["location"]:
        return {
            "architect_reply": "Which city or housing authority is this plot in?",
            "why": "Setbacks and ground coverage rules depend on the local authority (CDA, LDA, DHA, RDA, Bahria).",
            "placeholder": "e.g. CDA Islamabad, LDA Lahore, DHA Phase 6 Lahore",
            "topic": "location",
            "options": ["CDA Islamabad", "LDA Lahore", "DHA Lahore", "Bahria Town Rawalpindi", "RDA Rawalpindi"],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    if not cov["storeys"]:
        w = site.get("width_ft")
        l = site.get("length_ft")
        dim_txt = f" on your {w:g}' x {l:g}' plot" if (w and l) else ""
        return {
            "architect_reply": f"How many floors (storeys) would you like to build{dim_txt}?",
            "why": "It decides whether we need a staircase and how rooms are distributed vertically.",
            "placeholder": "e.g. Single storey, or double storey (ground + first floor)",
            "topic": "storeys",
            "options": ["Single storey", "Double storey (Ground + First)", "Triple storey"],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    if not cov["rooms"]:
        return {
            "architect_reply": "How many bedrooms or rooms do you want in total, along with kitchen and lounge spaces?",
            "why": "Rooms take most of the floor area — the layout is arranged around them.",
            "placeholder": "e.g. 4 bedrooms with attached baths, drawing room, TV lounge, kitchen",
            "topic": "rooms",
            "options": [
                "3 bedrooms, TV lounge, kitchen",
                "4 bedrooms, drawing room, TV lounge, kitchen",
                "5 bedrooms, drawing, dining, kitchen, dirty kitchen",
            ],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    if not cov["parking_and_outdoor"]:
        return {
            "architect_reply": "What car parking and outdoor spaces would you like?",
            "why": "This shapes front setbacks, car porch width, and open-to-sky lawn or terrace space.",
            "placeholder": "e.g. 1-car porch and small lawn, or no car porch",
            "topic": "parking_and_outdoor",
            "options": ["1-car porch, small lawn", "2-car porch, lawn & rooftop terrace", "No car porch (full room coverage)"],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    if not cov["style"]:
        return {
            "architect_reply": "Which architectural style do you prefer for the elevation?",
            "why": "It guides the front facade massing, window proportions, and materials.",
            "placeholder": "e.g. Modern Contemporary, Spanish Villa, Minimalist",
            "topic": "style",
            "options": ["Modern Contemporary", "Minimalist", "Spanish Villa", "Traditional Pakistani"],
            "compiled_brief": compiled,
            "interview_complete": False,
        }
    return {
        "architect_reply": "Thanks, I have everything I need. Review the brief below and press Prepare Design Brief.",
        "why": "",
        "placeholder": "",
        "topic": "brief_complete",
        "options": [],
        "compiled_brief": compiled,
        "interview_complete": True,
    }


def conduct_architect_interview(
    prompt: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    answers: Optional[Dict[str, str]] = None,
    skipped: Optional[List[str]] = None,
    message: Optional[str] = None,
    llm_call_fn: Optional[Callable[[str], Optional[Union[str, Dict[str, Any]]]]] = None,
    brief: Optional[str] = None,
    user_message: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Runs one turn of the pure text-based AI Civil Architect interview.
    """
    seed_prompt = prompt if prompt else (brief or "")
    incoming_msg = message if message is not None else user_message

    hist: List[Dict[str, str]] = [
        {k: v for k, v in h.items() if k in ("role", "text", "topic")}
        for h in (history or [])
        if str(h.get("text") or "").strip()
    ]
    if incoming_msg and incoming_msg.strip():
        if not hist or hist[-1].get("role") != "user" or hist[-1].get("text") != incoming_msg.strip():
            hist.append({"role": "user", "text": incoming_msg.strip()})

    raw_combined = _build_conversation_brief(seed_prompt, hist, answers)
    pre_site = read_site(raw_combined)
    pre_parsed = parse_brief(
        raw_combined,
        pre_site.get("width_ft") or 0,
        pre_site.get("length_ft") or 0,
        int(pre_site.get("storeys") or 0),
        0,
        0,
    )
    user_turns = sum(1 for h in hist if h["role"] in ("user", "client"))
    asked_counts = _topic_asked_counts(hist)
    cov = _coverage_map(raw_combined, pre_site, pre_parsed, skipped, asked_counts)

    llm_result: Optional[Dict[str, Any]] = None
    if llm_call_fn is not None:
        convo_text = "\n".join(
            f"{'ARCHITECT' if h['role'] == 'architect' else 'CLIENT'}: {h['text']}"
            for h in hist[-14:]
        ) or "(Interview just started)"
        understood_items = [x.strip() for x in (pre_parsed.get("understood_as") or "").split("·") if x.strip()]
        understood_text = "\n".join(f"- {u}" for u in understood_items) or "- Nothing extracted yet"
        skip_note = (
            f"\nThe client skipped / asked the architect to decide on: {', '.join(skipped)}."
            if skipped else ""
        )
        rag_block = ""
        try:
            rag = build_planner_context(
                raw_combined or seed_prompt,
                float(pre_site.get("width_ft") or 0),
                float(pre_site.get("length_ft") or 0),
                int(pre_site.get("storeys") or 0),
                top_k=4,
            )
            if rag.get("context_text"):
                rag_block = "\n\n" + rag["context_text"]
        except Exception:
            rag_block = ""
        interview_prompt = f"""You are a seasoned Civil Engineer and Residential Architect conducting a 1-on-1 text-based design interview with a client.
Your goal is to understand the client's site, location/place, and exact desires, help them think through practical civil/architectural layout decisions, and maintain a clean, comprehensive design brief that our CAD engine will use to draw the 2D floor plans.

=== CORE PRINCIPLES ===
1. PLANNER BRAIN, NEVER A STOPPER: Use the retrieved Pakistan regional/society knowledge below to ask smart, locally relevant architectural questions. NEVER block, refuse, or force bylaws on a client.
2. KEEP MARLA & SIZING TERMS: Understand Pakistani/regional sizing terms naturally (1 Marla = {MARLA_SQFT:g} sq ft).
3. ONE FOCUSED QUESTION AT A TIME: Ask ONE concise, practical civil/architectural question per turn in plain English, plus a short 1-sentence `why` and `placeholder`.
4. COMPILED BRIEF: Every turn, output an updated `compiled_brief` paragraph in plain English that combines everything the client has stated so far. Never drop details or add filler.{rag_block}

=== CLIENT'S CURRENT BRIEF ===
"{(seed_prompt or '').strip()}"

=== CONVERSATION HISTORY SO FAR ===
{convo_text}{skip_note}

=== WHAT THE PARSER CURRENTLY DETECTS ===
{understood_text}

Return ONLY valid JSON matching this exact structure:
{{
  "architect_reply": "<next single clear civil-architect question, or completion message if interview_complete is true>",
  "why": "<1 short sentence explaining why this question matters>",
  "placeholder": "<short example answer>",
  "topic": "<one of: plot_size, location, storeys, rooms, parking_and_outdoor, style, brief_complete>",
  "compiled_brief": "<complete plain-English architectural brief>",
  "interview_complete": <true if complete, false otherwise>
}}"""
        raw = llm_call_fn(interview_prompt)
        if isinstance(raw, dict):
            llm_result = raw
        elif isinstance(raw, str) and raw.strip():
            m = re.search(r"\{.*\}", raw, re.S)
            if m:
                try:
                    data = json.loads(m.group(0))
                    if isinstance(data, dict):
                        llm_result = data
                except Exception:
                    llm_result = None

    fallback_turn = _fallback_architect_turn(
        raw_combined, pre_site, pre_parsed, user_turns, skipped=skipped, asked_counts=asked_counts
    )
    if llm_result is None:
        llm_result = fallback_turn
    else:
        llm_topic = _canonical_topic(llm_result.get("topic"), llm_result.get("architect_reply"))
        llm_done = bool(llm_result.get("interview_complete", False))
        # Loop guard & topic-coverage check on LLM choice
        if not llm_done and (cov.get(llm_topic) or asked_counts.get(llm_topic, 0) >= 2):
            llm_result = fallback_turn
        elif llm_done and not cov["plot_size"]:
            llm_result = fallback_turn

    # Always build clean compiled brief from understood facts (dropping filler like "bas", "no")
    compiled_brief = _build_clean_compiled_brief(raw_combined, pre_site, pre_parsed)
    if not compiled_brief:
        cand_llm = str(llm_result.get("compiled_brief") or "").strip()
        compiled_brief = cand_llm if not _is_filler(cand_llm) else ""

    site = read_site(compiled_brief or raw_combined)
    parsed = parse_brief(
        compiled_brief or raw_combined,
        site.get("width_ft") or 0,
        site.get("length_ft") or 0,
        int(site.get("storeys") or 0),
        0,
        0,
    )
    has_plot = bool(site.get("width_ft") and site.get("length_ft"))
    interview_complete = bool(llm_result.get("interview_complete", False)) and has_plot
    architect_reply = str(
        llm_result.get("architect_reply")
        or llm_result.get("architect_message")
        or ""
    ).strip()
    if interview_complete:
        if not architect_reply:
            architect_reply = "Thanks, I have everything I need. Review the brief below and press Prepare Design Brief."
    elif "thanks, i have everything i need" in architect_reply.lower():
        architect_reply = "I still need your plot size before I can prepare the brief."
    why_text = str(llm_result.get("why") or "").strip()
    placeholder_text = str(llm_result.get("placeholder") or "Type your answer in your own words...").strip()
    topic = str(llm_result.get("topic") or f"q_{user_turns + 1}").strip()

    updated_history = list(hist)
    if architect_reply and (
        not updated_history
        or updated_history[-1].get("role") != "architect"
        or updated_history[-1].get("text") != architect_reply
    ):
        updated_history.append({"role": "architect", "text": architect_reply, "topic": topic})

    understood_str = parsed.get("understood_as") or ""
    understood_list = [x.strip() for x in understood_str.split("·") if x.strip()]

    questions: List[Dict[str, Any]] = []
    if not interview_complete and architect_reply:
        qid = f"{topic}_{user_turns + 1}"
        raw_opts = llm_result.get("options") if isinstance(llm_result.get("options"), list) else []
        questions.append({
            "id": qid,
            "question": architect_reply,
            "why": why_text,
            "options": raw_opts,
            "required": not has_plot,
            "free_text": {
                "placeholder": placeholder_text,
                "template": "{answer}",
            },
            "source": "ai",
        })

    covered_count = sum(1 for t in _TOPICS if cov.get(t))

    return {
        "compiled_brief": compiled_brief,
        "architect_reply": architect_reply,
        "architect_message": architect_reply,
        "topic": topic,
        "history": updated_history,
        "questions": questions,
        "understood": understood_list,
        "understood_as": understood_str,
        "progress": {"current": covered_count, "total": len(_TOPICS)},
        "parsed": {
            "plot_w": site.get("width_ft"),
            "plot_l": site.get("length_ft"),
            "area_marla": site.get("marla"),
            "floors": site.get("storeys"),
            "bedrooms": parsed.get("bedrooms"),
            "bathrooms": parsed.get("bathrooms"),
            "style": site.get("style"),
            "understood_as": understood_str,
        },
        "ready": has_plot,
        "interview_complete": interview_complete,
    }


def next_questions(
    prompt: str,
    answers: Optional[Dict[str, str]] = None,
    skipped: Optional[List[str]] = None,
    extra_questions: Optional[List[Dict[str, Any]]] = None,
    history: Optional[List[Dict[str, str]]] = None,
    message: Optional[str] = None,
    llm_call_fn: Optional[Callable[[str], Optional[Union[str, Dict[str, Any]]]]] = None,
) -> Dict[str, Any]:
    """Compatible entry point delegating to the pure text-based AI Civil Architect interview."""
    return conduct_architect_interview(
        prompt=prompt,
        history=history,
        answers=answers,
        skipped=skipped,
        message=message,
        llm_call_fn=llm_call_fn,
    )
