"""
generation/brief_sense.py - what in a brief cannot or must not be followed, said in plain words before the design starts.

The solver never builds an illegal or impossible house, but it used to do so silently: "50 storey hospital on 5 marla" gave
an ordinary house, "no windows" gave windows, and nobody was told. This module only reads words. It knows no by-law values:
limits stay in the rule table and the validator.

  refusal(brief)  one sentence when the request is not something this system designs at all, else None
  notes(brief)    sentences about wishes that were read but not followed, with what is done instead
"""
from __future__ import annotations

import re
from typing import List, Optional

_OTHER = (r"hospital|clinic|airport|stadium|factory|mill|warehouse|petrol\s*(?:pump|station)|mosque|masjid|church|temple|hotel|"
          r"university|prison|jail|power\s*plant|bridge|dam|cinema|shopping\s*mall|tower\s*block")
_HOUSE = r"\b(?:house|home|ghar|makan|villa|bungalow|portion|flat|apartment|residence|plaza|school|restaurant|shops?)\b"
_NEAR = r"(?:near|next\s*to|beside|opposite|behind|facing|close\s*to|infront\s*of|in\s*front\s*of|walk(?:ing)?\s*(?:to|from)|for\s*the|works?\s*(?:at|in)|job\s*(?:at|in))\s+(?:a|an|the|my|our)?\s*(?:\w+\s+){0,2}"
_NUM = {"no": 0, "zero": 0, "one": 1, "single": 1, "two": 2, "double": 2, "three": 3, "triple": 3, "four": 4, "five": 5, "six": 6}


def _t(brief: str) -> str:
    return re.sub(r"\s+", " ", str(brief or "").lower())


def storeys_named(brief: str) -> List[int]:
    """Every number of storeys the brief gives, in order, without repeats ("single storey ... 3 storey" -> [1, 3])."""
    out: List[int] = []
    for m in re.finditer(r"\b(\d{1,3}|single|double|triple|one|two|three|four|five|six)[\s-]*(?:storeys?|stor(?:y|ies)|manzil[ae]?|floors?\s+house)\b", _t(brief)):
        n = int(m.group(1)) if m.group(1).isdigit() else _NUM[m.group(1)]
        if n not in out:
            out.append(n)
    return out


def refusal(brief: str) -> Optional[str]:
    t = _t(brief)
    m = re.search(r"\b(" + _OTHER + r")s?\b", re.sub(_NEAR + r"(?:" + _OTHER + r")s?\b", " ", t))
    if m and not re.search(_HOUSE, re.sub(r"\bprayer\s*room\b", " ", t)):
        return (f"ArchiCraft designs houses, plazas, schools and restaurants. It cannot design a {m.group(1)}. "
                "Describe a house with its plot size and rooms to go on.")
    n = [x for x in storeys_named(brief) if x > 20]
    if n:
        return f"{n[0]} storeys is not a house. Write how many storeys you need, for example 2 or 3."
    if re.search(r"(?<![\w.])(?:-|minus\s*)\d+(?:\.\d+)?\s*(?:ft|feet|')?\s*(?:x|by|\*)\s*-?\s*\d", t):
        return "A plot side cannot be a minus number. Please write the plot size again, for example 25 x 45 ft."
    d = re.search(r"(?<![\d.])(\d{1,6}(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|by|\*)\s*(\d{1,6}(?:\.\d+)?)\s*(?:ft|feet|'|plot|house)", t)
    if d and not re.search(r"\d\s*(?:marla|kanal)\b", t):
        a, b = float(d.group(1)), float(d.group(2))
        around = t[max(0, d.start() - 24):d.start()]
        room = re.search(r"(?:kitchen|bed ?room|room|lounge|porch|bath|store|lawn|hall|dining|drawing)\W*(?:of|size|is|=|:)?\W*$", around)
        if not room and max(a, b) > 999:
            return (f"A plot of {d.group(1)} x {d.group(2)} ft is not a house plot. This system designs plots up to 999 ft a side. "
                    "Please check the plot size.")
        if not room and max(a, b) < 15:
            return (f"A plot of {d.group(1)} x {d.group(2)} ft is too small for a house. Each side must be at least 15 ft "
                    "(engineering default, unverified). Please check the plot size.")
    return None


def notes(brief: str) -> List[str]:
    t, out = _t(brief), []
    st = storeys_named(brief)
    if len(st) > 1:
        out.append(f"Your brief gives two numbers of storeys ({st[0]} and {st[1]}). The first one is used: {st[0]}. Change the brief if you meant {st[1]}.")
    if re.search(r"\b(?:no|zero|without(?:\s+any)?|ignore(?:\s+the)?|0)\s*(?:ft\s*)?(?:set ?backs?|open\s*space|rules?|by-?laws?)\b|"
                 r"\bcover\s+(?:the\s+)?(?:whole|full|entire|100\s*%(?:\s*of)?)\s*(?:the\s*)?plot\b|\bbuild\s+on\s+(?:the\s+)?(?:whole|full|entire)\s+plot\b", t):
        out.append("You asked to leave no open space. The open spaces that your society asks for are kept, because a plan without them cannot be approved.")
    if re.search(r"\b(?:no|without(?:\s+any)?|zero)\s+(?:doors?\s*(?:and|or|,)\s*(?:no\s*)?)?windows?\b|\bwindow\s?less\b", t):
        out.append("You asked for no windows. Every room keeps its windows or ventilator, because light and air are required by the rules.")
    if re.search(r"\b(?:no|without(?:\s+any)?|zero)\s+(?:windows?\s*(?:and|or|,)\s*(?:no\s*)?)?doors?\b", t):
        out.append("You asked for no doors. Doors are drawn, because every room must be reached.")
    if re.search(r"\b(?:no|without(?:\s+a)?|zero)\s+kitchen\b", t):
        out.append("You asked for no kitchen. A house plan keeps one kitchen; you can use that room for something else.")
    if re.search(r"\b(?:0|zero|no)\s+bed\s?rooms?\b", t):
        out.append("You asked for no bedroom. A house needs at least one, so the number that suits your plot is used. Write the number you want to change it.")
    if re.search(r"\b(?:no|without(?:\s+any)?|zero)\s+(?:bath\s?rooms?|toilets?|wash\s?rooms?)\b", t):
        out.append("You asked for no bathroom. Every bedroom floor keeps a bathroom.")
    if re.search(r"\b(?:no|without(?:\s+any)?)\s+stairs?(?:case)?\b", t) and max(st or [2]) > 1:
        out.append("You asked for no stair. A house with more than one storey keeps its stair.")
    for m in re.finditer(r"\b(kitchen|bed\s?room|drawing\s*room|tv\s*lounge|lounge|dining\s*room|store|study)\s*(?:of|size|is|=|:)?\s*(\d{1,3})\s*(?:ft|feet|')?\s*(?:x|by|\*)\s*(\d{1,3})\b", t):
        a, b = int(m.group(2)), int(m.group(3))
        if max(a, b) >= 35 or a * b >= 900:
            out.append(f"A {m.group(1)} of {a} x {b} ft is larger than this plan can give. The largest size that fits beside the other rooms is used.")
    return out


# ------------------------------------------------------------------------------------------- messages of the Refine box
_ROOM = (r"(?:main\s+|master\s+|dirty\s+|guest\s+)?(?:kitchen|bed\s?room(?:\s*\d+)?|bath(?:\s?room)?(?:\s*\d+)?|drawing\s*room|dining(?:\s*room)?|"
         r"(?:tv\s*|upper\s*)?lounge|store|study|laundry|servant\s*quarter|car\s*porch|porch|garage|balcony|terrace|dressing)")


def plain_change(message: str) -> str:
    """One way of saying it: "kitchen 1 ft longer", "wider TV lounge" and "kitchen bara karo" all become the sentence the
    layout editor reads ("make the kitchen bigger by 1 ft"). Anything else comes back unchanged."""
    raw = str(message or "")
    t = _t(re.sub(r"<[^>]{0,200}>", " ", raw)).strip(" .!")
    if re.search(r"\b(?:add|need|want|make)\b[^.,;]{0,12}\b(?:guest|mother|parents?)('s)?\s*(?:bed\s?)?room\b|\bbed\s?room\b[^.,;]{0,20}\bfor\s+(?:my|the|our)\s+(?:mother|father|parents?|guests?)", t):
        return "add one more bedroom"
    pray = re.search(r"\b(prayer room|gym|study|store|laundry)\b[^.,;]{0,12}\b(?:bana|banao|bnao|chahiye|chahie|lagao)\b", t)
    if pray:
        return f"add a {pray.group(1)}"
    room = re.search(r"\b" + _ROOM + r"\b", t)
    if not room:
        return raw
    r = room.group(0)
    big = r"longer|wider|deeper|broader|bigger|larger|bar[aie]|bad[aie]|bar[h]?h?a\s*(?:do|dein|den)|zyada"
    small = r"shorter|narrower|smaller|chot[aie]|chh?ot[aie]|kam"
    if re.search(r"\b(?:hata|hatta|nikal|khatam)\s*(?:do|dein|den|kar\s*do|karo)\b", t):
        return f"remove the {r}"
    b, s = re.search(r"\b(?:" + big + r")\b", t), re.search(r"\b(?:" + small + r")\b", t)
    if (b or s) and not (b and s) and len(re.findall(r"\b" + _ROOM + r"\b", t)) == 1:
        ft = re.search(r"(\d+(?:\.\d+)?)\s*(?:ft|feet|foot|')(?!\s*(?:x|by|\*))", t)
        to = re.search(r"\d+(?:\.\d+)?\s*(?:ft|')?\s*(?:x|by|\*)\s*\d+(?:\.\d+)?", t)
        return f"make the {r} {'bigger' if b else 'smaller'}" + (f" to {to.group(0)}" if to else f" by {ft.group(1)} ft" if ft else "")
    if re.search(r"\b(?:bana|bnao|banao|add|lagao|chahiye|chahie)\b", t) and not re.search(r"\b(?:add|need|want)\s", t):
        return f"add a {r}"
    return raw


def change_refusal(message: str) -> Optional[str]:
    """A change no house plan can take, answered in words; the design stays as it is."""
    t = _t(re.sub(r"<[^>]{0,200}>", " ", str(message or "")))
    rem = r"\b(?:delete|remove|drop|eliminate|cut|ignore|without|no)\b"
    if re.search(rem + r"[^.,;]{0,20}\b(?:set ?backs?|open\s*spaces?|by-?laws?|rules?)\b|\bfull\s+plot\b|\bwhole\s+plot\b", t):
        return "The open spaces and rules of your society stay in the plan, because a plan without them cannot be approved. Nothing was changed."
    if re.search(rem + r"\s+(?:the\s+|all\s+(?:the\s+)?|every\s+)?stairs?(?:case)?\b", t):
        return "The stair cannot be removed: it is the only way to the upper floor. You can ask for a round or a U-shaped stair instead. Nothing was changed."
    m = re.search(rem + r"\s+(?:all\s+|every\s+|all\s+the\s+)(walls?|doors?|windows?|bath\s?rooms?|bed\s?rooms?|rooms?|toilets?)\b", t)
    if m:
        return f"All {m.group(1).rstrip('s')}s cannot be removed from a house. Name the one you mean, for example \"remove the store\". Nothing was changed."
    g, s = re.search(r"\b(?:bigger|larger|enlarge|increase)\b", t), re.search(r"\b(?:smaller|reduce|shrink|decrease)\b", t)
    if g and s and len(set(re.findall(r"\b" + _ROOM + r"\b", t))) == 1:
        return "Your message asks to make the same room bigger and smaller. Please write which one you want. Nothing was changed."
    d = re.search(r"\b(" + _ROOM + r")\b[^.]{0,20}?(\d{1,3}(?:\.\d+)?)\s*(?:ft|feet|')?\s*(?:x|by|\*)\s*(\d{1,3}(?:\.\d+)?)", t)
    if d and not re.search(r"bath|store|dressing|balcony", d.group(1)) and min(float(d.group(2)), float(d.group(3))) < 6:
        return f"A {re.sub(r' ?[0-9]+$', '', d.group(1))} of {d.group(2)} x {d.group(3)} ft is too small to use. Please give a larger size. Nothing was changed."
    return None


NOT_UNDERSTOOD = ("I did not understand this as a change to the house, so nothing was changed. Write one change, for example: "
                  "\"make the kitchen 1 ft longer\", \"add a prayer room\", \"remove the store\", \"swap bedroom 1 and bedroom 2\" or \"make it spanish\".")
EMPTY_CHANGE = "Write what you want to change first. Nothing was changed."
