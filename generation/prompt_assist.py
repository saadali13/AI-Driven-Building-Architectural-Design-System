"""Helps a user write a brief the system fully understands, and reads plot details from a plot image.

improve_prompt(prompt)
    Reads the prompt the same way generation does (read_brief), then reports, clause by clause, what was understood
    and what was not; lists the facts that change the design but were not given (city/authority, facing,
    bathrooms...); and offers a clearer version of the user's OWN words grouped by topic. Nothing is invented: the
    suggested prompt only reorders and labels the user's clauses (an AI rewrite, when a key is configured, is kept
    only if it adds no number, room or place the user did not write, and reads at least as well). The user accepts
    or edits it; it is never applied automatically.

read_plot_image(data, mime)
    Reads plot dimensions, shape, road side, facing and society from a plot photo, allotment letter, site plan or
    hand sketch (Gemini vision). Returns the values with the text it read them from and a confidence, plus a sentence
    to add to the brief. The user must confirm; the image is not stored.
"""
from __future__ import annotations

import base64
import json
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

CATS: List[Tuple[str, str, str]] = [
    ("plot", "Plot", r"\b(marla|kanal|gaz|sq\.? ?(ft|yd|yards?|feet)|square\s+yards?|\d+\s*['\"]?\s*[x×\*]\s*\d+|plot|square)\b"),
    ("location", "City / authority",
     r"\b(cda|lda|rda|dha|bahria|sbca|kda|fda|mda|pda|islamabad|lahore|rawalpindi|pindi|karachi|peshawar|multan|"
     r"faisalabad|society|sector|phase|scheme|town|[a-i]-\d{1,2})\b"),
    ("facing", "Facing / corner", r"\b(north|south|east|west)(\s*-?\s*facing)?\b|\bcorner\b|\bfacing\b|\bpark facing\b"),
    ("storeys", "Storeys", r"\b(storey|storeys|story|stories|double|single|triple|basement|mumty|manzil|ground\s*\+|g\s*\+\s*\d)\b"),
    ("bedrooms", "Bedrooms", r"\b(bed\s*rooms?|beds?|kamr[ae]y?|kamre|master)\b"),
    ("bathrooms", "Bathrooms", r"\b(baths?|bathrooms?|washrooms?|toilets?|attached|powder)\b"),
    ("kitchen", "Kitchen", r"\bkitchens?\b"),
    ("living", "Living rooms", r"\b(lounge|drawing|dining|living|tv|family room|sitting)\b"),
    ("parking", "Parking", r"\b(porch|garage|cars?|parking)\b"),
    ("outdoor", "Outdoor", r"\b(lawn|garden|terrace|roof|courtyard|balcony|green)\b"),
    ("extra", "Other rooms", r"\b(servant|prayer|store|laundry|study|guest|gym|office|pantry|stair|lift|elevator)\b"),
    ("style", "Style / front", r"\b(modern|spanish|contemporary|classic(al)?|traditional|minimal(ist)?|colonial|style|"
                               r"elevation|front|cladding|stone|wood|brick|glass)\b"),
    ("family", "Who lives here", r"\b(joint family|parents|kids|children|elderly|family|couple)\b"),
]
ORDER = [c[0] for c in CATS]
LABEL = {c[0]: c[1] for c in CATS}
_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
              "ten": 10, "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "panch": 5, "paanch": 5}


def _clauses(prompt: str) -> List[str]:
    parts = re.split(r"[\n;,.](?!\d)|\band also\b|\balso\b", prompt)
    return [p.strip(" -•\t") for p in parts if p and len(p.strip(" -•\t")) >= 2]


def _cats(clause: str) -> List[str]:
    t = clause.lower()
    return [k for k, _l, rx in CATS if re.search(rx, t)]


def _numbers(text: str) -> List[float]:
    t = text.lower()
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", t)]
    nums += [float(v) for w, v in _NUM_WORDS.items() if re.search(rf"\b{w}\b", t)]
    return sorted(nums)


_READABLE_AUTHORITY = {
    "DHA_LAHORE": "DHA Lahore",
    "DHA_ISB_RWP": "DHA Islamabad/Rawalpindi",
    "DHA_KARACHI": "DHA Karachi",
    "BAHRIA_RWP_ISB": "Bahria Town Rawalpindi/Islamabad",
    "BAHRIA_LAHORE": "Bahria Town Lahore",
    "BAHRIA_KARACHI": "Bahria Town Karachi",
    "LDA": "LDA",
    "CDA": "CDA",
    "RDA": "RDA",
    "SBCA": "SBCA",
    "KDA": "KDA",
    "FDA": "FDA",
    "MDA": "MDA",
    "PDA": "PDA",
    "DHA_PESHAWAR": "DHA Peshawar",
    "QDA": "QDA",
    "DHA_MULTAN": "DHA Multan",
    "DHA_GUJRANWALA": "DHA Gujranwala",
    "DHA_QUETTA": "DHA Quetta",
}

_CITY_RE = re.compile(
    r"\b(lahore|islamabad|rawalpindi|pindi|karachi|multan|peshawar|faisalabad|quetta|gujranwala|sialkot)\b",
    re.IGNORECASE,
)


def _readable_authority(auth: str) -> str:
    if not auth:
        return ""
    key = auth.strip().upper()
    return _READABLE_AUTHORITY.get(key, auth.replace("_", " ").strip())


def _ambiguous_authority(prompt: str) -> Optional[str]:
    """If DHA/Bahria is mentioned without an explicit city, return the user's readable phrase."""
    low = (prompt or "").lower()
    if _CITY_RE.search(low):
        return None
    m_dha = re.search(r"\bdha(?:\s+phase\s*\d+[a-z]?)?\b", prompt, re.IGNORECASE)
    if m_dha:
        raw = re.sub(r"\s+", " ", m_dha.group(0)).strip()
        raw = re.sub(r"\bdha\b", "DHA", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\bphase\b", "Phase", raw, flags=re.IGNORECASE)
        return raw
    m_bahria = re.search(r"\bbahria(?:\s+town)?(?:\s+phase\s*\d+[a-z]?)?\b", prompt, re.IGNORECASE)
    if m_bahria:
        raw = re.sub(r"\s+", " ", m_bahria.group(0)).strip()
        return raw.title().replace("Dha", "DHA")
    return None


_STOPWORDS = frozenset({
    # English filler
    "but", "please", "without", "with", "and", "the", "a", "an", "actually", "make", "it",
    "also", "want", "need", "like", "sorry", "instead", "change", "to", "for", "in", "on",
    "at", "of", "or", "just", "only", "very", "really", "dont", "don't", "do", "not", "no",
    "none", "nothing", "needed", "yes", "yeah", "ok", "okay", "done", "good", "all",
    "big", "large", "small", "tiny", "wide", "plus", "separate", "each", "per",
    "maybe", "sure", "definitely", "thanks", "thank",
    # Roman Urdu filler
    "bhi", "aur", "ka", "ki", "ke", "hai", "hain", "hun", "hoon", "chahiye", "mein", "me",
    "pe", "par", "ko", "koi", "nahi", "nahin", "na", "bas", "theek", "acha", "achha",
    "mera", "meri", "mere", "ye", "yeh", "wo", "ghar", "chhota", "chota", "bara", "bari",
    "lekin", "magar", "ek", "aik", "zaroor", "zarur", "shukriya", "ji", "haan",
})

_NEGATABLE_FEATURES = (
    ("car porch", r"(?:car\s+porch|porch|garage|gar(?:i|iyan|y)|cars?)"),
    ("lawn", r"(?:lawn|garden)"),
    ("basement", r"basement"),
    ("study", r"(?:study(?:\s+room)?|office)"),
    ("servant quarter", r"(?:servant\s+quarters?|servant(?:\s+room)?)"),
    ("dining room", r"dining(?:\s+room)?"),
    ("drawing room", r"(?:drawing(?:\s+room)?|majlis|baithak)"),
    ("roof terrace", r"(?:roof\s*top\s+terrace|rooftop\s+terrace|roof\s+terrace|terrace)"),
    ("dirty kitchen", r"dirty\s+kitchen"),
    ("prayer room", r"prayer(?:\s+room)?"),
    ("store room", r"(?:store\s+room|store|pantry)"),
)


def _extract_negated_features(prompt: str) -> set:
    neg = set()
    low = (prompt or "").lower()
    for canon, pat in _NEGATABLE_FEATURES:
        if re.search(rf"\bno\s+{pat}\b", low):
            neg.add(canon)
    return neg


def _extract_unknown_features(prompt: str, known_extra: List[str]) -> List[str]:
    """Extract leftover 1-3 word noun phrases not covered by standard patterns or stopwords."""
    s = prompt or ""
    strip_patterns = (
        r"\b(?:\d+(?:\.\d+)?\s*)?(?:marla|kanal|gaz|sq\.?\s*(?:ft|yd|yards?|feet)|square\s+yards?)\b",
        r"\b\d+(?:\.\d+)?\s*['\"]?\s*(?:by|[x×\*])\s*\d+(?:\.\d+)?\s*['\"]?(?:\s*(?:ft|feet))?\b",
        r"\b(?:cda|lda|rda|dha|bahria(?:\s+town)?|sbca|kda|fda|mda|pda|phase\s*\d+[a-z]?|sector\s*[A-Za-z]-?\d{1,2})\b",
        r"\b[A-Za-z]-\d{1,2}(?:/\d)?\b",
        _CITY_RE.pattern,
        r"\b(?:\d+|single|double|triple|one|two|three|ek|do|teen)\s*(?:storey|storeys|story|stories|floors?|manzil)\b",
        r"\b(?:no\s+)?(?:basement|mumty|plot|corner)\b",
        r"\b(?:north|south|east|west|shumal|junub|mashriq|maghrib)(?:\s*-?\s*facing)?\b",
        r"\b(?:\d+|one|two|three|four|five|six|ek|do|teen|char|chaar|panch|paanch)?\s*(?:ground|first|second|upper|lower)?\s*(?:floor)?\s*(?:master\s+)?(?:bed\s*rooms?|bedrooms?|beds?|kamr[ae]y?|kamre|rooms?)\b",
        r"\b(?:\d+\s+)?(?:attached\s+)?(?:bath\s*rooms?|bathrooms?|baths?|washrooms?|toilets?|powder\s+room)\b",
        r"\b(?:\d+\s+)?(?:open\s+|dirty\s+)?kitchens?(?:\s+open)?\b",
        r"\b(?:no\s+)?(?:drawing\s+room|drawing|dining\s+room|dining|tv\s+lounge|lounge|living\s+room|car\s+porch|porch|garage|(?:\d+\s*-?\s*car)|(?:big|large|small|chh?ota|bara|rear)?\s*lawn|garden|roof\s*top\s+terrace|rooftop\s+terrace|roof\s+terrace|study|servant\s+quarters?|servant|prayer\s+room|store\s+room|store)\b",
        r"\b(?:modern|contemporary|spanish|traditional|minimalist|classical?|style)\b",
        r"\b(?:house|villa|bungalow|floor|ground|first|second|joint|family|parents)\b",
    )
    for pat in strip_patterns:
        s = re.sub(pat, ",", s, flags=re.IGNORECASE)
    for ex in known_extra:
        if ex:
            s = re.sub(rf"\b{re.escape(ex)}\b", ",", s, flags=re.IGNORECASE)
    out: List[str] = []
    for chunk in re.split(r"[,;\n]+|\b(?:and|aur|but|lekin|magar|with)\b", s, flags=re.IGNORECASE):
        words = [
            w for w in re.findall(r"[A-Za-z0-9'-]+", chunk)
            if w.lower() not in _STOPWORDS and len(w) >= 2 and re.search(r"[a-zA-Z]", w)
        ]
        if 1 <= len(words) <= 3:
            phrase = " ".join(words)
            if phrase.lower() not in {x.lower() for x in out}:
                out.append(phrase)
    return out


def _understood_map(reading: Dict[str, Any], prompt: str) -> Dict[str, Optional[str]]:
    """category -> short text of what the system understood (None = not understood)."""
    req = reading.get("requirements") or {}
    plot = reading.get("plot") or {}
    out: Dict[str, Optional[str]] = {k: None for k in ORDER}
    m_gaz = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:gaz|sq\.?\s*yd|sqyd|square\s+yards?)\b", prompt, re.IGNORECASE)
    if m_gaz and not re.search(r"\b(?:marla|kanal)\b", prompt, re.IGNORECASE):
        out["plot"] = f"{m_gaz.group(1)} sq yd"
    elif plot.get("width_ft") and plot.get("length_ft"):
        out["plot"] = f"{plot['width_ft']:g} × {plot['length_ft']:g} ft" + (f" ({plot['marla']:g} marla)" if plot.get("marla") else "")
    m_city_sector = re.search(r"\b([A-Za-z]-\d{1,2}(?:/\d)?)\b", prompt)
    sector_str = m_city_sector.group(1).upper() if m_city_sector else None
    if re.search(CATS[1][2], prompt.lower()):
        amb = _ambiguous_authority(prompt)
        if amb:
            out["location"] = amb
        else:
            m_city = _CITY_RE.search(prompt)
            m_bahria = re.search(r"\bbahria(?:\s+town)?(?:\s+phase\s*\d+[a-z]?)?\b", prompt, re.IGNORECASE)
            if m_bahria and m_city:
                b_txt = re.sub(r"\s+", " ", m_bahria.group(0)).strip().title()
                if "town" not in b_txt.lower():
                    b_txt = re.sub(r"^Bahria\b", "Bahria Town", b_txt)
                loc_city = f"{sector_str}, {m_city.group(1).title()}" if sector_str else m_city.group(1).title()
                out["location"] = f"{b_txt}, {loc_city}"
            else:
                try:
                    from generation.rag.hybrid_rag import resolve_authority_and_city
                    auth, city = resolve_authority_and_city(prompt)
                    r_auth = _readable_authority(auth)
                    city_label = m_city.group(1).title() if m_city else city
                    if sector_str and city_label and sector_str.lower() not in city_label.lower():
                        city_label = f"{sector_str}, {city_label}"
                    if city_label and city_label.lower() not in r_auth.lower():
                        out["location"] = f"{r_auth} ({city_label})"
                    else:
                        out["location"] = r_auth or city_label or "stated"
                except Exception:
                    out["location"] = "stated"
    facing_parts: List[str] = []
    m_dir = re.search(r"\b(north|south|east|west|shumal|junub|mashriq|maghrib)(?:\s*-?\s*facing)?\b", prompt, re.IGNORECASE)
    if m_dir:
        dir_map = {"shumal": "north", "junub": "south", "mashriq": "east", "maghrib": "west"}
        d = dir_map.get(m_dir.group(1).lower(), m_dir.group(1).lower())
        facing_parts.append(f"{d} facing")
    if re.search(r"\bcorner\b", prompt, re.IGNORECASE):
        facing_parts.append("corner plot")
    if facing_parts:
        out["facing"] = ", ".join(facing_parts)
    if reading.get("storeys"):
        out["storeys"] = f"{reading['storeys']} storey" + ("s" if reading["storeys"] > 1 else "")
    m_kamre = re.search(r"\b(\d+)\s+(?:kamr[ae]y?|kamre|rooms?)\b", prompt, re.IGNORECASE)
    if m_kamre and not re.search(r"\bbed(?:room)?s?\b", prompt, re.IGNORECASE):
        out["bedrooms"] = f"{m_kamre.group(1)} rooms"
    else:
        beds_val = req.get("bedrooms") or reading.get("bedrooms")
        if not beds_val:
            m_bed = re.search(
                r"\b(\d+|one|two|three|four|five|six|ek|do|teen|char|chaar|panch|paanch)\s+bed(?:room)?s?\b",
                prompt,
                re.IGNORECASE,
            )
            if m_bed and not _floor_beds(prompt):
                raw_n = m_bed.group(1).lower()
                beds_val = int(raw_n) if raw_n.isdigit() else _NUM_WORDS.get(raw_n)
        if beds_val:
            out["bedrooms"] = f"{beds_val} bedrooms"
    m_bath_n = re.search(r"\b(\d+)\s+(?:attached\s+)?(?:bath(?:room)?s?|washrooms?|toilets?)\b", prompt, re.IGNORECASE)
    if m_bath_n:
        out["bathrooms"] = f"{m_bath_n.group(1)} bathrooms"
    elif re.search(r"\battached\s+baths?(?:rooms?)?\b", prompt, re.IGNORECASE):
        out["bathrooms"] = "attached baths"
    elif re.search(r"\b(?:baths?|bathrooms?|washrooms?|toilets?|powder)\b", prompt, re.IGNORECASE) and (req.get("bathrooms") or reading.get("bathrooms")):
        out["bathrooms"] = f"{req.get('bathrooms') or reading.get('bathrooms')} bathrooms"
    m_kit_n = re.search(r"\b(\d+)\s+kitchens?\b", prompt, re.IGNORECASE)
    if m_kit_n:
        out["kitchen"] = f"{m_kit_n.group(1)} kitchens"
    elif req.get("kitchen_stated") or req.get("dirty_kitchen"):
        out["kitchen"] = "kitchen" + (" + dirty kitchen" if req.get("dirty_kitchen") else "")
    negated = _extract_negated_features(prompt)
    living_items: List[str] = []
    if (req.get("drawing_stated") or re.search(r"\bdrawing\s+room\b", prompt, re.IGNORECASE)) and "drawing room" not in negated:
        living_items.append("drawing room")
    if (req.get("dining_stated") or re.search(r"\bdining\s+room\b", prompt, re.IGNORECASE)) and "dining room" not in negated:
        living_items.append("dining room")
    elif re.search(r"\bdining\b", prompt, re.IGNORECASE) and "dining room" not in negated:
        living_items.append("dining room")
    if re.search(r"\b(?:lounge|living\s+room|sitting\s+room|family\s+room)\b", prompt, re.IGNORECASE):
        living_items.append("TV lounge" if re.search(r"\btv\b", prompt, re.IGNORECASE) else "lounge")
    if living_items:
        out["living"] = ", ".join(living_items)
    m_cars = re.search(r"\b(\d+|one|two|three|ek|do|teen)\s*-?\s*cars?\b", prompt, re.IGNORECASE)
    if "car porch" in negated or req.get("no_porch"):
        out["parking"] = "no car porch"
    elif m_cars:
        out["parking"] = f"{m_cars.group(1)}-car porch"
    elif req.get("cars_stated") and req.get("cars") and int(req.get("cars")) > 1:
        out["parking"] = f"porch for {req.get('cars')} car(s)"
    elif req.get("porch_stated") or req.get("cars_stated") or re.search(r"\b(?:car\s+porch|porch|garage)\b", prompt, re.IGNORECASE):
        out["parking"] = "car porch"
    if "lawn" in negated:
        out["outdoor"] = "no lawn"
    elif re.search(r"\b(?:big|large|bara|bari|wide)\s+lawn\b", prompt, re.IGNORECASE):
        out["outdoor"] = "large lawn"
    elif re.search(r"\b(?:small|chh?ota|chh?oti|tiny)\s+lawn\b", prompt, re.IGNORECASE):
        out["outdoor"] = "small lawn"
    elif re.search(r"\brear\s+lawn\b", prompt, re.IGNORECASE):
        out["outdoor"] = "rear lawn"
    elif re.search(r"\blawn\b", prompt, re.IGNORECASE):
        out["outdoor"] = "lawn"
    elif re.search(r"\broof\s*top\s+terrace\b", prompt, re.IGNORECASE) and "roof terrace" not in negated:
        out["outdoor"] = "roof top terrace"
    else:
        outdoor = [
            k.replace("_", " ") for k in ("garden", "rear_lawn", "roof_terrace", "roof_garden")
            if req.get(k) and not ("lawn" in negated and "lawn" in k) and not ("roof terrace" in negated and "terrace" in k)
        ]
        if outdoor:
            out["outdoor"] = ", ".join(outdoor)
    extra_list = [
        str(e.get("name") if isinstance(e, dict) else e) for e in (req.get("extra_rooms") or [])
        if str(e.get("name") if isinstance(e, dict) else e).lower() not in negated
    ]
    if out.get("living"):
        liv_low = out["living"].lower()
        extra_list = [
            x for x in extra_list
            if not (x.lower() in ("dining", "dining room") and "dining room" in liv_low)
            and not (x.lower() in ("drawing", "drawing room") and "drawing room" in liv_low)
        ]
    if re.search(r"\blibrary\b", prompt, re.IGNORECASE) and not re.search(r"\bstudy\b", prompt, re.IGNORECASE) and "library" not in negated:
        extra_list = ["library" if x.lower() == "study" else x for x in extra_list]
        if not any("library" in x.lower() for x in extra_list):
            extra_list.append("library")
    for phrase in (
        "servant quarter", "dressing room", "swimming pool", "home theater", "home cinema",
        "elevator", "jacuzzi", "bbq area", "barbecue", "gazebo", "patio", "sauna",
    ):
        if phrase in negated:
            continue
        if re.search(rf"\b{re.escape(phrase)}\b", prompt, re.IGNORECASE):
            if phrase == "servant quarter":
                extra_list = ["servant quarter" if x.lower() == "servant" else x for x in extra_list]
            if not any(phrase in x.lower() for x in extra_list):
                extra_list.append(phrase)
    if re.search(r"\bbasement\b", prompt, re.IGNORECASE) and "basement" not in negated and not any("basement" in x.lower() for x in extra_list):
        extra_list.append("basement")
    if "basement" in negated and not any("no basement" in x.lower() for x in extra_list):
        extra_list.append("no basement")
    for unk in _extract_unknown_features(prompt, extra_list):
        if unk.lower() not in negated and not any(unk.lower() in x.lower() for x in extra_list):
            extra_list.append(unk)
    if extra_list:
        out["extra"] = ", ".join(extra_list)[:120]
    if reading.get("style"):
        out["style"] = str(reading["style"])
    return out


def _clause_status(clause: str, understood: Dict[str, Optional[str]], reading: Dict[str, Any]) -> Dict[str, Any]:
    cats = _cats(clause)
    if not cats:
        return {"text": clause, "topics": [], "status": "not_understood",
                "why": "This part does not match anything the designer reads (rooms, plot, storeys, style...)."}
    if cats == ["family"] or set(cats) <= {"family"}:
        return {"text": clause, "topics": cats, "status": "context",
                "why": "Noted as context; say what rooms this needs (e.g. 'ground floor bedroom for parents')."}
    low = clause.lower()
    got = [c for c in cats if understood.get(c) or c == "family"]
    if "bedrooms" in cats and _floor_beds(clause) and not understood.get("bedrooms"):
        return {"text": clause, "topics": cats, "status": "not_understood",
                "why": "Bedrooms per floor are not read on their own. Write the total first, e.g. "
                       "'5 bedrooms: 2 on ground floor, 3 on first floor' (the suggestion below does this)."}
    if "kitchen" in cats and any(n >= 2 for n in _numbers(clause)) and "dirty" not in low:
        return {"text": clause, "topics": cats, "status": "partly",
                "why": "One kitchen is designed. If you mean a second working kitchen, write 'kitchen and dirty kitchen'; "
                       "two full kitchens (one per family) are not supported yet."}
    if "living" in cats and re.search(r"\b(lounge|dining|tv|living|sitting|family room)\b", low) and "drawing" not in low:
        if re.search(r"\b(per|each|every)\s+floor\b|\bon (both|all) floors\b", low):
            return {"text": clause, "topics": cats, "status": "partly",
                    "why": "A lounge on each floor is not followed yet; the designer places the lounge and dining itself."}
    if len(got) == len(cats):
        # per-floor counts are a frequent miss: "2 ground floor bedrooms ... 3 first floor bedrooms"
        if "bedrooms" in cats and re.search(r"\b(ground|first|upper|lower|second)\s+floor\b", clause.lower()) and \
                not (reading.get("requirements") or {}).get("bedrooms_by_floor"):
            return {"text": clause, "topics": cats, "status": "partly",
                    "why": "Bedrooms are read as a total; which floor each is on may not be followed."}
        return {"text": clause, "topics": cats, "status": "understood",
                "understood_as": "; ".join(f"{LABEL[c]}: {understood[c]}" for c in cats if understood.get(c))}
    missing = [c for c in cats if c not in got]
    st = "partly" if got else "not_understood"
    return {"text": clause, "topics": cats, "status": st,
            "why": "Not read: " + ", ".join(LABEL[c].lower() for c in missing) + "."}


QUESTIONS = {
    "plot": "What is the plot size? e.g. '10 marla 35x65' or '1 kanal 50x90'.",
    "location": "Which city and authority or society? (e.g. CDA Islamabad, LDA Lahore, DHA, Bahria). Setbacks depend on it; "
                "without it LDA Lahore rules are used.",
    "facing": "Which way does the plot face, and is it a corner plot? (e.g. 'north facing', 'corner plot').",
    "storeys": "How many storeys? (single, double, or ground + 2).",
    "bedrooms": "How many bedrooms (and on which floor)?",
    "bathrooms": "How many bathrooms, and which bedrooms need attached baths?",
    "kitchen": "One kitchen, or also a dirty kitchen?",
    "parking": "Car porch for how many cars?",
    "style": "Which front style? (Modern, Spanish, Contemporary stone & wood, Classic...)",
}


_FLOOR_BED = re.compile(r"\b(\d+|one|two|three|four|five|six|ek|do|teen|char|chaar|panch|paanch)\s+"
                        r"(?:(ground|first|second|third|upper|lower)\s+floor\s+)?bed\s*rooms?(?:\s+\w+){0,4}?"
                        r"(?:\s+(?:on|at|in)\s+(?:the\s+)?(ground|first|second|third|upper|lower)\s+floor)?", re.I)


def _floor_beds(clause: str) -> List[Tuple[int, str]]:
    out = []
    for m in _FLOOR_BED.finditer(clause):
        floor = m.group(2) or m.group(3)
        if floor:
            n = m.group(1).lower()
            out.append((int(n) if n.isdigit() else _NUM_WORDS.get(n, 0), floor.lower()))
    return [x for x in out if x[0]]


def _structured(prompt: str) -> str:
    """The user's own clauses grouped by topic. The one addition: when bedrooms are given floor by floor, their
    total (the sum of the user's own numbers) is written first, because the designer reads the total."""
    groups: Dict[str, List[str]] = {}
    other: List[str] = []
    for c in _clauses(prompt):
        cats = _cats(c)
        if not cats:
            other.append(c)
            continue
        key = next(k for k in ORDER if k in cats)
        groups.setdefault(key, []).append(c)
    lines = []
    head = groups.pop("plot", []) + groups.pop("location", []) + groups.pop("facing", [])
    if head:
        lines.append(", ".join(head) + ".")
    per_floor = [fb for c in groups.get("bedrooms", []) for fb in _floor_beds(c)]
    for k in ORDER:
        if groups.get(k):
            if k == "bedrooms" and per_floor and not any(re.search(r"\b\d+\s+bed", c.lower()) and not _floor_beds(c)
                                                         for c in groups[k]):
                total = sum(n for n, _f in per_floor)
                split = ", ".join(f"{n} on {f} floor" for n, f in per_floor)
                lines.append(f"Bedrooms: {total} bedrooms: {split} (" + "; ".join(groups[k]) + ").")
                continue
            lines.append(f"{LABEL[k]}: " + "; ".join(groups[k]) + ".")
    if other:
        if not lines:
            return prompt                       # nothing to organise
        lines.append("Other: " + "; ".join(other) + ".")
    return "\n".join(lines)


_AI_REWRITE = """Rewrite this house brief for a Pakistani residential design system as short, clear English lines
(plot and location first, then storeys, then rooms floor by floor, then parking, outdoor and style).
Translate Roman Urdu to English. Do NOT add any room, number, size, place, style or feature that is not in the brief.
Keep every requirement. If something is unclear, keep the user's words. Return JSON {"prompt": "..."}.
BRIEF:
"""

_AI_REWRITE_CHANGE = """Rewrite this residential floor-plan {mode_label} instruction into 1-2 short, clear English sentences for a CAD layout tool.
Translate any Roman Urdu to English. Do NOT add any room, floor, number, dimension, place, style or feature that is not in the user's text.
Return JSON {{"prompt": "..."}}.
USER TEXT:
"""

_STRICT_ROOM_WORDS = (
    "master bedroom", "dirty kitchen", "car porch", "drawing room", "dining room", "tv lounge",
    "powder room", "servant quarter", "prayer room", "store room", "open kitchen",
    "dressing room", "swimming pool", "roof top terrace", "rooftop terrace", "roof terrace",
    "bedroom", "bedrooms", "bath", "bathroom", "bathrooms", "washroom", "washrooms", "kitchen",
    "drawing", "dining", "lounge", "servant", "study", "store", "prayer",
    "porch", "terrace", "basement", "balcony", "laundry", "foyer", "lobby",
    "veranda", "courtyard", "lawn", "mumty", "stairs", "staircase", "entrance", "gym",
)

_STRICT_FLOOR_WORDS = (
    "ground", "first", "second", "triple", "double", "single",
    "upper", "lower", "mezzanine", "rooftop",
)

_NON_DESIGN_WARNING = "This doesn't look like a design change. Describe what to change in the house."

_VARIATION_FORBIDDEN_RE = re.compile(
    r"\b(?:\d+(?:\.\d+)?\s*(?:marla|kanal|sq\.?\s*(?:ft|yd|yards?|feet)|gaz)"
    r"|plot\s+size"
    r"|(?:\d+|one|two|three|four|single|double|triple)\s*(?:storey|storeys|story|stories|manzil))\b",
    re.IGNORECASE,
)

_ROMAN_URDU_WORDS = (
    (r"\bmaster\s+kamra\b", "master bedroom"),
    (r"\bkamray\b", "rooms"),
    (r"\bkamra\b", "room"),
    (r"\bbawarchikhana\b", "kitchen"),
    (r"\bghusal\s*khana\b", "bathroom"),
    (r"\bghusal\b", "bathroom"),
    (r"\bghar\b", "house"),
    (r"\bmanzil\b", "storey"),
    (r"\bmein\b", "in"),
    (r"\baur\b", "and"),
    (r"\bupar\b", "upper"),
    (r"\bneeche\b", "ground"),
    (r"\bgaraj\b", "car porch"),
    (r"\bsahan\b", "courtyard"),
    (r"\bchhat\b", "roof"),
    (r"\bseeri(?:yan)?\b", "stairs"),
)


def _norm_cmp(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _format_dimensions(text: str) -> str:
    return re.sub(
        r"\b(\d+(?:\.\d+)?)\s*['\"]?\s*(?:by|[x×\*])\s*(\d+(?:\.\d+)?)\s*['\"]?(?:\s*(?:ft|feet))?(?!\s*m\b)",
        r"\1 x \2 ft",
        text,
        flags=re.IGNORECASE,
    )


_LEFTOVER_ROMAN_URDU_RE = re.compile(
    r"\b(?:karo|kar|do|thora|bara|chota|hatao|nikal|nikaal|shamil|mein|pe|par|aur|ek|"
    r"ghar|manzil|kamra|kamray|seeri|seeriyan|le|jao|uske|sath|banao|bana|ko|chahiye|lagao|laga|lagado)\b",
    re.IGNORECASE,
)


def _translate_roman_urdu_clause(clause: str) -> str:
    raw_clause = re.sub(r"\s+", " ", (clause or "").strip())
    if not raw_clause:
        return ""
    c = _format_dimensions(raw_clause)
    suffix = ""
    m_floor = re.search(
        r"\s+(?:on\s+(?:the\s+)?)?(ground|first|second|upper|lower)\s+floor\s+(?:pe|par|mein|me)\b\s*$",
        c,
        flags=re.IGNORECASE,
    )
    if m_floor:
        suffix = f" on the {m_floor.group(1).lower()} floor"
        c = c[:m_floor.start()].strip()

    for pat, repl in _ROMAN_URDU_WORDS:
        c = re.sub(pat, repl, c, flags=re.IGNORECASE)
    c = re.sub(r"\bus\s*ke\s+sath\b", "next to it", c, flags=re.IGNORECASE)
    c = re.sub(r"\bek\b", "a", c, flags=re.IGNORECASE)

    # Handle common verb-at-end Roman Urdu patterns cleanly
    patterns = (
        (r"^(.+?)\s+(?:ko\s+)?(?:to\s+|on\s+)?(?:the\s+)?(ground|first|second|upper|lower)\s+floor\s+(?:pe|par|mein|me)\s+le\s+jao$", r"move the \1 to the \2 floor"),
        (r"^(.+?)\s+in\s+(.+?)\s+(?:lagao|laga\s+do|lagado)$", r"add a \2 in the \1"),
        (r"^(.+?)\s+(?:lagao|laga\s+do|lagado)$", r"add a \1"),
        (r"^next to it\s+(.+?)\s+(?:banao|bana\s+do)$", r"add a \1 next to it"),
        (r"^(.+?)\s+(?:banao|bana\s+do)$", r"add a \1"),
        (r"^(.+?)\s+(?:ko\s+)?thora\s+(?:sa\s+)?bara\s+kar(?:o|\s+do)$", r"make the \1 a little larger"),
        (r"^(.+?)\s+(?:ko\s+)?bara\s+kar(?:o|\s+do)$", r"make the \1 larger"),
        (r"^(.+?)\s+(?:ko\s+)?thora\s+(?:sa\s+)?chota\s+kar(?:o|\s+do)$", r"make the \1 a little smaller"),
        (r"^(.+?)\s+(?:ko\s+)?chota\s+kar(?:o|\s+do)$", r"make the \1 smaller"),
        (r"^(.+?)\s+(?:ko\s+)?(?:hatao|hata\s+do|nikal\s+do|nikaal\s+do)$", r"remove \1"),
        (r"^(.+?)\s+(?:ko\s+)?(?:add\s+kar(?:o|\s+do)|shamil\s+kar(?:o|\s+do))$", r"add \1"),
    )
    for pat, repl in patterns:
        m = re.match(pat, c, flags=re.IGNORECASE)
        if m:
            strip_rx = r"^(?:the)\s+" if repl.startswith(("add ", "remove ")) else r"^(?:the|a|an)\s+"
            subj = re.sub(strip_rx, "", m.group(1).strip(), flags=re.IGNORECASE)
            out = repl.replace(r"\1", subj)
            if m.lastindex and m.lastindex >= 2:
                arg2 = re.sub(r"^(?:the|a|an)\s+", "", m.group(2).strip(), flags=re.IGNORECASE)
                out = out.replace(r"\2", arg2.lower() if "floor" in out else arg2)
            out = re.sub(r"\btv\b", "TV", out + suffix, flags=re.IGNORECASE)
            return raw_clause if _LEFTOVER_ROMAN_URDU_RE.search(out) else out

    # Remaining standalone phrases if not at end of clause
    c = re.sub(r"\bthora\s+(?:sa\s+)?bara\s+kar(?:o|\s+do)\b", "make a little larger", c, flags=re.IGNORECASE)
    c = re.sub(r"\bbara\s+kar(?:o|\s+do)\b", "make larger", c, flags=re.IGNORECASE)
    c = re.sub(r"\bchota\s+kar(?:o|\s+do)\b", "make smaller", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:hatao|hata\s+do|nikal\s+do|nikaal\s+do)\b", "remove", c, flags=re.IGNORECASE)
    c = re.sub(r"\b(?:add\s+kar(?:o|\s+do)|shamil\s+kar(?:o|\s+do))\b", "add", c, flags=re.IGNORECASE)
    # "remove kitchen" -> "remove the kitchen", "move kitchen to the back" -> "move the kitchen to the back"
    c = re.sub(
        r"^(remove|move|resize|enlarge|widen|shift|swap|open|close)\s+(?!the\b|a\b|an\b|my\b|all\b|this\b)([a-z]+)(\s+(?:to|toward|towards|near|next\s+to|in|on)\b.*)?$",
        lambda mm: f"{mm.group(1)} the {mm.group(2)}{mm.group(3) or ''}",
        c,
        flags=re.IGNORECASE,
    )
    out = re.sub(r"\btv\b", "TV", (c + suffix).strip(), flags=re.IGNORECASE)
    return raw_clause if _LEFTOVER_ROMAN_URDU_RE.search(out) else out


def _normalize_roman_urdu(text: str) -> str:
    raw = re.sub(r"\s+", " ", (text or "").strip())
    if not raw:
        return ""
    parts = [p.strip() for p in re.split(r"\s*(?:,|;|\n|\baur\b|\band\b)\s*", raw, flags=re.IGNORECASE) if p.strip()]
    if not parts:
        return _translate_roman_urdu_clause(raw)
    translated = [_translate_roman_urdu_clause(p) for p in parts]
    fixed: List[str] = []
    for idx, cl in enumerate(translated):
        if idx > 0 and re.search(r"\b\d+(?:\.\d+)?\s*x\s*\d+(?:\.\d+)?\s*ft\b", cl, re.IGNORECASE) and not re.match(
            r"^(?:make|set|resize|change|keep|add|remove|swap|move)\b", cl, re.IGNORECASE
        ):
            cl = "make the " + re.sub(r"^(?:the)\s+", "", cl, flags=re.IGNORECASE)
        fixed.append(cl)
    if len(fixed) == 1:
        return fixed[0]
    return ", ".join(fixed[:-1]) + " and " + fixed[-1]


def _found_tokens(text: str, vocab: Tuple[str, ...]) -> set:
    low = (text or "").lower()
    found = set()
    for word in vocab:
        if re.search(rf"\b{re.escape(word)}\b", low):
            norm = word.rstrip("s") if word.endswith("s") and word[:-1] in vocab else word
            found.add(norm)
    compound_pairs = (
        ("master bedroom", "bedroom", r"\bmaster\s+bed\s*rooms?\b", r"\bbed\s*rooms?\b"),
        ("open kitchen", "kitchen", r"\b(?:open\s+kitchen|kitchen\s+open)\b", r"\bkitchens?\b"),
        ("dirty kitchen", "kitchen", r"\bdirty\s+kitchens?\b", r"\bkitchens?\b"),
        ("drawing room", "drawing", r"\bdrawing\s+rooms?\b", r"\bdrawing\b"),
        ("dining room", "dining", r"\bdining\s+rooms?\b", r"\bdining\b"),
        ("car porch", "porch", r"\bcar\s+porch(?:es)?\b", r"\bporch(?:es)?\b"),
        ("store room", "store", r"\bstore\s+rooms?\b", r"\bstore\b"),
        ("prayer room", "prayer", r"\bprayer\s+rooms?\b", r"\bprayer\b"),
    )
    for comp, base, comp_rx, base_rx in compound_pairs:
        if comp in found and base in found:
            rem = re.sub(comp_rx, "", low)
            if not re.search(base_rx, rem):
                found.discard(base)
    return found


def _has_design_signal(text: str, mode: str) -> bool:
    low = _normalize_roman_urdu(text).lower()
    if _found_tokens(low, _STRICT_ROOM_WORDS) or _found_tokens(low, _STRICT_FLOOR_WORDS):
        return True
    if any(re.search(rx, low) for _k, _l, rx in CATS):
        return True
    if re.search(
        r"\b(wall|door|window|stair|stairs|staircase|roof|gate|pillar|column|beam|slab|ceiling|"
        r"ventilation|ots|setback|plinth|elevation|facade|layout|plan|dimension|marla|kanal|"
        r"bigger|larger|smaller|wider|longer|swap|move|shift|resize|mirror|rotate|merge|split|"
        r"enlarge|reduce|widen|remove|add|open)\b",
        low,
    ):
        return True
    if mode == "new" and re.search(r"\b(house|home|villa|bungalow)\b", low):
        return True
    return False


_VARIATION_ROOM_CHANGE_RE = re.compile(
    r"\b(?:\d+|one|two|three|four|five|ek|do|teen|char|panch)\s*(?:more|extra|additional|new|fewer|less)\s*"
    r"(?:bed\s*rooms?|beds?|bath\s*rooms?|baths?|washrooms?|kitchens?|lounges?|drawing\s+rooms?|dining\s+rooms?|rooms?)"
    r"|\b(?:add|remove|delete)\s+(?:a|an|one|two|three|\d+)?\s*"
    r"(?:bed\s*rooms?|beds?|bath\s*rooms?|baths?|washrooms?|kitchens?|servant\s+quarters?|study|store|prayer\s+room|basement|rooms?)\b",
    re.IGNORECASE,
)


def _has_plot_or_storey_change(text: str) -> bool:
    return bool(_VARIATION_FORBIDDEN_RE.search(text or ""))


def _has_room_count_change(text: str) -> bool:
    return bool(_VARIATION_ROOM_CHANGE_RE.search(text or ""))


def _strip_plot_storey_changes(text: str) -> str:
    cleaned = _VARIATION_FORBIDDEN_RE.sub("", text or "")
    cleaned = re.sub(r"\b(?:make\s+it|keep\s+it|change\s+to|with|and|,)\b", " ", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip(" ,;.-")


def _strip_room_count_changes(text: str) -> str:
    cleaned = _VARIATION_ROOM_CHANGE_RE.sub("", text or "")
    cleaned = re.sub(r"^\s*(?:and|,|with)\s+|\s+(?:and|,|with)\s*$", " ", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip(" ,;.-")


_QTY_NOUN_RE = re.compile(
    r"\b(\d+)\s*[-\s]+(?:attached\s+)?(bed\s*rooms?|beds?|bath\s*rooms?|baths?|washrooms?|kitchens?|"
    r"storeys?|stories|floors?|manzil|marla|kanal|gaz|sq\.?\s*yd|sqyd|square\s+yards?|cars?|kamr[ae]y?|kamre|rooms?)\b",
    re.IGNORECASE,
)


def _norm_qty_noun(noun: str) -> str:
    n = re.sub(r"\s+", " ", noun.lower().strip())
    if n in ("bed", "beds", "bedroom", "bedrooms", "bed room", "bed rooms"):
        return "bedroom"
    if n in ("bath", "baths", "bathroom", "bathrooms", "bath room", "bath rooms"):
        return "bathroom"
    if n in ("washroom", "washrooms"):
        return "washroom"
    if n in ("kitchen", "kitchens"):
        return "kitchen"
    if n in ("storey", "storeys", "story", "stories", "floor", "floors", "manzil"):
        return "storey"
    if n in ("kamra", "kamre", "kamray", "room", "rooms"):
        return "room"
    if n in ("gaz", "sq yd", "sq. yd", "sqyd", "square yard", "square yards"):
        return "sq yd"
    if n in ("car", "cars"):
        return "car"
    return n


def _qty_noun_pairs(text: str) -> set:
    pairs = set()
    for m in _QTY_NOUN_RE.finditer(text or ""):
        pairs.add((m.group(1), _norm_qty_noun(m.group(2))))
    for m in re.finditer(r"\bphase\s*(\d+[a-z]?)\b", text or "", re.IGNORECASE):
        pairs.add((m.group(1).lower(), "phase"))
    return pairs


def _drops_facts(original: str, option_text: str) -> List[str]:
    """Return any quantity+noun pair or room/feature token present in original that is missing from option_text."""
    missing: List[str] = []
    orig_pairs = _qty_noun_pairs(original)
    opt_pairs = _qty_noun_pairs(option_text)
    for qty, noun in sorted(orig_pairs):
        if (qty, noun) not in opt_pairs:
            # Allow 20 marla <-> 1 kanal equivalence only if user said kanal
            missing.append(f"{qty} {noun}")
    orig_rooms = _found_tokens(original, _STRICT_ROOM_WORDS)
    orig_neg = _extract_negated_features(original)
    opt_low = (option_text or "").lower()
    for r in sorted(orig_rooms):
        if r in orig_neg:
            if r in ("car porch", "lawn", "basement") and f"no {r}" not in opt_low:
                missing.append(f"no {r}")
            continue
        if r == "bedroom":
            if not re.search(r"\bbed(?:room)?s?\b", opt_low):
                missing.append(r)
        elif r not in opt_low:
            missing.append(r)
    for unk in _extract_unknown_features(original, []):
        if unk.lower() not in opt_low:
            missing.append(unk)
    return missing


def _drops_rooms(original: str, rewrite: str) -> List[str]:
    """Rooms and counts the client wrote that a rewrite left out (the original is read in English first, so a
    translation of a Roman Urdu brief is not blamed for using other words)."""
    src, low = _normalize_roman_urdu(original), (rewrite or "").lower()
    lost = [f"{q} {n}" for q, n in sorted(_qty_noun_pairs(src) - _qty_noun_pairs(rewrite)) if n not in ("room", "phase")]
    neg = _extract_negated_features(src)
    for r in sorted(_found_tokens(src, _STRICT_ROOM_WORDS)):
        word = r.split()[-2] if r.endswith(" room") else r      # "dining room" may be written "dining"
        if r not in neg and not re.search(rf"\b{re.escape(word)}", low):
            lost.append(r)
    return lost


def _adds_facts_strict(original: str, rewrite: str) -> List[str]:
    added = list(_adds_facts(original, rewrite))
    orig_rooms = _found_tokens(original, _STRICT_ROOM_WORDS)
    new_rooms = _found_tokens(rewrite, _STRICT_ROOM_WORDS)
    # Allow "bedroom" if "master bedroom" was in original, and "kitchen" if "open kitchen" was in original
    if "master bedroom" in orig_rooms:
        orig_rooms.add("bedroom")
    if "open kitchen" in orig_rooms or "dirty kitchen" in orig_rooms:
        orig_rooms.add("kitchen")
    for r in sorted(new_rooms - orig_rooms):
        added.append(r)
    orig_floors = _found_tokens(original, _STRICT_FLOOR_WORDS)
    new_floors = _found_tokens(rewrite, _STRICT_FLOOR_WORDS)
    for f in sorted(new_floors - orig_floors):
        added.append(f)
    return added


def _call_ai_pool(full_prompt: str, api_key: Optional[str]) -> Optional[str]:
    """Call the configured AI key pool (with failover) and return rewritten prompt text, or None."""
    try:
        from google import genai
        from google.genai import types
        from generation import ai_provider

        ai_provider.install()
        key = (api_key or ai_provider.active_key() or "").strip()
        if not key:
            return None
        client = genai.Client(api_key=key)
        model_name = ai_provider.fast_model() or "gemini-2.5-flash"
        resp = client.models.generate_content(
            model=model_name,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        raw = str(getattr(resp, "text", "") or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        data = json.loads(raw) if raw.startswith("{") else {}
        text = str((data or {}).get("prompt") or "").strip()
        return text or None
    except Exception:
        return None


def _ai_rewrite_change(
    prompt: str,
    mode: str,
    api_key: Optional[str],
    ai_call: Optional[Callable[[str], str]] = None,
) -> Optional[str]:
    mode_label = "refinement" if mode == "refine" else "variation direction"
    full_prompt = _AI_REWRITE_CHANGE.format(mode_label=mode_label) + prompt
    try:
        if ai_call is not None:
            raw = ai_call(full_prompt)
        elif api_key:
            return _call_ai_pool(full_prompt, api_key)
        else:
            return None
        text = str(raw or "").strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
        if text.startswith("{"):
            data = json.loads(text)
            if isinstance(data, dict) and data.get("prompt"):
                return str(data["prompt"]).strip()
        return text if text else None
    except Exception:
        return None


def _refine_understood(text: str, mode: str) -> List[Dict[str, str]]:
    if not _has_design_signal(text, mode):
        return []
    norm = _normalize_roman_urdu(text)
    low = norm.lower()
    items: List[Dict[str, str]] = []
    rooms = sorted(_found_tokens(norm, _STRICT_ROOM_WORDS))
    if rooms:
        items.append({"topic": "rooms", "label": "Target spaces", "value": ", ".join(rooms)})
    floors_raw = sorted(_found_tokens(norm, _STRICT_FLOOR_WORDS))
    if floors_raw:
        floors_fmt = []
        for f in floors_raw:
            if f in ("ground", "first", "second", "upper", "lower") and re.search(rf"\b{f}\s+floor\b", low):
                floors_fmt.append(f"{f} floor")
            else:
                floors_fmt.append(f)
        items.append({"topic": "floors", "label": "Floor scope", "value": ", ".join(floors_fmt)})
    dims = []
    seen_dims = set()
    for m in re.finditer(r"\b(\d+(?:\.\d+)?)\s*['\"]?\s*(?:by|[x×\*])\s*(\d+(?:\.\d+)?)\s*['\"]?(?:\s*(?:ft|feet))?\b", low):
        val = f"{m.group(1)} x {m.group(2)} ft"
        if val not in seen_dims:
            seen_dims.add(val)
            dims.append(val)
    rem_low = re.sub(r"\b\d+(?:\.\d+)?\s*['\"]?\s*(?:by|[x×\*])\s*\d+(?:\.\d+)?\s*['\"]?(?:\s*(?:ft|feet))?\b", " ", low)
    for m in re.finditer(r"[+-]?\d+(?:\.\d+)?\s*(?:ft|feet|'|\"|marla|kanal|%)\b", rem_low):
        val = re.sub(r"\s+", " ", m.group(0)).strip()
        if val not in seen_dims:
            seen_dims.add(val)
            dims.append(val)
    if dims:
        items.append({"topic": "dimensions", "label": "Measurements", "value": ", ".join(dims[:4])})
    actions = [
        a for a in ("bigger", "larger", "smaller", "wider", "longer", "swap", "move", "shift",
                    "add", "remove", "merge", "split", "open", "close", "mirror", "rotate", "resize")
        if re.search(rf"\b{a}\b", low)
    ]
    if actions:
        items.append({"topic": "action", "label": "Requested change", "value": ", ".join(actions)})
    return items


def _format_new_from_understood(prompt: str, reading: Dict[str, Any], shown: Dict[str, str]) -> List[Tuple[str, str]]:
    plot = reading.get("plot") or {}
    plot_str = None
    if shown.get("plot"):
        if re.search(r"\b(\d+(?:\.\d+)?)\s*(?:gaz|sq\.?\s*yd|sqyd|square\s+yards?)\b", prompt, re.IGNORECASE) and not re.search(
            r"\b(?:marla|kanal)\b", prompt, re.IGNORECASE
        ):
            plot_str = shown["plot"]
        elif plot.get("kanal") and plot.get("width_ft") and plot.get("length_ft"):
            plot_str = f"{plot['kanal']:g} kanal ({plot['width_ft']:g}x{plot['length_ft']:g} ft)"
        elif plot.get("marla") and plot.get("width_ft") and plot.get("length_ft"):
            if plot["marla"] >= 20 and re.search(r"\bkanal\b", prompt, re.IGNORECASE):
                plot_str = f"{plot['marla'] / 20:g} kanal ({plot['width_ft']:g}x{plot['length_ft']:g} ft)"
            else:
                plot_str = f"{plot['marla']:g} marla ({plot['width_ft']:g}x{plot['length_ft']:g} ft)"
        else:
            plot_str = shown["plot"].replace(" × ", "x").replace("×", "x")

    loc_str = None
    if shown.get("location"):
        m_loc = re.match(r"^([A-Za-z0-9\s/-]+)\s*\(([^)]+)\)$", shown["location"].strip())
        if m_loc:
            loc_str = f"{m_loc.group(2).strip()} ({m_loc.group(1).strip()})"
        else:
            loc_str = shown["location"]

    kitchen_val = shown.get("kitchen")
    if kitchen_val and re.search(r"\b(?:open\s+kitchen|kitchen\s+open)\b", prompt, re.IGNORECASE):
        kitchen_val = "open kitchen" + (" + dirty kitchen" if "dirty" in kitchen_val else "")

    parts: List[str] = []
    bedrooms_str = shown.get("bedrooms")
    if not bedrooms_str:
        per_floor = [fb for c in _clauses(prompt) for fb in _floor_beds(c)]
        if per_floor:
            total = sum(n for n, _f in per_floor)
            split = ", ".join(f"{n} on {f} floor" for n, f in per_floor)
            bedrooms_str = f"{total} bedrooms: {split}"
    for val in (shown.get("storeys"), bedrooms_str, shown.get("bathrooms")):
        if val:
            parts.append(val)
    if kitchen_val:
        parts.append(kitchen_val)
    for k in ("living", "parking", "outdoor", "extra", "style", "facing"):
        if shown.get(k):
            parts.append(shown[k])

    if plot_str:
        article = "An" if re.match(r"^(?:8|11|18|8\d|[aeiou])\b", plot_str, re.IGNORECASE) else "A"
        lead = f"{article} {plot_str} house"
    else:
        lead = "A house"
    if loc_str:
        lead += f" in {loc_str}"
    plain = lead + (", " + ", ".join(parts) if parts else "") + "."

    lines = []
    if plot_str:
        lines.append(f"Plot: {plot_str}")
    if loc_str:
        lines.append(f"Location: {loc_str}")
    if shown.get("storeys"):
        lines.append(f"Storeys: {shown['storeys']}")
    room_bits = [x for x in (bedrooms_str, shown.get("bathrooms"), kitchen_val, shown.get("living"), shown.get("extra")) if x]
    if room_bits:
        lines.append(f"Rooms: {', '.join(room_bits)}")
    if shown.get("parking"):
        lines.append(f"Parking: {shown['parking']}")
    if shown.get("outdoor"):
        lines.append(f"Outdoor: {shown['outdoor']}")
    if shown.get("style"):
        lines.append(f"Style: {shown['style']}")
    structured_lines = "\n".join(lines)

    concise_bits = [x for x in (plot_str, loc_str, *parts) if x]
    concise = ", ".join(concise_bits) + "." if concise_bits else ""

    out: List[Tuple[str, str]] = [("Plain English brief", plain)]
    if structured_lines and "\n" in structured_lines:
        out.append(("Structured brief", structured_lines))
    if concise:
        out.append(("Concise CAD brief", concise))
    return out


def _build_mode_options(
    original: str,
    mode: str,
    ai_candidate: Optional[str],
    understood_pairs: Optional[List[Tuple[str, str]]] = None,
    clean_text: Optional[str] = None,
) -> List[Dict[str, str]]:
    raw_opts: List[Tuple[str, str]] = []

    if ai_candidate and _has_design_signal(ai_candidate, mode) and not _adds_facts_strict(original, ai_candidate) \
            and not _drops_rooms(original, ai_candidate):
        if mode != "variation" or not _has_plot_or_storey_change(ai_candidate):
            raw_opts.append(("AI-polished", ai_candidate.strip()))

    if mode == "new":
        for label, text in (understood_pairs or []):
            if not _drops_facts(original, text):
                raw_opts.append((label, text))
    elif mode == "refine":
        norm = _normalize_roman_urdu(clean_text if clean_text is not None else original)
        norm_cap = norm[0].upper() + norm[1:] if norm else ""
        if norm_cap and not _adds_facts_strict(original, norm_cap):
            raw_opts.append(("Clear instruction", norm_cap.rstrip(".") + "."))
        parts = [p.strip().rstrip(".") for p in re.split(r"\s*(?:,|;|\n|\band\b)\s*", norm, flags=re.IGNORECASE) if p.strip()]
        if parts:
            semi = "; ".join(p[0].upper() + p[1:] for p in parts) + "."
            if not _adds_facts_strict(original, semi):
                raw_opts.append(("Step-by-step edit", semi))
            direct = "Please " + ", ".join(p[0].lower() + p[1:] for p in parts) + "."
            if not _adds_facts_strict(original, direct):
                raw_opts.append(("Direct request", direct))
    else:  # variation
        norm = _normalize_roman_urdu(clean_text if clean_text is not None else original)
        norm_cap = norm[0].upper() + norm[1:] if norm else ""
        if (
            norm_cap
            and not _has_plot_or_storey_change(norm_cap)
            and not _has_room_count_change(norm_cap)
            and not _adds_facts_strict(original, norm_cap)
        ):
            raw_opts.append(("Variation direction", norm_cap.rstrip(".") + "."))
            alt_form = "Explore an alternative layout focusing on: " + norm.rstrip(".") + "."
            if (
                not _has_plot_or_storey_change(alt_form)
                and not _has_room_count_change(alt_form)
                and not _adds_facts_strict(original, alt_form)
            ):
                raw_opts.append(("Focused alternative", alt_form))

    orig_cmp = _norm_cmp(original)
    seen_cmp = {orig_cmp}
    options: List[Dict[str, str]] = []
    for label, text in raw_opts:
        key = _norm_cmp(text)
        if not text.strip() or not key or key in seen_cmp:
            continue
        seen_cmp.add(key)
        options.append({"label": label, "text": text.strip()})
        if len(options) >= 3:
            break
    return options


def _ai_rewrite(prompt: str, api_key: Optional[str], call: Optional[Callable[[str], str]] = None) -> Optional[str]:
    try:
        if call is None:
            return _call_ai_pool(_AI_REWRITE + prompt, api_key)
        data = json.loads(call(_AI_REWRITE + prompt))
        text = str((data or {}).get("prompt") or "").strip()
        return text or None
    except Exception:
        return None


def _adds_facts(original: str, rewrite: str) -> List[str]:
    """Numbers or places in the rewrite that the user did not write -> the rewrite is rejected."""
    added = []
    orig_nums = set(_numbers(original))
    for n in set(_numbers(rewrite)):
        if n not in orig_nums and not any(abs(n - o) < 1e-6 for o in orig_nums):
            added.append(f"number {n:g}")
    places = r"\b(cda|lda|rda|dha|bahria|sbca|islamabad|lahore|rawalpindi|karachi|peshawar|multan|faisalabad)\b"
    for p in set(re.findall(places, rewrite.lower())) - set(re.findall(places, original.lower())):
        added.append(p)
    return added


def improve_prompt(prompt: str, api_key: Optional[str] = None,
                   read: Optional[Callable[[str], Dict[str, Any]]] = None,
                   ai_call: Optional[Callable[[str], str]] = None,
                   mode: str = "new",
                   brief: Optional[str] = None) -> Dict[str, Any]:
    prompt = (prompt or "").strip()
    mode = (mode or "new").strip().lower()
    if mode not in ("new", "refine", "variation"):
        mode = "new"
    if len(prompt) < 5:
        return {"success": False, "error": "Write a few words about the house first."}

    if mode in ("refine", "variation"):
        if not _has_design_signal(prompt, mode):
            return {
                "success": True,
                "original": prompt,
                "mode": mode,
                "understood": [],
                "options": [],
                "warnings": [_NON_DESIGN_WARNING],
                "clauses": [],
                "summary": _NON_DESIGN_WARNING,
                "questions": [],
                "assumptions": [],
                "conflicts": [],
                "suggested_prompt": None,
                "suggested_source": "unchanged",
                "understood_before": 0,
                "understood_after": 0,
                "ai_rewrite_rejected": None,
                "read_by": "rule",
                "note": "Describe a room, dimension, or layout change in the house.",
            }

        understood_items = _refine_understood(prompt, mode)
        warnings: List[str] = []
        clean_text = prompt
        if mode == "variation":
            if _has_plot_or_storey_change(clean_text):
                warnings.append("Variations keep the same plot size and number of storeys.")
                clean_text = _strip_plot_storey_changes(clean_text)
            if _has_room_count_change(clean_text):
                warnings.append("Variations keep the same rooms. To add or remove rooms, use Refine design.")
                clean_text = _strip_room_count_changes(clean_text)
            if not clean_text or not _has_design_signal(clean_text, "variation"):
                if any("storeys" in w.lower() for w in warnings):
                    warnings.append("To change plot size or storeys, start a New Design.")
                return {
                    "success": True,
                    "original": prompt,
                    "mode": mode,
                    "understood": understood_items,
                    "options": [],
                    "warnings": warnings,
                    "clauses": [],
                    "summary": "Variations keep the same plot size, storeys, and room list.",
                    "questions": [],
                    "assumptions": [],
                    "conflicts": [],
                    "suggested_prompt": None,
                    "suggested_source": "unchanged",
                    "understood_before": len(understood_items),
                    "understood_after": len(understood_items),
                    "ai_rewrite_rejected": None,
                    "read_by": "rule",
                    "note": "To change plot size, storeys, or room list, use Refine or start a New Design.",
                }

        rejected = None
        ai_valid = None
        ai = _ai_rewrite_change(clean_text, mode, api_key, ai_call) if (api_key or ai_call) else None
        if ai:
            added = _adds_facts_strict(prompt, ai)
            if added:
                rejected = "The AI rewrite added things you did not write (" + ", ".join(added[:5]) + "), so it was not used."
                warnings.append(rejected)
            elif mode == "variation" and (_has_plot_or_storey_change(ai) or _has_room_count_change(ai)):
                rejected = "The AI rewrite included plot size, storey, or room-list changes, so it was not used."
                warnings.append(rejected)
            elif not _has_design_signal(ai, mode):
                rejected = "The AI rewrite did not describe a design change, so it was not used."
                warnings.append(rejected)
            else:
                ai_valid = ai

        options = _build_mode_options(prompt, mode, ai_valid, clean_text=clean_text)
        if not ai_valid and _LEFTOVER_ROMAN_URDU_RE.search(_normalize_roman_urdu(clean_text)):
            options = []
            warnings.append("Couldn't rewrite this clearly; your request will be used as written.")
        elif not options and not warnings:
            warnings.append("Couldn't rewrite this clearly; your request will be used as written.")
        suggested = options[0]["text"] if options else None
        return {
            "success": True,
            "original": prompt,
            "mode": mode,
            "understood": understood_items,
            "options": options,
            "warnings": warnings,
            "clauses": [],
            "summary": "Review what we understood and pick an option below." if options else "Your instruction is already concise.",
            "questions": [],
            "assumptions": [],
            "conflicts": [],
            "suggested_prompt": suggested,
            "suggested_source": "ai_rewrite_checked" if ai_valid else "your_words_grouped",
            "understood_before": len(understood_items),
            "understood_after": len(understood_items),
            "ai_rewrite_rejected": rejected,
            "read_by": "ai" if ai_valid else "rule",
            "note": "Choose an option to fill your box. Nothing is changed or submitted automatically.",
        }

    if not _has_design_signal(prompt, "new"):
        return {
            "success": True, "original": prompt, "mode": "new",
            "understood": [], "options": [], "warnings": [_NON_DESIGN_WARNING],
            "clauses": [], "summary": _NON_DESIGN_WARNING,
            "questions": [], "assumptions": [], "conflicts": [],
            "suggested_prompt": None, "suggested_source": "unchanged",
            "understood_before": 0, "understood_after": 0, "ai_rewrite_rejected": None,
            "read_by": "rule",
            "note": "Describe your plot size, city, storeys, and rooms.",
        }

    if read is None:
        from generation.gemini_cad_engine import read_brief

        def read(p):
            return read_brief(p, api_key)
    reading = read(prompt)
    understood = _understood_map(reading, prompt)
    clauses = [_clause_status(c, understood, reading) for c in _clauses(prompt)]
    mentioned = {t for c in clauses for t in c["topics"]}
    questions = [{"topic": k, "label": LABEL[k], "question": q} for k, q in QUESTIONS.items()
                 if not understood.get(k) and (k not in mentioned or k in ("plot", "location"))]
    assumed = []
    if not understood.get("location"):
        assumed.append("No city or authority was given, so LDA Lahore building rules would be used.")
    for n in reading.get("not_stated") or []:
        assumed.append(n)

    shown = {
        k: v for k, v in understood.items()
        if v and (k in mentioned or k in ("plot", "storeys", "location", "facing", "bedrooms", "bathrooms", "kitchen", "living", "parking", "outdoor", "extra", "style"))
    }
    conflicts = reading.get("conflicts") or []
    warnings: List[str] = []
    for c_msg in conflicts:
        c_str = str(c_msg)
        m_req_sf = re.search(
            r"(?:requires\s+(\d+(?:\.\d+)?)\s*sq\s*ft|(\d+(?:\.\d+)?)\s*sq\s*ft\s+required)",
            c_str,
            re.IGNORECASE,
        )
        m_max_sf = re.search(
            r"(?:(?:max(?:imum)?(?:\s+statutory)?\s+ground\s+coverage\s+of|max\s+coverage:|allow(?:s|able)?)\s*(\d+(?:\.\d+)?)\s*sq\s*ft|(\d+(?:\.\d+)?)\s*sq\s*ft\s+allow(?:s|able))",
            c_str,
            re.IGNORECASE,
        )
        if m_req_sf and m_max_sf:
            needed_sf = str(round(float(m_req_sf.group(1) or m_req_sf.group(2))))
            allowed_sf = str(round(float(m_max_sf.group(1) or m_max_sf.group(2))))
            auth_name = (shown.get("location") or "the authority").split("(")[0].strip()
            plot_label = shown.get("plot") or "this"
            m_m = re.search(r"\((\d+(?:\.\d+)?\s*marla)\)", plot_label, re.IGNORECASE)
            if m_m:
                plot_label = m_m.group(1)
            warnings.append(
                f"Your rooms need about {needed_sf} sq ft on the ground floor, but {auth_name} allows about "
                f"{allowed_sf} sq ft on a {plot_label} plot. Consider fewer or smaller ground-floor rooms."
            )
        else:
            warnings.append(c_str)
    amb = _ambiguous_authority(prompt)
    if amb:
        auth_label = "DHA" if "dha" in amb.lower() else "Bahria Town"
        warnings.append(f"Which city is this {auth_label} in?")
    else:
        m_unv_city = re.search(r"\b(karachi|peshawar|quetta)\b", prompt, re.IGNORECASE)
        if m_unv_city:
            city_name = m_unv_city.group(1).title()
            warnings.append(f"Bylaws for {city_name} aren't in ArchiCraft yet; the design will use general rules.")

    core_keys = ("plot", "location", "storeys", "bedrooms")
    core_count = sum(1 for k in core_keys if shown.get(k))
    if not shown or (core_count < 2 and len(shown) < 2):
        missing_q = {
            "plot": "plot size (what size plot?)",
            "location": "city or authority (which city?)",
            "storeys": "storeys (how many storeys?)",
            "bedrooms": "bedrooms (how many bedrooms?)",
        }
        missing = [missing_q[k] for k in core_keys if not shown.get(k)]
        warnings.append("Your brief needs more detail. Missing: " + "; ".join(missing) + ".")
        return {
            "success": True, "original": prompt, "mode": "new",
            "understood": [{"topic": k, "label": LABEL[k], "value": v} for k, v in shown.items()],
            "options": [],
            "warnings": warnings,
            "clauses": clauses,
            "summary": "Add a bit more detail (plot size, city, storeys, bedrooms) so we can structure your brief.",
            "questions": questions, "assumptions": assumed, "conflicts": conflicts,
            "suggested_prompt": None, "suggested_source": "unchanged",
            "understood_before": 0, "understood_after": 0, "ai_rewrite_rejected": None,
            "read_by": reading.get("read_by"),
            "note": "Answer the missing items above without guessing.",
        }

    understood_pairs = _format_new_from_understood(prompt, reading, shown)
    candidate = understood_pairs[0][1] if understood_pairs else _structured(prompt)
    source, rejected = "your_words_grouped", None
    ai_valid = None
    ai = _ai_rewrite(prompt, api_key, ai_call) if (api_key or ai_call) else None
    if ai:
        added = _adds_facts_strict(prompt, ai)
        if added:
            rejected = "The AI rewrite added things you did not write (" + ", ".join(added[:5]) + "), so it was not used."
            warnings.append(rejected)
        elif not _has_design_signal(ai, "new"):
            rejected = "The AI rewrite did not describe a house brief, so it was not used."
            warnings.append(rejected)
        else:
            candidate, source, ai_valid = ai, "ai_rewrite_checked", ai

    def score(r, p):
        m = _understood_map(r, p)
        return sum(1 for k, v in m.items() if v and (k in mentioned or k in ("plot", "storeys", "location")))
    before = score(reading, prompt)
    after_reading = read(candidate) if candidate and _norm_cmp(candidate) != _norm_cmp(prompt) else reading
    after = score(after_reading, candidate)

    options = _build_mode_options(prompt, "new", ai_valid, understood_pairs=understood_pairs)
    if not options and not any("couldn't rewrite" in w.lower() or "missing:" in w.lower() for w in warnings):
        warnings.append("Couldn't rewrite this without changing your details. Your brief is already clear.")
    n_bad = sum(1 for c in clauses if c["status"] in ("not_understood", "partly"))
    return {
        "success": True, "original": prompt, "mode": "new",
        "understood": [{"topic": k, "label": LABEL[k], "value": v} for k, v in shown.items()],
        "options": options,
        "warnings": warnings,
        "clauses": clauses,
        "summary": ("Everything you wrote was understood." if not n_bad else
                    f"{n_bad} part(s) of your brief were not fully understood. Reword them or answer the questions below."),
        "questions": questions, "assumptions": assumed, "conflicts": conflicts,
        "suggested_prompt": (options[0]["text"] if options else None) or (candidate if _norm_cmp(candidate) != _norm_cmp(prompt) else None),
        "suggested_source": source,
        "understood_before": before, "understood_after": after, "ai_rewrite_rejected": rejected,
        "read_by": reading.get("read_by"),
        "note": "The suggestion only uses what you wrote. Review it before using it; nothing is changed automatically.",
    }


# ---------------------------------------------------------------------------------------------- plot image
PLOT_IMAGE_PROMPT = """You read Pakistani residential plot documents and photos: allotment letters, society site plans,
possession letters, hand sketches and photos of a plot with marked boundaries.
Return ONLY JSON:
{"document_type": "allotment_letter|site_plan|sketch|photo|other",
 "width_ft": number|null, "length_ft": number|null,
 "sides_ft": [numbers]|null,            // for irregular plots, the side lengths in order
 "shape": "rectangle|irregular|unknown",
 "area_text": "e.g. 10 Marla / 1 Kanal / 272 sq yd"|null,
 "facing": "north|south|east|west|null", "corner": true|false|null,
 "road_sides": ["front","side"]|null, "road_width_ft": number|null,
 "society": "e.g. DHA Phase 6 / Bahria Town / G-13"|null, "city": string|null,
 "plot_number": string|null,
 "evidence": [{"field": "width_ft", "text": "exact text or label you read it from"}],
 "confidence": "high|medium|low",
 "notes": "anything unclear"}
Use null when the image does not show a value. Do not guess. Convert metres to feet (1 m = 3.2808 ft) and say so in notes."""

MIME_OK = ("image/jpeg", "image/png", "image/webp", "application/pdf")


def _magic_ok(data: bytes, mime: str) -> bool:
    return {"image/jpeg": data[:3] == b"\xff\xd8\xff", "image/png": data[:8] == b"\x89PNG\r\n\x1a\n",
            "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP", "application/pdf": data[:4] == b"%PDF"}.get(mime, False)


def _vision_call(data: bytes, mime: str, api_key: Optional[str]) -> Dict[str, Any]:
    import os
    from google import genai
    from google.genai import types
    from generation.gemini_config import get_requirement_models
    from generation.ai_provider import active_key
    key = api_key or active_key()
    if not key:
        raise RuntimeError("no_key")
    client = genai.Client(api_key=key, http_options=types.HttpOptions(api_version="v1beta", timeout=60000))
    last = None
    for model in get_requirement_models():
        try:
            resp = client.models.generate_content(
                model=model, contents=[types.Part.from_bytes(data=data, mime_type=mime), PLOT_IMAGE_PROMPT],
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.0))
            return json.loads(resp.text)
        except Exception as e:
            last = e
    raise RuntimeError(str(last) if last else "no model")


def read_plot_image(data_base64: str, mime: str, api_key: Optional[str] = None,
                    vision: Optional[Callable[[bytes, str], Dict[str, Any]]] = None) -> Dict[str, Any]:
    if mime not in MIME_OK:
        return {"success": False, "status": 422, "error": "Upload a JPG, PNG, WEBP image or a PDF."}
    try:
        data = base64.b64decode(data_base64 or "", validate=True)
    except Exception:
        return {"success": False, "status": 422, "error": "The file could not be read."}
    if not data:
        return {"success": False, "status": 422, "error": "The file is empty. Choose another picture."}
    if len(data) > 6 * 1024 * 1024:
        return {"success": False, "status": 422, "error": "The file must be under 6 MB."}
    if not _magic_ok(data, mime):
        return {"success": False, "status": 422, "error": "The file content does not match its type."}
    try:
        raw = (vision or (lambda d, m: _vision_call(d, m, api_key)))(data, mime)
    except Exception as e:
        offline = "no_key" in str(e) or "offline" in str(e).lower()
        # 424, not 503: answers of 500 and more are replaced by "Something went wrong on our side", and this sentence helps
        return {"success": False, "status": 424,
                "error": ("Reading plot images needs the AI service, which is not available right now. "
                          "Please type the plot size (e.g. 35x65) and facing instead.") if offline else
                         "The image could not be read. Try a clearer photo, or type the plot size instead."}

    def num(v, lo, hi):
        try:
            x = float(v)
            return round(x, 1) if lo <= x <= hi else None
        except (TypeError, ValueError):
            return None
    w, l = num(raw.get("width_ft"), 8, 400), num(raw.get("length_ft"), 8, 800)
    if w and l and w > l:
        w, l = l, w                                   # width = road frontage is usually the shorter side
    shape = raw.get("shape") if raw.get("shape") in ("rectangle", "irregular", "unknown") else "unknown"
    facing = raw.get("facing") if raw.get("facing") in ("north", "south", "east", "west") else None
    society = str(raw.get("society") or "").strip()[:80] or None
    city = str(raw.get("city") or "").strip()[:40] or None
    conf = raw.get("confidence") if raw.get("confidence") in ("high", "medium", "low") else "low"
    parts = []
    if w and l:
        parts.append(f"Plot {w:g}x{l:g} ft")
    if raw.get("area_text"):
        parts.append(str(raw["area_text"])[:40])
    if society or city:
        parts.append(" ".join(x for x in (society, city) if x))
    if facing:
        parts.append(f"{facing} facing")
    if raw.get("corner") is True:
        parts.append("corner plot")
    warnings = []
    if shape == "irregular":
        warnings.append("The plot looks irregular. The designer works with rectangular plots for now, so the "
                        "largest rectangle inside your plot would be used. Check the sizes with your architect.")
    if conf == "low" or not (w and l):
        warnings.append("Some values could not be read clearly. Please check and correct them.")
    return {"success": True, "document_type": raw.get("document_type"), "width_ft": w, "length_ft": l,
            "sides_ft": raw.get("sides_ft") if isinstance(raw.get("sides_ft"), list) else None, "shape": shape,
            "area_text": raw.get("area_text"), "facing": facing, "corner": raw.get("corner"),
            "road_sides": raw.get("road_sides"), "road_width_ft": num(raw.get("road_width_ft"), 5, 300),
            "society": society, "city": city, "plot_number": raw.get("plot_number"),
            "evidence": [e for e in (raw.get("evidence") or []) if isinstance(e, dict)][:20],
            "confidence": conf, "notes": str(raw.get("notes") or "")[:500],
            "brief_sentence": (", ".join(parts) + " (from my plot image).") if parts else None,
            "warnings": warnings, "stored": False,
            "next_step": "Check these values, then add the sentence to your brief. Nothing is used until you confirm."}
