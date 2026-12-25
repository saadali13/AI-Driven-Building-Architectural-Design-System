"""
AI Civil Architect Interview Bot — Pure Text-Based Conversational Prompt Builder
================================================================================

Uses a single data-driven QUESTION_BANK (and optional LLM when available) with
deterministic multi-turn fallback, server-side answer validation, labelled
defaults on skip/loop-guard, and structured requirement outputs.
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

# Core 6 topics for backwards-compatible single-turn flow and progress tracking.
_TOPICS: Tuple[str, ...] = (
    "plot_size",
    "location",
    "storeys",
    "rooms",
    "parking_and_outdoor",
    "style",
)

# ---------------------------------------------------------------------------
# Single Source of Truth: QUESTION_BANK
# Every question the interview can ask is defined here so new questions can
# be added without changing control logic.
# Keys: id, text, hint, options, type, range, required, field, default,
#       default_label, depends_on, placeholder, min_marla
# ---------------------------------------------------------------------------
QUESTION_BANK: List[Dict[str, Any]] = [
    # --- Required (asked first, in this exact order) ---
    {
        "id": "plot_size",
        "text": "What is the size of your plot (in Marla, Kanal, or width x depth in feet)?",
        "hint": "Everything is planned inside the plot, so I need its width and depth or Marla size.",
        "options": ["5 Marla (25x45 ft)", "7 Marla (30x52.5 ft)", "10 Marla (35x65 ft)", "1 Kanal (50x90 ft)"],
        "type": "plot",
        "range": (2.0, 80.0),
        "required": True,
        "field": "plot_size",
        "default": None,
        "default_label": None,
        "depends_on": None,
        "placeholder": "e.g. 5 Marla (25x45 ft), or 10 Marla (35x65 ft)",
        "min_marla": 0.0,
    },
    {
        "id": "location",
        "text": "Which city or housing authority is this plot in?",
        "hint": "Setbacks and ground coverage rules depend on the local authority (CDA, LDA, DHA, RDA, Bahria).",
        "options": ["CDA Islamabad", "LDA Lahore", "DHA Lahore", "Bahria Town Rawalpindi", "RDA Rawalpindi"],
        "type": "choice_or_text",
        "range": None,
        "required": True,
        "field": "authority",
        "default": "LDA Lahore",
        "default_label": "LDA Lahore (usual default)",
        "depends_on": None,
        "placeholder": "e.g. CDA Islamabad, LDA Lahore, DHA Phase 6 Lahore",
        "min_marla": 0.0,
    },
    {
        "id": "storeys",
        "text": "How many floors (storeys) would you like to build?",
        "hint": "It decides whether we need a staircase and how rooms are distributed vertically.",
        "options": ["Single storey", "Double storey (Ground + First)", "Triple storey"],
        "type": "int",
        "range": (1, 4),
        "required": True,
        "field": "storeys",
        "default": "2 storeys",
        "default_label": "Double storey (2 floors, usual default)",
        "depends_on": None,
        "placeholder": "e.g. Single storey, or double storey (ground + first floor)",
        "min_marla": 0.0,
    },
    {
        "id": "rooms",
        "text": "How many bedrooms do you want in total (and per floor if more than one floor)?",
        "hint": "Rooms take most of the floor area — the layout is arranged around them.",
        "options": [
            "3 bedrooms, TV lounge, kitchen",
            "4 bedrooms, drawing room, TV lounge, kitchen",
            "5 bedrooms, drawing, dining, kitchen, dirty kitchen",
        ],
        "type": "int",
        "range": (1, 12),
        "required": True,
        "field": "bedrooms",
        "default": "3 bedrooms, TV lounge, kitchen",
        "default_label": "3 bedrooms with TV lounge and kitchen (usual default)",
        "depends_on": None,
        "placeholder": "e.g. 4 bedrooms (1 ground, 3 first) with drawing room, TV lounge, kitchen",
        "min_marla": 0.0,
    },
    # --- Core optional (kept in core 6 progress for compatibility) ---
    {
        "id": "parking_and_outdoor",
        "text": "What car parking and outdoor spaces would you like?",
        "hint": "This shapes front setbacks, car porch width, and open-to-sky lawn or terrace space.",
        "options": ["1-car porch, small lawn", "2-car porch, lawn & rooftop terrace", "No car porch"],
        "type": "cars_or_text",
        "range": (0, 6),
        "required": False,
        "field": "cars_stated",
        "default": "1-car porch, small lawn",
        "default_label": "1-car porch and small lawn (usual default)",
        "depends_on": None,
        "placeholder": "e.g. 1-car porch and small lawn, or no car porch",
        "min_marla": 0.0,
    },
    {
        "id": "style",
        "text": "Which architectural style do you prefer for the elevation?",
        "hint": "It guides the front facade massing, window proportions, and materials.",
        "options": ["Modern Contemporary", "Minimalist", "Spanish Villa", "Traditional Pakistani", "No preference"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "style",
        "default": "Modern Contemporary",
        "default_label": "Modern Contemporary (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Modern Contemporary, Spanish Villa, Minimalist",
        "min_marla": 0.0,
    },
    # --- Extended optional (engine-verified fields, max 5/round, max 2 rounds) ---
    {
        "id": "corner_plot",
        "text": "Is this a corner plot (two sides facing a road)?",
        "hint": "Corner plots have an extra front setback and allow a second entrance or side windows.",
        "options": ["Regular plot (one road)", "Corner plot (front + right road)", "Corner plot (front + left road)"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "corner",
        "default": "regular plot",
        "default_label": "Regular single-road plot (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Regular plot, or corner plot with road on right side",
        "min_marla": 0.0,
    },
    {
        "id": "facing",
        "text": "Which direction does the front of the plot face?",
        "hint": "Facing helps orient windows, living spaces, and sun shading.",
        "options": ["North", "South", "East", "West", "No preference"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "facing",
        "default": "no preference",
        "default_label": "No facing preference (usual default)",
        "depends_on": None,
        "placeholder": "e.g. North, East, or No preference",
        "min_marla": 0.0,
    },
    {
        "id": "separate_portions",
        "text": "Should the upper floor be a separate rentable portion or one family home?",
        "hint": "Separate portions need an independent stair lobby and kitchen on each floor.",
        "options": ["One family home", "Rentable upper portion", "Joint family (two kitchens)"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "portion",
        "default": "one family home",
        "default_label": "Single family home (usual default)",
        "depends_on": "storeys>=2",
        "placeholder": "e.g. One family home, or rentable upper portion",
        "min_marla": 0.0,
    },
    {
        "id": "separate_entrance",
        "text": "Do you need a separate entrance for the upper floor?",
        "hint": "A separate gate or exterior stair keeps ground and upper floors private.",
        "options": ["Yes, separate entrance", "No, shared main entrance"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "separate_entrance",
        "default": "shared main entrance",
        "default_label": "Shared main entrance (usual default)",
        "depends_on": "storeys>=2",
        "placeholder": "e.g. Yes, separate entrance for upper floor",
        "min_marla": 0.0,
    },
    {
        "id": "attached_bath",
        "text": "Should every bedroom have an attached bathroom?",
        "hint": "Attached bathrooms affect plumbing stack alignment and bedroom area.",
        "options": ["Yes, all bedrooms", "Master only + common bath", "No preference"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "attached_bath",
        "default": "all bedrooms with attached baths",
        "default_label": "Attached bathroom for every bedroom (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Yes, attached bath for every bedroom",
        "min_marla": 0.0,
    },
    {
        "id": "dressing_room",
        "text": "Would you like a dressing room attached to the master bedroom?",
        "hint": "Allocates dedicated wardrobe space between the master bedroom and bath.",
        "options": ["Yes, dressing room", "No, built-in wardrobes only"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "dressing",
        "default": "built-in wardrobes only",
        "default_label": "Built-in wardrobes (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Yes, master dressing room",
        "min_marla": 5.0,
    },
    {
        "id": "kitchen_type",
        "text": "What kind of kitchen layout do you prefer?",
        "hint": "Closed, dirty, or pantry kitchens change service wall layout and ventilation.",
        "options": ["Closed kitchen", "Open kitchen", "Closed + dirty kitchen", "Kitchen with pantry/store"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "dirty_kitchen",
        "default": "closed kitchen",
        "default_label": "Closed kitchen (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Closed kitchen with dirty kitchen or pantry",
        "min_marla": 0.0,
    },
    {
        "id": "drawing_dining",
        "text": "Should the drawing room and dining area be separate from the TV lounge?",
        "hint": "Controls guest privacy and how the central living zone is divided.",
        "options": ["Separate drawing & dining", "Drawing separate, dining in lounge", "Combined open lounge"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "drawing",
        "default": "separate drawing room, dining inside lounge",
        "default_label": "Separate drawing room, dining inside lounge (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Separate drawing room and dining room",
        "min_marla": 0.0,
    },
    {
        "id": "servant_quarter",
        "text": "Do you need a servant quarter with attached bath?",
        "hint": "Usually placed near the rear setback or rooftop with independent access.",
        "options": ["No servant quarter", "1 servant quarter", "Servant quarter on rooftop"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "servant",
        "default": "no servant quarter",
        "default_label": "No servant quarter (usual default)",
        "depends_on": None,
        "placeholder": "e.g. 1 servant quarter at rear",
        "min_marla": 7.0,
    },
    {
        "id": "guest_room",
        "text": "Would you like a dedicated guest room on the ground floor?",
        "hint": "Keeps visitor accommodation close to the drawing room and front entry.",
        "options": ["Yes, ground-floor guest room", "No separate guest room"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "guest",
        "default": "no separate guest room",
        "default_label": "No separate guest room (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Yes, guest room on ground floor",
        "min_marla": 5.0,
    },
    {
        "id": "study_room",
        "text": "Do you need a study or home office?",
        "hint": "Adds a quiet workspace sized for a desk and natural window light.",
        "options": ["No study", "Yes, small study/office"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "study",
        "default": "no study",
        "default_label": "No study (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Yes, small home office",
        "min_marla": 5.0,
    },
    {
        "id": "prayer_room",
        "text": "Would you like a small prayer room?",
        "hint": "Reserves a quiet alcove facing west when space allows.",
        "options": ["No prayer room", "Yes, prayer room"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "prayer",
        "default": "no prayer room",
        "default_label": "No prayer room (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Yes, small prayer room",
        "min_marla": 5.0,
    },
    {
        "id": "laundry_store",
        "text": "Do you need a dedicated laundry area or store room?",
        "hint": "Usually grouped with the kitchen and rear setback for easy drainage.",
        "options": ["Laundry + small store", "Store room only", "Laundry area only", "None"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "laundry",
        "default": "laundry area only",
        "default_label": "Compact laundry area (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Laundry and small store room",
        "min_marla": 0.0,
    },
    {
        "id": "basement",
        "text": "Do you want a basement?",
        "hint": "A basement adds floor area and cost; most authorities restrict it on very small plots.",
        "options": ["No basement", "Full basement", "Partial basement"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "basement",
        "default": "no basement",
        "default_label": "No basement (usual default)",
        "depends_on": None,
        "placeholder": "e.g. No basement, or full basement",
        "min_marla": 5.0,
    },
    {
        "id": "stair_position",
        "text": "Where would you prefer the staircase?",
        "hint": "Front stairs suit separate portions; middle stairs keep corridors shorter.",
        "options": ["No preference", "Front", "Middle", "Back"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "stair_location",
        "default": "no preference",
        "default_label": "Architect's choice (usual default)",
        "depends_on": "storeys>=2",
        "placeholder": "e.g. Front, middle, or back",
        "min_marla": 0.0,
    },
    {
        "id": "roof_use",
        "text": "How do you plan to use the roof?",
        "hint": "Affects mumty room sizing and parapet/terrace layout.",
        "options": ["Open terrace", "Covered room + terrace", "Water tank only"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "terrace",
        "default": "open terrace",
        "default_label": "Open roof terrace (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Open terrace, or covered room",
        "min_marla": 0.0,
    },
    {
        "id": "finishing_tier",
        "text": "What finishing quality tier are you targeting?",
        "hint": "Used to compute your construction cost estimate (economy, standard, or premium).",
        "options": ["Economy (C-grade)", "Standard (B-grade)", "Premium (A-grade)"],
        "type": "choice",
        "range": None,
        "required": False,
        "field": "tier",
        "default": "standard",
        "default_label": "Standard B-grade finishing (usual default)",
        "depends_on": None,
        "placeholder": "e.g. Economy, Standard, or Premium",
        "min_marla": 0.0,
    },
    {
        "id": "budget_range",
        "text": "What is your approximate construction budget (PKR), and is it a hard limit?",
        "hint": "Helps keep recommended finishes and optional spaces within budget.",
        "options": ["Under 1 crore", "1 to 2 crore", "2 to 4 crore", "Above 4 crore", "No fixed budget"],
        "type": "budget",
        "range": None,
        "required": False,
        "field": "budget",
        "default": "no fixed budget",
        "default_label": "No fixed budget limit (usual default)",
        "depends_on": None,
        "placeholder": "e.g. 1.5 crore hard limit, or no fixed budget",
        "min_marla": 0.0,
    },
]

_QUESTION_BY_ID: Dict[str, Dict[str, Any]] = {q["id"]: q for q in QUESTION_BANK}
_REQUIRED_IDS: Tuple[str, ...] = tuple(q["id"] for q in QUESTION_BANK if q["required"])
_OPTIONAL_EXTENDED_IDS: Tuple[str, ...] = tuple(
    q["id"] for q in QUESTION_BANK if not q["required"] and q["id"] not in _TOPICS
)

_MAX_OPTIONAL_PER_ROUND = 5
_MAX_OPTIONAL_ROUNDS = 2
_MAX_LLM_EXTRA_QUESTIONS = 2

_FILLER_RE = re.compile(
    r"^(?:no|nahi|nah|na|bas|done|that'?s\s+all|thats\s+all|theek\s+hai|ok|okay|"
    r"nothing|none|nope|all\s+good|let\s+the\s+architect\s+decide(?:\s+this\s+part)?|"
    r"skip(?:\s*[-—]\s*use\s+the\s+usual\s+choice)?)\.?$",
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

_NEG_NUM_BEDS_RE = re.compile(r"(?:^|\s)-\s*\d+\s*(?:bed\s*rooms?|beds?|bed|rooms?|kamr[ae]y?)\b", re.I)
_NEG_NUM_STOREYS_RE = re.compile(r"(?:^|\s)-\s*\d+\s*(?:storeys?|stories|story|floors?|manzil)\b", re.I)
_POS_NUM_STOREYS_RE = re.compile(r"\b(\d+)\s*(?:storeys?|stories|story|floors?|manzil)\b", re.I)
_POS_NUM_BEDS_RE = re.compile(r"\b(\d+)\s*(?:bed\s*rooms?|beds?|bed|rooms?|kamr[ae]y?)\b", re.I)
_POS_NUM_CARS_RE = re.compile(r"\b(\d+)\s*(?:-\s*)?(?:cars?|gar(?:i|iyan|y))\b", re.I)
_NEG_NUM_CARS_RE = re.compile(r"(?:^|\s)-\s*\d+\s*(?:-\s*)?(?:cars?|gar(?:i|iyan|y))\b", re.I)
_PLOT_SPEC_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*(?:marla|kanal|gaz|sq\.?\s*(?:ft|yd))|\d+\s*[x×\*]\s*\d+)\b",
    re.IGNORECASE,
)
_MAKE_CAR_ONLY_RE = re.compile(r"^\s*(?:make|build|give)\s+me\s+a\s+car\s*$", re.IGNORECASE)


def _normalize_clause(clause: str, num_pat: str) -> str:
    c = re.sub(r"\s+", " ", (clause or "").strip())
    if not c or _is_filler(c):
        return ""
    if _MAKE_CAR_ONLY_RE.match(c):
        return ""
    if _NEG_NUM_BEDS_RE.search(c) or _NEG_NUM_STOREYS_RE.search(c) or _NEG_NUM_CARS_RE.search(c):
        return ""
    if _NEGATOR_RE.search(c):
        neg_items: List[str] = []
        for canon, pat in _NEGATABLE_FEATURES:
            if re.search(rf"\b{pat}\b", c, re.IGNORECASE):
                neg_items.append(f"no {canon}")
        return ", ".join(neg_items)

    c = re.sub(
        r"\b(?:actually|sorry|instead|not\s+sure|maybe|sure|zaroor|zarur|definitely|please|thanks|shukriya|ji|haan)\b",
        " ",
        c,
        flags=re.IGNORECASE,
    )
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


def _is_relevant_turn(norm_txt: str) -> bool:
    if not norm_txt or _is_filler(norm_txt):
        return False
    return _has_design_signal(norm_txt, "new") or _has_design_signal(norm_txt, "refine")


def _validate_answer(topic: str, raw_text: str) -> Optional[str]:
    """Validate an incoming user answer against QUESTION_BANK rules.

    Returns a polite plain-English error message if invalid, or None if valid.
    """
    txt = (raw_text or "").strip()
    if not txt or _is_filler(txt):
        return None
    if _MAKE_CAR_ONLY_RE.match(txt):
        if topic == "plot_size":
            return "Please enter your plot size first (for example, 5 Marla 25x45 ft or 10 Marla 35x65 ft)."
        return "That doesn't look like a house detail I can use. Please pick one of the options or type a short answer."

    if _NEG_NUM_BEDS_RE.search(txt):
        return "Bedrooms cannot be negative. Please enter a number from 1 to 12 (for example, 3 bedrooms)."
    if _NEG_NUM_STOREYS_RE.search(txt):
        return "Storeys cannot be negative. Please enter a number from 1 to 4 (for example, 2 storeys)."
    if _NEG_NUM_CARS_RE.search(txt):
        return "Car spaces cannot be negative. Please enter 0 to 6 (or say no car porch)."

    m_st = _POS_NUM_STOREYS_RE.search(txt)
    if m_st:
        val = int(m_st.group(1))
        if val < 1 or val > 4:
            return f"{val} storeys is outside the supported residential range (1 to 4 storeys). Please choose between 1 and 4."

    m_bd = _POS_NUM_BEDS_RE.search(txt)
    if m_bd:
        val = int(m_bd.group(1))
        if val < 1 or val > 12:
            return f"{val} bedrooms is outside the supported range (1 to 12 bedrooms). Please choose between 1 and 12."

    m_cr = _POS_NUM_CARS_RE.search(txt)
    if m_cr:
        val = int(m_cr.group(1))
        if val > 6:
            return f"{val} cars is above the residential porch limit (0 to 6 cars). Please enter a smaller number."

    if topic == "plot_size" and _PLOT_SPEC_RE.search(txt):
        s = read_site(txt)
        marla = s.get("marla")
        if marla is not None and (marla < 2.0 or marla > 80.0):
            return f"{marla:g} Marla is outside the supported residential plot range (2 to 80 Marla)."

    return None


def _build_conversation_brief(
    initial_prompt: str,
    history: List[Dict[str, str]],
    answers: Optional[Dict[str, str]] = None,
) -> str:
    """Combines initial prompt and relevant non-filler user messages into normalized English."""
    parts: List[str] = []

    def _add_part(raw_txt: str) -> None:
        if _validate_answer("general", raw_txt) is not None and not _PLOT_SPEC_RE.search(raw_txt):
            # Still keep valid clauses if mixed; strip negative-number tokens only
            cleaned = _NEG_NUM_BEDS_RE.sub("", raw_txt)
            cleaned = _NEG_NUM_STOREYS_RE.sub("", cleaned)
            cleaned = _NEG_NUM_CARS_RE.sub("", cleaned)
            raw_txt = cleaned.strip()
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
    if t in _QUESTION_BY_ID:
        return t
    for cand in _QUESTION_BY_ID:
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
    counts: Dict[str, int] = {q["id"]: 0 for q in QUESTION_BANK}
    for h in history or []:
        if str(h.get("role") or "").lower() == "architect":
            topic = _canonical_topic(h.get("topic"), h.get("text"))
            if topic in counts:
                counts[topic] += 1
    return counts


def _invalid_attempt_counts(history: List[Dict[str, str]]) -> Dict[str, int]:
    counts: Dict[str, int] = {q["id"]: 0 for q in QUESTION_BANK}
    last_topic: Optional[str] = None
    for h in history or []:
        role = str(h.get("role") or "").lower()
        if role == "architect":
            last_topic = _canonical_topic(h.get("topic"), h.get("text"))
        elif role in ("user", "client") and last_topic in counts:
            if _validate_answer(last_topic, str(h.get("text") or "")) is not None:
                counts[last_topic] += 1
    return counts


def _coverage_map(
    compiled: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    skipped: Optional[List[str]],
    asked_counts: Dict[str, int],
    invalid_counts: Optional[Dict[str, int]] = None,
) -> Tuple[Dict[str, bool], Dict[str, str]]:
    """Returns (coverage_by_topic, assumed_defaults_by_topic)."""
    inv = invalid_counts or {}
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
    cov: Dict[str, bool] = {}
    assumed: Dict[str, str] = {}
    for t in _TOPICS:
        if detected[t]:
            cov[t] = True
            continue
        if t != "plot_size" and (_is_skipped(t, skipped) or asked_counts.get(t, 0) >= 2 or inv.get(t, 0) >= 2):
            cov[t] = True
            qdef = _QUESTION_BY_ID[t]
            if qdef.get("default_label"):
                assumed[t] = qdef["default_label"]
        else:
            cov[t] = False
    return cov, assumed


def _depends_met(qdef: Dict[str, Any], site: Dict[str, Any]) -> bool:
    marla = float(site.get("marla") or 0.0)
    if qdef.get("min_marla", 0.0) and marla and marla < float(qdef["min_marla"]):
        return False
    dep = qdef.get("depends_on")
    if dep == "storeys>=2":
        fl = int(site.get("storeys") or 0)
        return fl >= 2
    return True


def _select_optional_questions(
    compiled: str,
    site: Dict[str, Any],
    answers: Optional[Dict[str, str]],
    skipped: Optional[List[str]],
    round_num: int = 1,
) -> List[Dict[str, Any]]:
    """Selects up to 5 unanswered, relevant extended optional questions for the given round."""
    if round_num < 1 or round_num > _MAX_OPTIONAL_ROUNDS:
        return []
    low = (compiled or "").lower()
    ans_keys = {str(k).lower() for k in (answers or {}).keys()}
    pool: List[Dict[str, Any]] = []

    already_patterns = {
        "corner_plot": r"\bcorner\b",
        "facing": r"\b(north|south|east|west)\s*[- ]?facing\b|\bfacing\s+(north|south|east|west)\b",
        "separate_portions": r"\b(portion|joint\s+family|rentable)\b",
        "separate_entrance": r"\bseparate\s+entrance\b",
        "attached_bath": r"\battached\s+bath",
        "dressing_room": r"\bdressing\b",
        "kitchen_type": r"\b(open\s+kitchen|closed\s+kitchen|dirty\s+kitchen|pantry)\b",
        "drawing_dining": r"\b(drawing|dining)\b",
        "servant_quarter": r"\bservant\b",
        "guest_room": r"\bguest\s+room\b",
        "study_room": r"\b(study|office)\b",
        "prayer_room": r"\bprayer\b",
        "laundry_store": r"\b(laundry|store\s+room)\b",
        "basement": r"\bbasement\b",
        "stair_position": r"\bstair",
        "roof_use": r"\b(terrace|mumty|water\s+tank)\b",
        "finishing_tier": r"\b(economy|standard|premium|[abc]-grade)\b",
        "budget_range": r"\b(crore|lakh|pkr|budget)\b",
    }

    for qid in _OPTIONAL_EXTENDED_IDS:
        qdef = _QUESTION_BY_ID[qid]
        if qid in ans_keys or _is_skipped(qid, skipped):
            continue
        pat = already_patterns.get(qid)
        if pat and re.search(pat, low, re.I):
            continue
        if not _depends_met(qdef, site):
            continue
        pool.append({
            "id": qdef["id"],
            "question": qdef["text"],
            "why": qdef["hint"],
            "options": list(qdef["options"]),
            "type": qdef["type"],
            "range": qdef["range"],
            "required": False,
            "field": qdef["field"],
            "default": qdef["default"],
            "default_label": qdef["default_label"],
            "free_text": {"placeholder": qdef["placeholder"], "template": "{answer}"},
            "source": "rule",
        })

    start = (round_num - 1) * _MAX_OPTIONAL_PER_ROUND
    return pool[start:start + _MAX_OPTIONAL_PER_ROUND]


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


def _validate_llm_options(raw_opts: Any, topic: str) -> List[str]:
    if isinstance(raw_opts, list):
        cleaned = [str(o).strip() for o in raw_opts if str(o).strip()][:5]
        if len(cleaned) >= 2:
            return cleaned
    qdef = _QUESTION_BY_ID.get(topic)
    if qdef:
        return list(qdef["options"])
    return []


def _fallback_architect_turn(
    compiled: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    turn_count: int,
    skipped: Optional[List[str]] = None,
    asked_counts: Optional[Dict[str, int]] = None,
    invalid_counts: Optional[Dict[str, int]] = None,
    assumed: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Deterministic multi-turn fallback driven by QUESTION_BANK with loop guard."""
    counts = asked_counts or {}
    cov, auto_assumed = _coverage_map(compiled, site, parsed, skipped, counts, invalid_counts)
    assumed_map = assumed if assumed is not None else auto_assumed

    for topic in _TOPICS:
        if not cov[topic]:
            qdef = _QUESTION_BY_ID[topic]
            reply = qdef["text"]
            if topic == "plot_size" and counts.get("plot_size", 0) >= 2:
                reply = "I still need your plot size before I can prepare the prompt."
            elif topic == "storeys":
                w, l = site.get("width_ft"), site.get("length_ft")
                if w and l:
                    reply = f"How many floors (storeys) would you like to build on your {w:g}' x {l:g}' plot?"
            return {
                "architect_reply": reply,
                "why": qdef["hint"],
                "placeholder": qdef["placeholder"],
                "topic": topic,
                "options": list(qdef["options"]),
                "compiled_brief": compiled,
                "interview_complete": False,
            }

    if assumed_map:
        notes = ", ".join(assumed_map.values())
        reply = f"Thanks, I have everything I need. I used these usual defaults: {notes}. Review your prompt below and press Prepare Design Prompt."
    else:
        reply = "Thanks, I have everything I need. Review your prompt below and press Prepare Design Prompt."
    return {
        "architect_reply": reply,
        "why": "",
        "placeholder": "",
        "topic": "brief_complete",
        "options": [],
        "compiled_brief": compiled,
        "interview_complete": True,
    }


def _extract_requirements_fields(
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    answers: Optional[Dict[str, str]],
    assumed: Dict[str, str],
) -> Dict[str, Any]:
    fields: Dict[str, Any] = {
        "plot_size": f"{site.get('width_ft')}x{site.get('length_ft')}" if site.get("width_ft") and site.get("length_ft") else None,
        "authority": site.get("authority") or (answers or {}).get("location") or assumed.get("location"),
        "storeys": site.get("storeys"),
        "bedrooms": parsed.get("bedrooms"),
        "cars_stated": parsed.get("cars_stated"),
        "style": site.get("style"),
    }
    for q in QUESTION_BANK:
        fid = q["field"]
        qid = q["id"]
        if answers and qid in answers and answers[qid]:
            fields[fid] = answers[qid]
        elif fid not in fields or fields[fid] is None:
            if qid in assumed:
                fields[fid] = q.get("default")
    return fields


def conduct_architect_interview(
    prompt: str = "",
    history: Optional[List[Dict[str, str]]] = None,
    answers: Optional[Dict[str, str]] = None,
    skipped: Optional[List[str]] = None,
    message: Optional[str] = None,
    llm_call_fn: Optional[Callable[[str], Optional[Union[str, Dict[str, Any]]]]] = None,
    brief: Optional[str] = None,
    user_message: Optional[str] = None,
    round_num: int = 1,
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
    last_architect_topic = "plot_size"
    for h in reversed(hist):
        if str(h.get("role") or "").lower() == "architect":
            last_architect_topic = _canonical_topic(h.get("topic"), h.get("text"))
            break

    validation_error: Optional[str] = None
    if incoming_msg and incoming_msg.strip():
        msg_clean = incoming_msg.strip()
        if not hist or hist[-1].get("role") != "user" or hist[-1].get("text") != msg_clean:
            hist.append({"role": "user", "text": msg_clean})
        validation_error = _validate_answer(last_architect_topic, msg_clean)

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
    invalid_counts = _invalid_attempt_counts(hist)
    cov, assumed = _coverage_map(raw_combined, pre_site, pre_parsed, skipped, asked_counts, invalid_counts)

    # Clear validation error if the topic just defaulted on its 2nd invalid try
    if validation_error and invalid_counts.get(last_architect_topic, 0) >= 2 and last_architect_topic != "plot_size":
        validation_error = None

    llm_extra_asked = sum(
        1 for h in hist
        if str(h.get("role") or "").lower() == "architect"
        and str(h.get("topic") or "").startswith("ai_extra")
    )

    llm_result: Optional[Dict[str, Any]] = None
    if llm_call_fn is not None and validation_error is None:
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
Your goal is to understand the client's site, location/place, and exact desires, help them think through practical civil/architectural layout decisions, and maintain a clean, comprehensive design prompt that our CAD engine will use to draw the 2D floor plans.

=== CORE PRINCIPLES ===
1. PLANNER BRAIN, NEVER A STOPPER: Use the retrieved Pakistan regional/society knowledge below to ask smart, locally relevant architectural questions. NEVER block, refuse, or force bylaws on a client.
2. KEEP MARLA & SIZING TERMS: Understand Pakistani/regional sizing terms naturally (1 Marla = {MARLA_SQFT:g} sq ft).
3. ONE FOCUSED QUESTION AT A TIME: Ask ONE concise, practical civil/architectural question per turn in plain English, plus a short 1-sentence `why`, `placeholder`, and 2 to 5 short `options` quick-pick answers.
4. COMPILED PROMPT: Every turn, output an updated `compiled_brief` paragraph in plain English that combines everything the client has stated so far. Never drop details or add filler.{rag_block}

=== CLIENT'S CURRENT PROMPT ===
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
  "options": ["<short option 1>", "<short option 2>", "<short option 3>"],
  "topic": "<one of: plot_size, location, storeys, rooms, parking_and_outdoor, style, brief_complete>",
  "compiled_brief": "<complete plain-English architectural prompt>",
  "interview_complete": <true if complete, false otherwise>
}}"""
        try:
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
        except Exception:
            # Graceful fallback to rule-based turn; never surface technical LLM errors.
            llm_result = None

    fallback_turn = _fallback_architect_turn(
        raw_combined,
        pre_site,
        pre_parsed,
        user_turns,
        skipped=skipped,
        asked_counts=asked_counts,
        invalid_counts=invalid_counts,
        assumed=assumed,
    )
    if llm_result is None or validation_error is not None:
        llm_result = fallback_turn
    else:
        llm_topic = _canonical_topic(llm_result.get("topic"), llm_result.get("architect_reply"))
        llm_done = bool(llm_result.get("interview_complete", False))
        # Loop guard & topic-coverage check on LLM choice
        if not llm_done and (cov.get(llm_topic) or asked_counts.get(llm_topic, 0) >= 2):
            llm_result = fallback_turn
        elif not llm_done and llm_topic.startswith("ai_extra") and llm_extra_asked >= _MAX_LLM_EXTRA_QUESTIONS:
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
    interview_complete = bool(llm_result.get("interview_complete", False)) and has_plot and validation_error is None
    architect_reply = str(
        llm_result.get("architect_reply")
        or llm_result.get("architect_message")
        or ""
    ).strip()
    if interview_complete:
        if not architect_reply:
            architect_reply = "Thanks, I have everything I need. Review your prompt below and press Prepare Design Prompt."
    elif "thanks, i have everything i need" in architect_reply.lower():
        architect_reply = "I still need your plot size before I can prepare the prompt."
    why_text = str(llm_result.get("why") or "").strip()
    placeholder_text = str(llm_result.get("placeholder") or "Type your answer in your own words...").strip()
    topic = str(llm_result.get("topic") or f"q_{user_turns + 1}").strip()
    options_list = _validate_llm_options(llm_result.get("options"), topic)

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
        qdef = _QUESTION_BY_ID.get(topic, {})
        questions.append({
            "id": qid,
            "topic": topic,
            "question": architect_reply,
            "why": why_text,
            "options": options_list,
            "required": bool(qdef.get("required", not has_plot)),
            "field": qdef.get("field", topic),
            "default": qdef.get("default"),
            "default_label": qdef.get("default_label"),
            "free_text": {
                "placeholder": placeholder_text,
                "template": "{answer}",
            },
            "source": "rule" if llm_call_fn is None else "ai",
        })

    covered_count = sum(1 for t in _TOPICS if cov.get(t))
    display_current = len(_TOPICS) if interview_complete else min(len(_TOPICS), max(1, covered_count + 1))

    optional_questions = _select_optional_questions(
        compiled_brief or raw_combined,
        site,
        answers=answers,
        skipped=skipped,
        round_num=round_num,
    )

    requirements_fields = _extract_requirements_fields(site, parsed, answers, assumed)

    return {
        "compiled_brief": compiled_brief,
        "architect_reply": architect_reply,
        "architect_message": architect_reply,
        "topic": topic,
        "history": updated_history,
        "questions": questions,
        "optional_questions": optional_questions,
        "round": max(1, min(_MAX_OPTIONAL_ROUNDS, int(round_num or 1))),
        "understood": understood_list,
        "understood_as": understood_str,
        "progress": {
            "current": len(_TOPICS) if interview_complete else display_current,
            "total": len(_TOPICS),
        },
        "question_number": display_current,
        "validation_error": validation_error,
        "assumed_defaults": [
            {"id": k, "label": v, "value": _QUESTION_BY_ID[k].get("default")}
            for k, v in assumed.items()
        ],
        "requirements_fields": requirements_fields,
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
    round_num: int = 1,
) -> Dict[str, Any]:
    """Compatible entry point delegating to the pure text-based AI Civil Architect interview."""
    return conduct_architect_interview(
        prompt=prompt,
        history=history,
        answers=answers,
        skipped=skipped,
        message=message,
        llm_call_fn=llm_call_fn,
        round_num=round_num,
    )
