"""
AI Civil Architect Interview Bot — Pure Text-Based Conversational Prompt Builder
================================================================================

Uses a single data-driven QUESTION_BANK (Stages 1-4: Basics, Intent follow-ups,
Architect questions A-G, Style & Finish), rule-based intent analysis (optional
validated AI ordering when available), server-side validation, labelled defaults
on skip/loop-guard, and deterministic build_final_prompt() separating generator
inputs from notes_for_architect.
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

def _q(
    qid: str,
    stage: int,
    group: str,
    text: str,
    hint: str,
    options: List[str],
    field: str,
    effect: str,
    *,
    qtype: str = "choice",
    qrange: Any = None,
    required: bool = False,
    default: Optional[str] = None,
    default_label: Optional[str] = None,
    depends_on: Optional[str] = None,
    placeholder: str = "",
    min_marla: float = 0.0,
) -> Dict[str, Any]:
    return {
        "id": qid,
        "stage": stage,
        "group": group,
        "text": text,
        "hint": hint,
        "options": options,
        "type": qtype,
        "range": qrange,
        "required": required,
        "field": field,
        "default": default,
        "default_label": default_label,
        "depends_on": depends_on,
        "placeholder": placeholder or "Type your answer in your own words...",
        "min_marla": min_marla,
        "effect": effect,  # "affects_design" | "architect_note"
    }

# ---------------------------------------------------------------------------
# Single Source of Truth: QUESTION_BANK (Stages 1 - 4)
# ---------------------------------------------------------------------------
QUESTION_BANK: List[Dict[str, Any]] = [
    # Stage 1 — Basics (asked first in order if missing)
    _q("plot_size", 1, "basics",
       "What is the size of your plot (in Marla, Kanal, or width x depth in feet)?",
       "Everything is planned inside the plot, so I need its width and depth or Marla size.",
       ["5 Marla (25x45 ft)", "7 Marla (30x55 ft)", "10 Marla (35x65 ft)", "1 Kanal (50x90 ft)"],
       "plot_size", "affects_design", qtype="plot", qrange=(2.0, 80.0), required=True,
       placeholder="e.g. 5 Marla (25x45 ft), or 10 Marla (35x65 ft)"),
    _q("location", 1, "basics",
       "Which city or housing authority is this plot in (plus phase or block if a society)?",
       "Setbacks and ground coverage rules depend on the local authority (CDA, LDA, DHA, RDA, PDA, QDA, Bahria Town Rawalpindi/Islamabad).",
       ["CDA Islamabad", "LDA Lahore", "DHA Lahore", "DHA Islamabad-Rawalpindi", "Bahria Town Rawalpindi", "RDA Rawalpindi", "KDA / SBCA Karachi", "DHA Karachi", "FDA Faisalabad", "DHA Multan", "DHA Gujranwala",
        "PDA Peshawar", "DHA Peshawar", "QDA Quetta", "DHA Quetta", "Other / not listed"],
       "authority", "affects_design", qtype="choice_or_text", required=True,
       default=None, default_label="Authority not set — please confirm",
       placeholder="e.g. CDA Islamabad, LDA Lahore, DHA Phase 6 Lahore, Bahria Town Rawalpindi"),
    _q("corner_plot", 1, "basics",
       "Is this a corner plot (two sides facing a road)?",
       "Corner plots have an extra front setback and allow a second entrance or side windows.",
       ["Regular plot (one road)", "Corner plot (front + right road)", "Corner plot (front + left road)"],
       "corner", "affects_design", default="regular plot",
       default_label="Regular single-road plot (usual default)",
       placeholder="e.g. Regular plot, or corner plot with road on right side"),
    _q("facing", 1, "basics",
       "Which direction does the front of the plot face?",
       "Helps your architect orient windows and plan sun shading.",
       ["North", "South", "East", "West", "No preference"],
       "facing", "architect_note", default="no preference",
       default_label="No facing preference (architect note)"),
    _q("storeys", 1, "basics",
       "How many floors (storeys) would you like to build?",
       "It decides whether we need a staircase and how rooms are distributed vertically.",
       ["Single storey", "Double storey (Ground + First)", "Triple storey"],
       "storeys", "affects_design", qtype="int", qrange=(1, 4), required=True,
       default="2 storeys", default_label="Double storey (2 floors, usual default)",
       placeholder="e.g. Single storey, or double storey (ground + first floor)"),
    _q("rooms", 1, "basics",
       "How many bedrooms do you want in total (and per floor if more than one floor)?",
       "Rooms take most of the floor area — the layout is arranged around them.",
       ["2 bedrooms", "3 bedrooms", "4 bedrooms", "5 bedrooms"],
       "bedrooms", "affects_design", qtype="int", qrange=(1, 12), required=True,
       default="3 bedrooms, TV lounge, kitchen",
       default_label="3 bedrooms with TV lounge and kitchen (usual default)",
       placeholder="e.g. 4 bedrooms (1 ground, 3 first) with drawing room, TV lounge, kitchen"),
    _q("kitchen_type", 1, "basics",
       "How many kitchens and what kitchen layout do you prefer?",
       "Closed, dirty, or pantry kitchens change service wall layout and ventilation.",
       ["1 closed kitchen", "1 open kitchen", "Closed + dirty kitchen", "Kitchen with pantry", "2 kitchens (one per floor)"],
       "dirty_kitchen", "affects_design", default="closed kitchen",
       default_label="1 closed kitchen (usual default)",
       placeholder="e.g. Closed kitchen with dirty kitchen or pantry"),
    _q("attached_bath", 1, "basics",
       "Should every bedroom have an attached bathroom?",
       "Helps your architect plan bathroom privacy and plumbing walls.",
       ["Yes, all bedrooms", "Master only + common bath", "No preference"],
       "attached_bath", "architect_note", default="all bedrooms with attached baths",
       default_label="Attached bathroom for every bedroom (architect note)"),

    # Stage 2 — Intent follow-ups
    _q("parking_and_outdoor", 2, "intent",
       "What car parking and outdoor spaces would you like?",
       "This shapes front setbacks, car porch width, and open-to-sky lawn or terrace space.",
       ["1-car porch, small lawn", "2-car porch, lawn & rooftop terrace", "No car porch"],
       "cars_stated", "affects_design", qtype="cars_or_text", qrange=(0, 6),
       default="1-car porch, small lawn", default_label="1-car porch and small lawn (usual default)",
       placeholder="e.g. 1-car porch and small lawn, or no car porch"),
    _q("separate_portions", 2, "intent",
       "Should the upper floor be a separate rentable portion (with separate entrance and kitchen) or one family home?",
       "Helps your architect plan separate family living, entrance, and kitchen access.",
       ["One family home", "Rentable upper portion (separate entrance & kitchen)", "Joint family (two kitchens)"],
       "separate_portions", "architect_note", depends_on="storeys>=2",
       default="one family home", default_label="Single family home (usual default)"),
    _q("drawing_dining", 2, "intent",
       "Should the drawing room and dining area be separate from the TV lounge?",
       "Controls guest privacy and how the central living zone is divided.",
       ["Separate drawing & dining", "Drawing separate, dining in lounge", "Combined open lounge"],
       "drawing", "affects_design", default="separate drawing room, dining inside lounge",
       default_label="Separate drawing room, dining inside lounge (usual default)"),
    _q("servant_quarter", 2, "intent",
       "Do you need a servant quarter with attached bath?",
       "Usually placed near the rear setback or rooftop with independent access.",
       ["No servant quarter", "1 servant quarter", "Servant quarter on rooftop"],
       "servant", "affects_design", min_marla=7.0, default="no servant quarter",
       default_label="No servant quarter (usual default)"),
    _q("guest_room", 2, "intent",
       "Would you like a dedicated guest room on the ground floor?",
       "Helps your architect keep visitor rooms separate from family areas.",
       ["Yes, ground-floor guest room", "No separate guest room"],
       "guest", "architect_note", min_marla=5.0, default="no separate guest room",
       default_label="No separate guest room (architect note)"),
    _q("study_room", 2, "intent",
       "Do you need a study or home office (for working from home)?",
       "Adds a quiet workspace sized for a desk and natural window light.",
       ["No study", "Yes, small study/home office"],
       "study", "affects_design", min_marla=5.0, default="no study",
       default_label="No study (usual default)"),
    _q("prayer_room", 2, "intent",
       "Would you like a small prayer room?",
       "Reserves a quiet alcove facing west when space allows.",
       ["No prayer room", "Yes, prayer room"],
       "prayer", "affects_design", min_marla=5.0, default="no prayer room",
       default_label="No prayer room (usual default)"),
    _q("laundry_store", 2, "intent",
       "Do you need a dedicated laundry area or store room?",
       "Usually grouped with the kitchen and rear setback for easy drainage.",
       ["Laundry + small store", "Store room only", "Laundry area only", "None"],
       "laundry", "affects_design", default="laundry area only",
       default_label="Compact laundry area (usual default)"),
    _q("stair_position", 2, "intent",
       "Where would you prefer the staircase?",
       "Helps your architect decide how easy it is to reach upper floors.",
       ["No preference", "Front", "Middle", "Back"],
       "stair_location", "architect_note", depends_on="storeys>=2",
       default="no preference", default_label="Architect's choice (architect note)"),

    _q("roof_use", 2, "intent",
       "How do you plan to use the roof?",
       "Helps your architect plan rooftop shade, laundry, or sitting space.",
       ["Open terrace", "Covered room + terrace", "Water tank only, no terrace"],
       "roof_terrace", "architect_note", default="open terrace",
       default_label="Open roof terrace (architect note)"),
    # Stage 3 — Architect questions A–G (explicitly marked architect_note unless generator uses it)
    # A. Site
    _q("authority_phase_block", 3, "site", "Which phase, sector, or block is the plot in (if applicable)?",
       "Helps your architect check society-specific phase or block rules.",
       ["Phase 1–5", "Phase 6+", "Sector/Block specified in note", "Not applicable"], "authority_phase_block", "architect_note"),
    _q("road_width", 3, "site", "How wide is the street in front of your plot?",
       "Helps your architect size the driveway gate and front setback.",
       ["Under 30 ft", "30 to 40 ft", "40 to 60 ft", "Over 60 ft"], "road_width", "architect_note"),
    _q("plot_level", 3, "site", "Is the plot above, level with, or below the road level?",
       "Helps your architect set the plinth height and stormwater drainage.",
       ["Level with road", "Above road", "Below road", "Not sure"], "plot_level", "architect_note"),
    _q("shared_walls", 3, "site", "Are there existing neighbouring houses with shared boundary walls?",
       "Helps your architect plan safe foundations and damp-proofing.",
       ["Both sides built", "One side built", "Open plot on all sides"], "shared_walls", "architect_note"),
    _q("existing_structure", 3, "site", "Is there an existing structure on the plot that needs demolition?",
       "Helps your architect plan demolition work before construction.",
       ["No, empty plot", "Yes, partial structure", "Yes, full demolition"], "existing_structure", "architect_note"),
    _q("irregular_shape", 3, "site", "Is the plot a regular rectangle or an irregular/tapered shape?",
       "Helps your architect align walls cleanly to the plot boundaries.",
       ["Regular rectangle", "Slightly tapered", "Irregular polygon"], "irregular_shape", "architect_note"),

    # B. Family and lifestyle
    _q("family_members", 3, "family", "How many family members will live in the house (and rough ages)?",
       "Helps your architect size living areas and bedrooms for your household.",
       ["2 to 4 members", "5 to 7 members", "8+ members"], "family_members", "architect_note"),
    _q("elderly_person", 3, "family", "Will elderly family members need a step-free ground-floor bedroom?",
       "Helps your architect plan step-free access and comfortable door widths.",
       ["Yes, needed", "Not needed"], "elderly_person", "architect_note"),
    _q("small_children", 3, "family", "Are there small children who need safe stairs and balcony railings?",
       "Helps your architect design safe stair railings and balcony heights.",
       ["Yes", "No"], "small_children", "architect_note"),
    _q("pets", 3, "family", "Do you keep pets that need outdoor space or washable flooring?",
       "Helps your architect choose durable flooring and secure yard gates.",
       ["No pets", "Yes, indoor/outdoor"], "pets", "architect_note"),
    _q("guest_frequency", 3, "family", "How often do guests visit, and should the guest area stay separate?",
       "Helps your architect separate formal guest rooms from family rooms.",
       ["Rarely", "Monthly (separate drawing)", "Frequently (separate suite)"], "guest_frequency", "architect_note"),
    _q("heavy_cooking", 3, "family", "Do you do heavy daily cooking that needs extra exhaust ventilation?",
       "Helps your architect plan strong kitchen exhaust and ventilation.",
       ["Light/normal cooking", "Heavy daily cooking"], "heavy_cooking", "architect_note"),
    _q("future_floor", 3, "family", "Do you plan to add another floor in the future?",
       "Helps your architect size foundations and columns for expansion.",
       ["No future floor", "Maybe later", "Yes, plan structure for extra floor"], "future_floor", "architect_note"),

    # C. Rooms details
    _q("kitchen_details", 3, "rooms_detail", "Would you like a breakfast counter or extra kitchen store?",
       "Helps your architect plan counter seating and storage cabinetry.",
       ["Breakfast counter", "Extra pantry store", "Both", "Neither"], "kitchen_details", "architect_note"),
    _q("double_height_lounge", 3, "rooms_detail", "Would you like a double-height TV lounge or lobby?",
       "Helps your architect plan ceiling height and lobby proportions.",
       ["No double-height space", "Yes, double-height lobby/lounge"], "double_height_lounge", "architect_note"),
    _q("dressing_room", 3, "rooms_detail", "Would you like a dressing room attached to the master bedroom?",
       "Helps your architect size wardrobe and dressing space.",
       ["Yes, dressing room", "No dressing room"], "dressing_room", "architect_note"),
    _q("basement", 3, "rooms_detail", "Do you want a basement?",
       "Helps your architect plan waterproofing, light wells, and stairs down.",
       ["No basement", "Full basement", "Partial basement"], "basement", "architect_note"),
    _q("balcony", 3, "rooms_detail", "Do you want front or rear balconies on the upper floor?",
       "Helps your architect plan outdoor seating and shade on upper floors.",
       ["Front balcony", "Front + rear balconies", "No balconies"], "balcony", "architect_note", depends_on="storeys>=2"),
    _q("mumty", 3, "rooms_detail", "Should the rooftop stair mumty include a small store or wash area?",
       "Helps your architect make good use of the rooftop stair tower.",
       ["Stair cover only", "Mumty + small store", "Mumty + wash area"], "mumty", "architect_note"),
    _q("gate_position", 3, "rooms_detail", "Where should the main gate be positioned along the front wall?",
       "Helps your architect align the car gate with the road and porch.",
       ["Left side", "Right side", "Center", "No preference"], "gate_position", "architect_note"),
    _q("lawn_pref", 3, "rooms_detail", "Do you prefer a planted front lawn or paved courtyard?",
       "Helps your architect balance green lawn area with paved seating.",
       ["Planted lawn", "Half lawn, half paved", "Mostly paved"], "lawn_pref", "architect_note"),

    # D. Comfort
    _q("morning_sun", 3, "comfort", "Which rooms should receive morning sunlight?",
       "Helps your architect bring natural morning light into key rooms.",
       ["Bedrooms", "Kitchen & lounge", "No preference"], "morning_sun", "architect_note"),
    _q("cross_ventilation", 3, "comfort", "Is cross-ventilation a high priority across bedrooms and lounge?",
       "Helps your architect position windows for natural airflow.",
       ["High priority", "Standard ventilation"], "cross_ventilation", "architect_note"),
    _q("courtyard_skylight", 3, "comfort", "Would you like an open courtyard or central skylight for daylight?",
       "Helps your architect bring daylight into central living areas.",
       ["Open-to-sky duct only", "Skylight over stair/lounge", "Inner courtyard"], "courtyard_skylight", "architect_note"),
    _q("privacy", 3, "comfort", "Do you need extra visual privacy from neighbouring windows or the street?",
       "Helps your architect add privacy screens and plan window heights.",
       ["Standard privacy", "High privacy (screens/frosted glass)"], "privacy", "architect_note"),

    # E. Services
    _q("underground_tank", 3, "services", "What water storage do you need (underground and overhead roof tank)?",
       "Helps your architect locate water storage safely and size the roof slab.",
       ["Underground + standard roof tank", "Underground + large roof tank (1500+ gal)", "Overhead tank only", "Society supply only"], "water_storage", "architect_note"),
    _q("solar_panels", 3, "services", "Do you plan to install solar panels on the roof?",
       "Helps your architect keep roof space sunny and unshaded for panels.",
       ["Yes, reserve roof space", "Maybe later (conduit only)", "No"], "solar_panels", "architect_note"),
    _q("ups_generator", 3, "services", "Do you need space for a UPS or standby generator?",
       "Helps your architect reserve a ventilated niche for backup power.",
       ["UPS only", "Generator + UPS", "Not needed"], "ups_generator", "architect_note"),
    _q("sewerage", 3, "services", "Is society sewerage available, or do you need a septic tank?",
       "Helps your architect connect drainage properly to street lines.",
       ["Society sewerage", "Septic tank required", "Not sure"], "sewerage", "architect_note"),
    _q("lift", 3, "services", "Would you like to reserve a shaft for a home lift?",
       "Helps your architect reserve a vertical shaft for future lift install.",
       ["No lift", "Reserve shaft for future", "Yes, install lift"], "lift", "architect_note", min_marla=20.0),

    # F. Style details
    _q("facade_materials", 3, "style_detail", "Which exterior cladding materials do you like?",
       "Helps your architect choose durable exterior finishes and textures.",
       ["Exposed brick", "Tiles & plaster", "Stone cladding", "Wood/HPL accents", "No preference"], "facade_materials", "architect_note"),
    _q("colour_palette", 3, "style_detail", "What exterior colour palette do you prefer?",
       "Helps your architect coordinate facade colours and trim.",
       ["Warm whites & beige", "Charcoal & grey", "Terracotta & earth tones", "No preference"], "colour_palette", "architect_note"),

    # G. Budget & legal
    _q("budget_range", 3, "budget_legal", "What is your approximate construction budget (PKR), and is it a hard limit?",
       "Helps your architect keep design choices realistic for your budget.",
       ["Under 1 crore", "1 to 2 crore", "2 to 4 crore", "Above 4 crore", "No fixed budget"], "budget_range", "architect_note"),
    _q("build_phasing", 3, "budget_legal", "Will you build turnkey all at once or grey structure first?",
       "Helps your architect organize drawings and cost estimates in phases.",
       ["All at once (turnkey)", "Grey structure first", "Not decided"], "build_phasing", "architect_note"),
    _q("start_timeline", 3, "budget_legal", "When do you plan to start construction?",
       "Helps your architect plan submission and construction timelines.",
       ["Within 3 months", "3 to 6 months", "6+ months", "Just exploring"], "start_timeline", "architect_note"),
    _q("approval_drawings", 3, "budget_legal", "Do you need authority submission/approval drawings?",
       "Helps your architect prepare the right drawing set for approvals.",
       ["Yes, submission drawings", "Concept plans only", "Not sure"], "approval_drawings", "architect_note"),

    # Stage 4 — Style & Finish (asked last)
    _q("style", 4, "style",
       "Which architectural style do you prefer for the elevation?",
       "It guides the front facade massing, window proportions, and materials.",
       ["Modern Contemporary", "Minimalist", "Spanish Villa", "Traditional Pakistani", "No preference"],
       "style", "affects_design", default="Modern Contemporary",
       default_label="Modern Contemporary (usual default)",
       placeholder="e.g. Modern Contemporary, Spanish Villa, Minimalist"),
    _q("finishing_tier", 4, "style",
       "What finishing quality tier are you targeting?",
       "Used to compute your construction cost estimate (economy, standard, or premium).",
       ["Economy (C-grade)", "Standard (B-grade)", "Premium (A-grade)"],
       "tier", "affects_design", default="standard",
       default_label="Standard B-grade finishing (usual default)"),
    _q("anything_else", 4, "notes",
       "Anything else the architect should know?",
       "Gives your architect any other details or priorities to keep in mind.",
       ["No additional notes", "Elderly accessibility needed", "Planning solar & backup power", "Strict privacy requirements"],
       "anything_else", "architect_note", default="no additional notes",
       default_label="No additional notes (architect note)",
       placeholder="e.g. elderly parents, home office, heavy cooking, pets, future floor..."),
]

_QUESTION_BY_ID: Dict[str, Dict[str, Any]] = {q["id"]: q for q in QUESTION_BANK}
_EXTENDED_IDS: Tuple[str, ...] = tuple(q["id"] for q in QUESTION_BANK if q["id"] not in _TOPICS)

_MAX_OPTIONAL_PER_ROUND = 5
_MAX_OPTIONAL_ROUNDS = 3
_MAX_LLM_EXTRA_QUESTIONS = 2

# ---------------------------------------------------------------------------
# Rule-based Intent Analysis Table (Item 2.1 — works with AI off)
# ---------------------------------------------------------------------------
INTENT_RULES: List[Tuple[str, str, List[str]]] = [
    ("parents_elderly", r"\b(parents?|elderly|grandparents?|senior|wheelchair|old\s+age)\b", ["elderly_person", "prayer_room"]),
    ("rent_portion", r"\b(rent|tenant|upper\s+portion|separate\s+portion|two\s+families|2\s+families)\b", ["separate_portions"]),
    ("joint_family", r"\b(joint\s+family|many\s+children|big\s+family|large\s+family)\b", ["separate_portions", "attached_bath", "family_members"]),
    ("guests_hosting", r"\b(guests?|hosting|dawat|visitors?)\b", ["drawing_dining", "guest_room", "guest_frequency"]),
    ("work_from_home", r"\b(work\s+from\s+home|wfh|home\s+office|study|remote\s+work)\b", ["study_room"]),
    ("servant", r"\b(maid|driver|servant|staff\s+quarter|helper)\b", ["servant_quarter"]),
    ("cars", r"\b(two\s+cars?|2\s+cars?|three\s+cars?|3\s+cars?|car\s+lover|suv|double\s+porch)\b", ["parking_and_outdoor"]),
    ("corner", r"\b(corner\s+plot|corner|two\s+roads?|link\s+road|dual\s+road)\b", ["corner_plot"]),
]


def analyze_intent(text: str, marla: float = 0.0) -> Tuple[List[str], List[str]]:
    """Rule-based intent detection returning (intent_tags, prioritized_question_ids)."""
    low = (text or "").lower()
    tags: List[str] = []
    qids: List[str] = []
    for tag, pat, mapped in INTENT_RULES:
        if re.search(pat, low, re.I):
            tags.append(tag)
            for qid in mapped:
                if qid in _QUESTION_BY_ID and qid not in qids:
                    qids.append(qid)
    if 0.0 < marla <= 5.5:
        tags.append("small_plot")
    return tags, qids


# ---------------------------------------------------------------------------
# Normalization & Server-Side Validation
# ---------------------------------------------------------------------------
_FILLER_RE = re.compile(
    r"^(?:no|nahi|nah|na|bas|done|that'?s\s+all|thats\s+all|theek\s+hai|ok|okay|"
    r"nothing|none|nope|all\s+good|let\s+the\s+architect\s+decide(?:\s+this\s+part)?|"
    r"skip(?:\s*[-—]\s*use\s+the\s+usual\s+choice)?)\.?$",
    re.IGNORECASE,
)


def _is_filler(text: str) -> bool:
    t = re.sub(r"\s+", " ", (text or "").strip())
    return not t or bool(_FILLER_RE.match(t))


_CLAUSE_SPLIT_RE = re.compile(r"\s*(?:,|;|\n|\b(?:and|but|aur|lekin|magar|with)\b|(?=\bwithout\b))\s*", re.IGNORECASE)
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
_PLOT_SPEC_RE = re.compile(r"\b(?:\d+(?:\.\d+)?\s*(?:marla|kanal|gaz|sq\.?\s*(?:ft|yd))|\d+\s*[x×\*]\s*\d+)\b", re.IGNORECASE)
_MAKE_CAR_ONLY_RE = re.compile(r"^\s*(?:make|build|give)\s+me\s+a\s+car\s*$", re.IGNORECASE)


def _normalize_clause(clause: str, num_pat: str) -> str:
    c = re.sub(r"\s+", " ", (clause or "").strip())
    if not c or _is_filler(c) or _MAKE_CAR_ONLY_RE.match(c):
        return ""
    if _NEG_NUM_BEDS_RE.search(c) or _NEG_NUM_STOREYS_RE.search(c) or _NEG_NUM_CARS_RE.search(c):
        return ""
    if _NEGATOR_RE.search(c):
        neg_items = [f"no {canon}" for canon, pat in _NEGATABLE_FEATURES if re.search(rf"\b{pat}\b", c, re.IGNORECASE)]
        return ", ".join(neg_items)

    c = re.sub(r"\b(?:actually|sorry|instead|not\s+sure|maybe|sure|zaroor|zarur|definitely|please|thanks|shukriya|ji|haan)\b", " ", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:make\s+it|change\s+(?:it\s+)?to)\b", " ", c, flags=re.IGNORECASE)
    c = re.sub(r"\bchh?ota\s+lawn\b", "small lawn", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:big|large|bara|bari)\s+lawn\b", "large lawn", c, flags=re.IGNORECASE)
    c = re.sub(r"\baadha\s+kanal\b", "10 marla", c, flags=re.IGNORECASE)
    c = re.sub(rf"\b({num_pat})\s+(marla|kanal)\b", lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} {m.group(2).lower()}", c, flags=re.IGNORECASE)
    c = re.sub(rf"\b({num_pat})\s+manzil\b", lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} storey" + ("s" if _EXTENDED_NUM_WORDS[m.group(1).lower()] > 1 else ""), c, flags=re.IGNORECASE)
    c = re.sub(r"\b(\d+)\s+manzil\b", r"\1 storeys", c, flags=re.IGNORECASE)
    c = re.sub(rf"\b({num_pat})\s+kamr[ae]y?\b", lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]} rooms", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(\d+)\s+kamr[ae]y?\b", r"\1 rooms", c, flags=re.IGNORECASE)
    c = re.sub(rf"\b({num_pat})\s+gar(?:i|iyan|y)\b", lambda m: f"{_EXTENDED_NUM_WORDS[m.group(1).lower()]}-car porch", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(\d+)\s+gar(?:i|iyan|y)\b", r"\1-car porch", c, flags=re.IGNORECASE)
    c = re.sub(r"\b([a-zA-Z]+)\s+mein\b", r"in \1", c, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", c).strip(" ,")


def _normalize_interview_text(text: str) -> str:
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw or _is_filler(raw):
        return ""
    num_pat = "|".join(sorted(_EXTENDED_NUM_WORDS.keys(), key=len, reverse=True))
    out = [_normalize_clause(cl.strip(), num_pat) for cl in _CLAUSE_SPLIT_RE.split(raw) if cl and cl.strip()]
    return ", ".join(x for x in out if x)


def _is_relevant_turn(norm_txt: str) -> bool:
    if not norm_txt or _is_filler(norm_txt):
        return False
    return _has_design_signal(norm_txt, "new") or _has_design_signal(norm_txt, "refine")


def _validate_answer(topic: str, raw_text: str) -> Optional[str]:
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
    if m_st and not (1 <= int(m_st.group(1)) <= 4):
        return f"{int(m_st.group(1))} storeys is outside the supported residential range (1 to 4 storeys). Please choose between 1 and 4."
    m_bd = _POS_NUM_BEDS_RE.search(txt)
    if m_bd and not (1 <= int(m_bd.group(1)) <= 12):
        return f"{int(m_bd.group(1))} bedrooms is outside the supported range (1 to 12 bedrooms). Please choose between 1 and 12."
    m_cr = _POS_NUM_CARS_RE.search(txt)
    if m_cr and int(m_cr.group(1)) > 6:
        return f"{int(m_cr.group(1))} cars is above the residential porch limit (0 to 6 cars). Please enter a smaller number."
    if topic == "plot_size" and _PLOT_SPEC_RE.search(txt):
        marla = read_site(txt).get("marla")
        if marla is not None and not (2.0 <= marla <= 80.0):
            return f"{marla:g} Marla is outside the supported residential plot range (2 to 80 Marla)."
    return None


def _build_conversation_brief(
    initial_prompt: str,
    history: List[Dict[str, str]],
    answers: Optional[Dict[str, str]] = None,
) -> str:
    parts: List[str] = []

    def _add_part(raw_txt: str) -> None:
        if _validate_answer("general", raw_txt) is not None and not _PLOT_SPEC_RE.search(raw_txt):
            raw_txt = _NEG_NUM_CARS_RE.sub("", _NEG_NUM_STOREYS_RE.sub("", _NEG_NUM_BEDS_RE.sub("", raw_txt))).strip()
        norm_txt = _normalize_interview_text(raw_txt)
        if not _is_relevant_turn(norm_txt):
            return
        if _PLOT_SPEC_RE.search(norm_txt):
            parts[:] = [p2 for p in parts if (p2 := _PLOT_SPEC_RE.sub("", p).strip(" ,"))]
        if norm_txt not in parts:
            parts.append(norm_txt)

    if (initial_prompt or "").strip():
        _add_part(initial_prompt)
    for item in history or []:
        if str(item.get("role") or "").lower() in ("user", "client") and str(item.get("text") or "").strip():
            _add_part(str(item.get("text") or "").strip())
    for k, ans in (answers or {}).items():
        qdef = _QUESTION_BY_ID.get(str(k))
        if ans and (not qdef or qdef["effect"] == "affects_design"):
            _add_part(ans)
    return " ".join(parts).strip()


def _is_skipped(topic: str, skipped: Optional[List[str]]) -> bool:
    return any(str(s or "").strip().lower() == topic or str(s or "").strip().lower().startswith(topic + "_") for s in (skipped or []))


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
    inv = invalid_counts or {}
    detected = {
        "plot_size": bool(site.get("width_ft") and site.get("length_ft")),
        "location": bool(_extract_authority_text(compiled or "")) or bool(re.search(r"\b(cda|lda|rda|dha|sbca|islamabad|lahore|rawalpindi|pindi|karachi|peshawar|multan|faisalabad|quetta)\b", compiled or "", re.I)),
        "storeys": bool(site.get("storeys") or (parsed.get("portion") or {}).get("kind")),
        "rooms": bool(parsed.get("bedrooms") or re.search(r"\b\d+\s*(?:bed\s*rooms?|beds?|bed|rooms?)\b", compiled or "", re.I)),
        "parking_and_outdoor": bool(parsed.get("cars_stated") or parsed.get("porch_stated") or parsed.get("no_porch") or re.search(r"\b(porch|garage|lawn|terrace|no\s+porch)\b", compiled or "", re.I)),
        "style": bool(site.get("style") or re.search(r"\b(modern|contemporary|minimalist|spanish|traditional|classical|colonial)\b", compiled or "", re.I)),
    }
    cov: Dict[str, bool] = {}
    assumed: Dict[str, str] = {}
    for t in _TOPICS:
        if detected[t]:
            cov[t] = True
            continue
        if t == "location":
            if asked_counts.get("location", 0) >= 2:
                cov[t] = True
                assumed[t] = "Authority not set — please confirm"
            else:
                cov[t] = False
        elif t != "plot_size" and (_is_skipped(t, skipped) or asked_counts.get(t, 0) >= 2 or inv.get(t, 0) >= 2):
            cov[t] = True
            if _QUESTION_BY_ID[t].get("default_label"):
                assumed[t] = _QUESTION_BY_ID[t]["default_label"]
        else:
            cov[t] = False
    return cov, assumed


def _depends_met(qdef: Dict[str, Any], site: Dict[str, Any]) -> bool:
    marla = float(site.get("marla") or 0.0)
    if qdef.get("min_marla", 0.0) and marla and marla < float(qdef["min_marla"]):
        return False
    if qdef.get("depends_on") == "storeys>=2":
        return int(site.get("storeys") or 0) >= 2
    return True


def _select_optional_questions(
    compiled: str,
    site: Dict[str, Any],
    answers: Optional[Dict[str, str]],
    skipped: Optional[List[str]],
    round_num: int = 1,
    prioritized_ids: Optional[List[str]] = None,
    intent_tags: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    if round_num < 1 or round_num > _MAX_OPTIONAL_ROUNDS:
        return []
    low = (compiled or "").lower()
    ans_keys = {str(k).lower() for k in (answers or {}).keys()}
    small_plot = "small_plot" in (intent_tags or [])
    skip_small = {"servant_quarter", "lift", "double_height_lounge"} if small_plot else set()

    already_patterns = {
        "corner_plot": r"\bcorner\b",
        "facing": r"\b(north|south|east|west)\s*[- ]?facing\b|\bfacing\s+(north|south|east|west)\b",
        "separate_portions": r"\b(portion|joint\s+family|rentable)\b",
        "kitchen_type": r"\b(open\s+kitchen|closed\s+kitchen|dirty\s+kitchen|pantry|two\s+kitchens)\b",
        "drawing_dining": r"\b(drawing|dining)\b",
        "servant_quarter": r"\bservant\b",
        "study_room": r"\b(study|office)\b",
        "prayer_room": r"\bprayer\b",
        "laundry_store": r"\b(laundry|store\s+room)\b",
        "stair_position": r"\bstair",
        "finishing_tier": r"\b(economy|standard|premium|[abc]-grade)\b",
    }

    # Always put family_members & small_children first in optional rounds for every household (unless already answered)
    ordered: List[str] = []
    for qid in list(prioritized_ids or []) + ["family_members", "small_children"] + list(_EXTENDED_IDS):
        if qid in _QUESTION_BY_ID and qid not in ordered and qid not in _TOPICS:
            ordered.append(qid)

    pool: List[Dict[str, Any]] = []
    for qid in ordered:
        if qid in ans_keys or _is_skipped(qid, skipped) or qid in skip_small:
            continue
        pat = already_patterns.get(qid)
        if pat and re.search(pat, low, re.I):
            continue
        qdef = _QUESTION_BY_ID[qid]
        if qid == "authority_phase_block" and not re.search(r"\b(dha|bahria)\b", low, re.I):
            continue
        if not _depends_met(qdef, site):
            continue
        pool.append({
            "id": qdef["id"],
            "stage": qdef["stage"],
            "group": qdef["group"],
            "question": qdef["text"],
            "why": qdef["hint"],
            "options": list(qdef["options"]),
            "type": qdef["type"],
            "range": qdef["range"],
            "required": False,
            "field": qdef["field"],
            "effect": qdef["effect"],
            "default": qdef["default"],
            "default_label": qdef["default_label"],
            "free_text": {"placeholder": qdef["placeholder"], "template": "{answer}"},
            "source": "rule",
        })

    start = (round_num - 1) * _MAX_OPTIONAL_PER_ROUND
    return pool[start:start + _MAX_OPTIONAL_PER_ROUND]


def _collect_notes_for_architect(answers: Optional[Dict[str, str]]) -> Dict[str, str]:
    notes: Dict[str, str] = {}
    for qid, val in (answers or {}).items():
        qdef = _QUESTION_BY_ID.get(str(qid))
        if qdef and qdef["effect"] == "architect_note" and str(val or "").strip():
            notes[qid] = str(val).strip()
    return notes


_AUTH_RE = re.compile(
    r"\b(DHA\s+Multan|DHA\s+Gujranwala|DHA\s+Quetta|DHA\s+Peshawar|DHA\s+Karachi|DHA\s+Islamabad(?:[\-/]Rawalpindi)?|DHA\s+Rawalpindi|DHA\s+Lahore|DHA\s+Phase\s*\d+(?:\s+Lahore|\s+Islamabad)?|DHA|"
    r"CDA\s+Islamabad|CDA|LDA\s+Lahore|LDA|RDA\s+Rawalpindi|RDA|"
    r"Bahria\s+Town\s+(?:Rawalpindi|Islamabad|Lahore)|Bahria\s+Town|Bahria|SBCA|PDA\s+Peshawar|PDA|QDA\s+Quetta|QDA|KDA\s+Karachi|KDA|FDA\s+Faisalabad|FDA)\b",
    re.IGNORECASE,
)


def _extract_authority_text(text: str) -> Optional[str]:
    low = (text or "").lower()
    # No separate Bahria Town Lahore rule set in SQLite — do NOT assume LDA.
    if re.search(r"\bbahria\b.*\blahore\b", low):
        return None
    m = _AUTH_RE.search(text or "")
    if not m:
        return None
    val = m.group(1).strip()
    # Plain "Bahria Town" / "Bahria" without city must NOT auto-resolve yet.
    if re.fullmatch(r"bahria(?:\s+town)?", val, re.IGNORECASE):
        return None
    return val


def _fmt_plot_size(plot_size: Any) -> Optional[str]:
    if not plot_size:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*$", str(plot_size))
    if not m:
        return str(plot_size)
    w, l = float(m.group(1)), float(m.group(2))
    fmt = lambda v: str(int(v)) if v.is_integer() else f"{v:g}"
    area = w * l
    # Standard Pakistan marla approximations using shared MARLA_SQFT constant (20 marla = 1 kanal)
    marla_unit = float(MARLA_SQFT)
    kanal_unit = marla_unit * 20.0
    two_kanal_unit = kanal_unit * 2.0
    marla_label = ""
    if abs(area - kanal_unit) <= 150:
        marla_label = "1 kanal"
    elif abs(area - two_kanal_unit) <= 300:
        marla_label = "2 kanal"
    else:
        est = area / marla_unit
        if abs(est - round(est)) <= 0.15 and 1 <= round(est) <= 19:
            marla_label = f"{int(round(est))} marla"
        else:
            marla_label = f"{est:.1f} marla"
    return f"{marla_label} ({fmt(w)} x {fmt(l)} ft)"


def build_final_prompt(
    requirements: Dict[str, Any],
    answers: Optional[Dict[str, str]] = None,
    notes: Optional[Dict[str, str]] = None,
    assumed_defaults: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Deterministic professional prose template (no AI) separating design inputs from architect notes."""
    ans = answers or {}
    sentences: List[str] = []

    def _clean_opt(val: str) -> str:
        return re.sub(r"^yes,\s*", "", str(val or "").strip(), flags=re.IGNORECASE)

    # (1) Opening sentence: floors, plot size/dims (no .0, no doubled brackets), position, authority
    open_bits: List[str] = []
    storeys_raw = requirements.get("storeys")
    n_floors = 0
    if storeys_raw is not None:
        m_st = re.search(r"\d+", str(storeys_raw))
        if m_st:
            n_floors = int(m_st.group(0))
    if n_floors == 1:
        open_bits.append("Design a single-storey residential house")
    elif n_floors > 1:
        open_bits.append(f"Design a {n_floors}-storey residential house")
    else:
        open_bits.append("Design a residential house")

    plot_fmt = _fmt_plot_size(requirements.get("plot_size"))
    if plot_fmt:
        open_bits.append(f"on a {plot_fmt} plot")
    if ans.get("corner_plot"):
        cp_clean = str(ans["corner_plot"]).replace("(", "").replace(")", "").strip()
        open_bits.append(f", {cp_clean.lower()},")
    authority = requirements.get("authority")
    if authority:
        open_bits.append(f"in {authority}")
    opening = re.sub(r"\s+,", ",", " ".join(open_bits)).rstrip(",")
    sentences.append(opening + ".")

    # (2) Total bedrooms (never split by floor unless user gave per-floor counts)
    beds_raw = requirements.get("bedrooms")
    beds = 0
    if isinstance(beds_raw, int) and not isinstance(beds_raw, bool):
        beds = beds_raw
    elif beds_raw is not None:
        m_bd = re.search(r"\d+", str(beds_raw))
        if m_bd:
            beds = int(m_bd.group(0))
    if beds:
        sentences.append(f"Include {beds} bedroom" + ("s" if beds != 1 else "") + " in total.")

    # (3) Kitchens sentence: consistent with separate_portions; "(default, skipped)" only when actually skipped
    portions_txt = str(ans.get("separate_portions") or "").lower()
    portions_implies_two = bool(
        re.search(r"\b(two\s+kitchens|2\s+kitchens|separate\s+entrance\s*&\s*kitchen|rentable\s+upper\s+portion)\b", portions_txt)
        or requirements.get("second_kitchen")
    )
    raw_kitchen_ans = _clean_opt(ans["kitchen_type"]) if ans.get("kitchen_type") else ""
    kitchen_mentions_two = bool(re.search(r"\b(two|2)\s+kitchens?\b", raw_kitchen_ans, re.IGNORECASE))
    if raw_kitchen_ans:
        if portions_implies_two and not kitchen_mentions_two:
            sentences.append(f"Kitchens: 2 kitchens (ground floor {raw_kitchen_ans.lower()}).")
        else:
            sentences.append(f"Kitchens: {raw_kitchen_ans}.")
    elif portions_implies_two:
        sentences.append("Kitchens: 2 kitchens (one per floor).")
    elif any(d.get("id") == "kitchen_type" for d in (assumed_defaults or [])):
        sentences.append("Kitchens: 1 (default, skipped).")

    # (4) Other engine-readable rooms & special spaces (from answers OR opening text/parsed)
    extras: List[str] = []
    seen_extras = set()

    def _add_extra(label: str, key: str) -> None:
        if key not in seen_extras:
            seen_extras.add(key)
            extras.append(label)

    for qid, key in (
        ("drawing_dining", "drawing"),
        ("laundry_store", "laundry"),
        ("study_room", "study"),
        ("prayer_room", "prayer"),
        ("servant_quarter", "servant"),
    ):
        val = ans.get(qid)
        if val and "no " not in val.lower() and val.strip().lower() != "none":
            _add_extra(_clean_opt(val), key)

    parsed_extra_rooms = [str(r).lower() for r in (requirements.get("extra_rooms") or [])]
    raw_low = str(requirements.get("raw_text") or "").lower()
    if (requirements.get("drawing_stated") or "drawing" in raw_low) and "drawing" not in seen_extras:
        _add_extra("drawing room", "drawing")
    if "dining" in parsed_extra_rooms and "drawing" not in seen_extras and "dining" not in seen_extras:
        _add_extra("dining room", "dining")
    if ("servant" in parsed_extra_rooms or "servant quarter" in raw_low) and "servant" not in seen_extras:
        _add_extra("1 servant quarter", "servant")
    if ("study" in parsed_extra_rooms or re.search(r"\b(study\s+room|home\s+office)\b", raw_low)) and "study" not in seen_extras:
        _add_extra("study room", "study")
    if ("prayer" in parsed_extra_rooms or "prayer room" in raw_low) and "prayer" not in seen_extras:
        _add_extra("prayer room", "prayer")
    if ("laundry" in parsed_extra_rooms or re.search(r"\b(laundry|store\s+room)\b", raw_low)) and "laundry" not in seen_extras:
        _add_extra("laundry / store area", "laundry")
    if (
        "separate entrance" in portions_txt
        or "rentable upper portion" in portions_txt
        or "separate entrance" in raw_low
        or "rentable upper portion" in raw_low
    ):
        _add_extra("a separate entrance to the upper floor", "separate_entrance")
    if extras:
        sentences.append(f"Additional spaces: {', '.join(extras)}.")

    # (5) Parking, stairs, and roof sentence
    psr: List[str] = []
    cars = requirements.get("cars_stated")
    no_porch = bool(requirements.get("no_porch"))
    if isinstance(cars, int) and not isinstance(cars, bool) and cars > 0:
        psr.append(f"a {cars}-car porch")
    elif isinstance(cars, str):
        m_car = re.search(r"(\d+)\s*[- ]?car", cars, re.IGNORECASE)
        if m_car and int(m_car.group(1)) > 0:
            psr.append(f"a {int(m_car.group(1))}-car porch")
        elif "no car" in cars.lower() or "no porch" in cars.lower():
            no_porch = True
        elif "porch" in cars.lower():
            psr.append("a car porch")
    elif cars is True:
        psr.append("a car porch")

    if not psr and ans.get("parking_and_outdoor"):
        p_ans = str(ans["parking_and_outdoor"])
        m_car = re.search(r"(\d+)\s*[- ]?car", p_ans, re.IGNORECASE)
        if m_car and int(m_car.group(1)) > 0:
            psr.append(f"a {int(m_car.group(1))}-car porch")
        elif "no car" in p_ans.lower() or "no porch" in p_ans.lower():
            no_porch = True
        elif "porch" in p_ans.lower():
            psr.append("a car porch")

    if psr:
        sentences.append(f"Provide {', '.join(psr)}.")
    elif no_porch:
        sentences.append("No car porch.")

    # (6) Style and finishing sentence
    sf: List[str] = []
    if requirements.get("style"):
        sf.append(f"a {requirements['style']} elevation")
    if ans.get("finishing_tier"):
        sf.append(f"{ans['finishing_tier']} finishing")
    if sf:
        sentences.append(f"Use {' with '.join(sf)}.")

    defaults_txt = [d["label"] for d in (assumed_defaults or []) if d.get("id") != "location" and d.get("label")]
    if defaults_txt:
        sentences.append("Usual defaults applied: " + "; ".join(defaults_txt) + ".")

    if authority:
        sentences.append(f"Follow {authority} byelaws for setbacks and coverage.")

    design_para = " ".join(sentences).strip()
    note_map = dict(notes or {})
    if not note_map and answers:
        note_map = _collect_notes_for_architect(answers)
    if note_map:
        note_lines = [f"- {k.replace('_', ' ')}: {v}" for k, v in note_map.items()]
        return f"{design_para}\n\nNotes for the architect (not used by the generator):\n" + "\n".join(note_lines)
    return design_para


def _build_clean_compiled_brief(raw_combined: str, site: Dict[str, Any], parsed: Dict[str, Any]) -> str:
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
    return pairs[0][1] if pairs else raw_combined


def _validate_llm_options(raw_opts: Any, topic: str) -> List[str]:
    if isinstance(raw_opts, list):
        cleaned = [str(o).strip() for o in raw_opts if str(o).strip()][:5]
        if len(cleaned) >= 2:
            return cleaned
    qdef = _QUESTION_BY_ID.get(topic)
    return list(qdef["options"]) if qdef else []


def _realistic_bedroom_options(marla: float) -> List[str]:
    if 0.0 < marla <= 3.5:
        return ["2 bedrooms", "3 bedrooms", "4 bedrooms (unusual for this plot)"]
    if 0.0 < marla <= 6.0:
        return ["2 bedrooms", "3 bedrooms", "4 bedrooms", "5 bedrooms (unusual for this plot)"]
    if 0.0 < marla <= 12.0:
        return ["3 bedrooms", "4 bedrooms", "5 bedrooms", "6 bedrooms (large for this plot)"]
    if marla > 12.0:
        return ["4 bedrooms", "5 bedrooms", "6 bedrooms", "8 bedrooms (unusual for this plot)"]
    return list(_QUESTION_BY_ID["rooms"]["options"])


def _fallback_architect_turn(
    compiled: str,
    site: Dict[str, Any],
    parsed: Dict[str, Any],
    turn_count: int,
    skipped: Optional[List[str]] = None,
    asked_counts: Optional[Dict[str, int]] = None,
    invalid_counts: Optional[Dict[str, int]] = None,
    assumed: Optional[Dict[str, str]] = None,
    intent_tags: Optional[List[str]] = None,
    answers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    counts = asked_counts or {}
    cov, auto_assumed = _coverage_map(compiled, site, parsed, skipped, counts, invalid_counts)
    assumed_map = assumed if assumed is not None else auto_assumed
    marla = float(site.get("marla") or 0.0)
    storeys_val = int(site.get("storeys") or 0)
    tags = set(intent_tags or [])
    ans_keys = {str(k).lower() for k in (answers or {}).keys()}

    def _emit_question(qid: str) -> Dict[str, Any]:
        qdef = _QUESTION_BY_ID[qid]
        reply = qdef["text"]
        opts = list(qdef["options"])
        if qid == "plot_size" and counts.get("plot_size", 0) >= 2:
            reply = "I still need your plot size before I can prepare the prompt."
        elif qid == "storeys" and site.get("width_ft") and site.get("length_ft"):
            reply = f"How many floors (storeys) would you like to build on your {site['width_ft']:g}' x {site['length_ft']:g}' plot?"
        elif qid == "rooms":
            opts = _realistic_bedroom_options(marla)
        return {
            "architect_reply": reply,
            "why": qdef["hint"],
            "placeholder": qdef["placeholder"],
            "topic": qid,
            "options": opts,
            "compiled_brief": compiled,
            "interview_complete": False,
        }

    # Flow order:
    # 1. Required core: plot_size, location, storeys, rooms, kitchen_type
    for topic in ("plot_size", "location", "storeys", "rooms"):
        if not cov[topic]:
            return _emit_question(topic)

    low_compiled = (compiled or "").lower()
    _kitchen_already = bool(
        "kitchen_type" in ans_keys
        or _is_skipped("kitchen_type", skipped)
        or counts.get("kitchen_type", 0) >= 1
        or re.search(r"\b(open\s+kitchen|closed\s+kitchen|dirty\s+kitchen|double\s+kitchen|pantry|two\s+kitchens|2\s+kitchens|1\s+kitchen)\b", low_compiled, re.I)
    )
    if not _kitchen_already:
        return _emit_question("kitchen_type")

    # 2. Household (family_members, small_children) and intent follow-ups
    adaptive_queue: List[str] = ["family_members", "small_children"]
    if "parents_elderly" in tags:
        adaptive_queue.append("elderly_person")
    if ("joint_family" in tags or "rent_portion" in tags) and storeys_val != 1:
        adaptive_queue.append("separate_portions")

    # 3. Services (parking_and_outdoor, servant_quarter, study_room)
    _adaptive_already = {
        "family_members": r"\b(\d+\s*(?:to|-)\s*\d+\s*members?|\d+\+?\s*members?|family\s+of\s+\d+)\b",
        "small_children": r"\b(small\s+children|young\s+kids|no\s+children|no\s+kids)\b",
        "elderly_person": r"\b(ground[- ]floor\s+bed|step[- ]free|elderly.*not\s+needed)\b",
        "separate_portions": r"\b(single\s+family|one\s+family|rentable\s+upper\s+portion|two\s+kitchens)\b",
        "servant_quarter": r"\b(servant\s+quarter|no\s+servant|maid\s+room)\b",
        "study_room": r"\b(study\s+room|home\s+office|no\s+study)\b",
    }
    for fq in adaptive_queue:
        if fq in ans_keys or _is_skipped(fq, skipped) or counts.get(fq, 0) >= 1:
            continue
        _pat = _adaptive_already.get(fq)
        if _pat and re.search(_pat, low_compiled, re.I):
            continue
        return _emit_question(fq)

    if not cov["parking_and_outdoor"]:
        return _emit_question("parking_and_outdoor")

    service_queue: List[str] = []
    if "servant" in tags and (marla == 0.0 or marla >= 7.0):
        service_queue.append("servant_quarter")
    if "work_from_home" in tags and (marla == 0.0 or marla >= 5.0):
        service_queue.append("study_room")
    for fq in service_queue:
        if fq in ans_keys or _is_skipped(fq, skipped) or counts.get(fq, 0) >= 1:
            continue
        _pat = _adaptive_already.get(fq)
        if _pat and re.search(_pat, low_compiled, re.I):
            continue
        return _emit_question(fq)

    # 4. Style & finishing last
    if not cov["style"]:
        return _emit_question("style")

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
    raw_text: str = "",
) -> Dict[str, Any]:
    fields: Dict[str, Any] = {
        "plot_size": f"{site.get('width_ft')}x{site.get('length_ft')}" if site.get("width_ft") and site.get("length_ft") else None,
        "authority": site.get("authority") or _extract_authority_text(raw_text) or (answers or {}).get("location") or None,
        "storeys": site.get("storeys"),
        "bedrooms": parsed.get("bedrooms"),
        "cars_stated": parsed.get("cars") if isinstance(parsed.get("cars"), int) else parsed.get("cars_stated"),
        "no_porch": bool(parsed.get("no_porch")),
        "drawing_room": bool(parsed.get("drawing_room")),
        "drawing_stated": bool(parsed.get("drawing_stated")),
        "extra_rooms": list(parsed.get("extra_rooms") or []),
        "second_kitchen": bool(parsed.get("second_kitchen")),
        "dirty_kitchen": bool(parsed.get("dirty_kitchen")),
        "stair_location": parsed.get("stair_location"),
        "style": site.get("style"),
        "raw_text": raw_text,
    }
    for q in QUESTION_BANK:
        if q["effect"] != "affects_design":
            continue
        fid, qid = q["field"], q["id"]
        # Never overwrite numeric/boolean cars_stated or parsed int storeys with raw answer text.
        if fid == "cars_stated" and fields.get("cars_stated") not in (None, False):
            continue
        if fid == "storeys" and isinstance(fields.get("storeys"), int) and fields.get("storeys") > 0:
            continue
        if answers and qid in answers and answers[qid]:
            fields[fid] = answers[qid]
        elif (fid not in fields or fields[fid] is None) and qid in assumed:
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
    finish_now: bool = False,
) -> Dict[str, Any]:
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

    if validation_error and invalid_counts.get(last_architect_topic, 0) >= 2 and last_architect_topic != "plot_size":
        validation_error = None

    intent_tags, prioritized_ids = analyze_intent(raw_combined + " " + seed_prompt, float(pre_site.get("marla") or 0.0))

    llm_extra_asked = sum(
        1 for h in hist
        if str(h.get("role") or "").lower() == "architect" and str(h.get("topic") or "").startswith("ai_extra")
    )

    llm_result: Optional[Dict[str, Any]] = None
    if llm_call_fn is not None and validation_error is None and not finish_now:
        convo_text = "\n".join(
            f"{'ARCHITECT' if h['role'] == 'architect' else 'CLIENT'}: {h['text']}"
            for h in hist[-14:]
        ) or "(Interview just started)"
        understood_items = [x.strip() for x in (pre_parsed.get("understood_as") or "").split("·") if x.strip()]
        understood_text = "\n".join(f"- {u}" for u in understood_items) or "- Nothing extracted yet"
        skip_note = f"\nThe client skipped: {', '.join(skipped)}." if skipped else ""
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
Keep Marla/Kanal sizing terms naturally (1 Marla = {MARLA_SQFT:g} sq ft). Ask ONE concise plain-English question per turn.{rag_block}

=== CLIENT'S CURRENT PROMPT ===
"{(seed_prompt or '').strip()}"

=== CONVERSATION HISTORY SO FAR ===
{convo_text}{skip_note}

=== WHAT THE PARSER CURRENTLY DETECTS ===
{understood_text}

Return ONLY valid JSON:
{{
  "architect_reply": "<next single question or completion message>",
  "why": "<1 short sentence>",
  "placeholder": "<short example>",
  "options": ["<option 1>", "<option 2>", "<option 3>"],
  "topic": "<one of: plot_size, location, storeys, rooms, parking_and_outdoor, style, brief_complete>",
  "intent_tags": ["<optional tag>"],
  "next_question_ids": ["<optional ids from QUESTION_BANK>"],
  "compiled_brief": "<complete plain-English architectural prompt>",
  "interview_complete": <true or false>
}}"""
        try:
            raw = llm_call_fn(interview_prompt)
            if isinstance(raw, dict):
                llm_result = raw
            elif isinstance(raw, str) and raw.strip():
                m = re.search(r"\{.*\}", raw, re.S)
                if m:
                    data = json.loads(m.group(0))
                    if isinstance(data, dict):
                        llm_result = data
        except Exception:
            llm_result = None

    fallback_turn = _fallback_architect_turn(
        raw_combined, pre_site, pre_parsed, user_turns,
        skipped=skipped, asked_counts=asked_counts, invalid_counts=invalid_counts, assumed=assumed,
        intent_tags=intent_tags, answers=answers,
    )
    if llm_result is None or validation_error is not None or finish_now:
        llm_result = fallback_turn
    else:
        llm_topic = _canonical_topic(llm_result.get("topic"), llm_result.get("architect_reply"))
        llm_done = bool(llm_result.get("interview_complete", False))
        # Validate any LLM-suggested next_question_ids against QUESTION_BANK only
        for qid in (llm_result.get("next_question_ids") or []):
            if str(qid) in _QUESTION_BY_ID and str(qid) not in prioritized_ids:
                prioritized_ids.append(str(qid))
        if not llm_done and (cov.get(llm_topic) or asked_counts.get(llm_topic, 0) >= 2):
            llm_result = fallback_turn
        elif not llm_done and llm_topic.startswith("ai_extra") and llm_extra_asked >= _MAX_LLM_EXTRA_QUESTIONS:
            llm_result = fallback_turn
        elif llm_done and not cov["plot_size"]:
            llm_result = fallback_turn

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
    interview_complete = (bool(llm_result.get("interview_complete", False)) or finish_now) and has_plot and validation_error is None
    architect_reply = str(llm_result.get("architect_reply") or llm_result.get("architect_message") or "").strip()
    if interview_complete:
        if not architect_reply or finish_now:
            architect_reply = "Thanks, I have everything I need. Review your prompt below and press Prepare Design Prompt."
    elif "thanks, i have everything i need" in architect_reply.lower():
        architect_reply = "I still need your plot size before I can prepare the prompt."

    why_text = str(llm_result.get("why") or "").strip()
    placeholder_text = str(llm_result.get("placeholder") or "Type your answer in your own words...").strip()
    topic = str(llm_result.get("topic") or f"q_{user_turns + 1}").strip()
    options_list = _validate_llm_options(llm_result.get("options"), topic)

    updated_history = list(hist)
    if architect_reply and (
        not updated_history or updated_history[-1].get("role") != "architect" or updated_history[-1].get("text") != architect_reply
    ):
        updated_history.append({"role": "architect", "text": architect_reply, "topic": topic})

    understood_str = parsed.get("understood_as") or ""
    understood_list = [x.strip() for x in understood_str.split("·") if x.strip()]

    questions: List[Dict[str, Any]] = []
    if not interview_complete and architect_reply:
        qdef = _QUESTION_BY_ID.get(topic, {})
        questions.append({
            "id": f"{topic}_{user_turns + 1}",
            "topic": topic,
            "stage": qdef.get("stage", 1),
            "question": architect_reply,
            "why": why_text,
            "options": options_list,
            "required": bool(qdef.get("required", not has_plot)),
            "field": qdef.get("field", topic),
            "effect": qdef.get("effect", "affects_design"),
            "default": qdef.get("default"),
            "default_label": qdef.get("default_label"),
            "free_text": {"placeholder": placeholder_text, "template": "{answer}"},
            "source": "rule" if llm_call_fn is None else "ai",
        })

    covered_count = sum(1 for t in _TOPICS if cov.get(t))
    display_current = len(_TOPICS) if interview_complete else min(len(_TOPICS), max(1, covered_count + 1))

    assumed_list = [
        {"id": k, "label": v, "value": _QUESTION_BY_ID[k].get("default")}
        for k, v in assumed.items()
    ]
    if _is_skipped("kitchen_type", skipped) and not (answers or {}).get("kitchen_type"):
        if not any(d["id"] == "kitchen_type" for d in assumed_list):
            assumed_list.append({
                "id": "kitchen_type",
                "label": _QUESTION_BY_ID["kitchen_type"].get("default_label") or "1 closed kitchen (usual default)",
                "value": _QUESTION_BY_ID["kitchen_type"].get("default"),
            })
    requirements_fields = _extract_requirements_fields(
        site,
        parsed,
        answers,
        assumed,
        raw_text=f"{raw_combined} {seed_prompt} {(answers or {}).get('location', '')}",
    )
    notes_for_architect = _collect_notes_for_architect(answers)
    # Preserve non-engine household facts explicitly stated by the user.
    # Engine-readable items (servant quarter, rentable upper-floor entrance) are emitted in the design paragraph.
    _INTENT_NOTES = {
        "parents_elderly": ("household_elderly", "Elderly parents / mobility access requested"),
        "joint_family": ("household_joint_family", "Joint family living"),
        "work_from_home": ("household_wfh", "Work from home / home office needed"),
    }
    for _t in intent_tags:
        if _t in _INTENT_NOTES:
            _nk, _nv = _INTENT_NOTES[_t]
            notes_for_architect.setdefault(_nk, _nv)
    final_prompt = build_final_prompt(
        requirements_fields,
        answers=answers,
        notes=notes_for_architect,
        assumed_defaults=assumed_list,
    )
    optional_questions = _select_optional_questions(
        compiled_brief or raw_combined,
        site,
        answers=answers,
        skipped=skipped,
        round_num=round_num,
        prioritized_ids=prioritized_ids,
        intent_tags=intent_tags,
    )

    return {
        "compiled_brief": compiled_brief,
        "final_prompt": final_prompt,
        "architect_reply": architect_reply,
        "architect_message": architect_reply,
        "topic": topic,
        "history": updated_history,
        "questions": questions,
        "optional_questions": optional_questions,
        "round": max(1, min(_MAX_OPTIONAL_ROUNDS, int(round_num or 1))),
        "max_rounds": _MAX_OPTIONAL_ROUNDS,
        "intent_tags": intent_tags,
        "understood": understood_list,
        "understood_as": understood_str,
        "progress": {"current": len(_TOPICS) if interview_complete else display_current, "total": len(_TOPICS)},
        "question_number": display_current,
        "validation_error": validation_error,
        "assumed_defaults": assumed_list,
        "authority_needs_confirm": "location" in assumed,
        "requirements_fields": requirements_fields,
        "notes_for_architect": notes_for_architect,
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
    finish_now: bool = False,
) -> Dict[str, Any]:
    return conduct_architect_interview(
        prompt=prompt,
        history=history,
        answers=answers,
        skipped=skipped,
        message=message,
        llm_call_fn=llm_call_fn,
        round_num=round_num,
        finish_now=finish_now,
    )
