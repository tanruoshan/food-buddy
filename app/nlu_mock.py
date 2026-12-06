"""MOCK language layer for D-012 (6 Dec 2026, proposed): keyword matching that stands in for a language model.

Why a mock: the frontend can be designed now, and the functions below fix the contract the real LLM backend must meet
(same inputs, same JSON-like outputs). The mock is also the planned **baseline** for evaluating the LLM (D-012).
Swap it by writing `nlu_llm.py` with the same two functions and changing one import in app.py.

Contract
--------
parse_profile(text) -> {
    "never":  [str],              # suggested must-never items (group keys like "dairy" or ingredient names)
    "maybe":  [str],              # unsure items
    "like":   [str], "avoid": [str],
    "limits": {"kcal"|"carbohydrates"|"fat": float},
    "pantry": [str],
    "understood": [str],          # human-readable list of what was recognised (shown to the user)
    "engine": "mock-keywords",
}
    All suggestions are UNCONFIRMED: the app shows them for confirmation; "never" items stay unconfirmed until tapped.

parse_turn(text, expecting) -> {
    "intent": one of "answer" | "more" | "avoid_today" | "add_never" | "medical" | "unknown",
    "value":  str | None,         # option value for intent "answer" (e.g. "30", "at_hand", "strict", "time:0")
    "items":  [str],              # ingredients for "avoid_today" / "add_never"
    "understood": str,            # short paraphrase shown to the user ("Got it: 30 minutes")
    "engine": "mock-keywords",
}
    `expecting` is the attribute of the last system question: "goal" | "time" | "pantry" | "relax_unsure" |
    "relax_time" | "restock" | "recommend" | None.
    The LLM must NEVER return a recommendation or a filter decision; the policy and the rules decide those.
"""
from __future__ import annotations

import re

ENGINE = "mock-keywords"

# words -> canonical keys (keys match GROUPS in app.py or ingredient names in the recipes)
ALLERGEN_WORDS = {
    "peanut": "peanut", "peanuts": "peanut",
    "nut": "tree nuts", "nuts": "tree nuts", "tree nuts": "tree nuts", "almond": "tree nuts", "almonds": "tree nuts",
    "walnut": "tree nuts", "walnuts": "tree nuts", "hazelnut": "tree nuts", "cashew": "tree nuts",
    "dairy": "dairy", "lactose": "dairy", "milk": "dairy",
    "gluten": "gluten", "wheat": "gluten", "coeliac": "gluten", "celiac": "gluten",
    "egg": "egg", "eggs": "egg",
    "fish": "fish", "shellfish": "shellfish", "shrimp": "shellfish", "prawns": "shellfish", "seafood": "shellfish",
    "soy": "soy", "soya": "soy", "tofu": "soy", "sesame": "sesame",
}
DIET_WORDS = {"vegetarian": "vegetarian", "veggie": "vegetarian", "vegan": "vegan", "plant-based": "vegan",
              "no meat": "vegetarian", "don't eat meat": "vegetarian", "dont eat meat": "vegetarian"}
FOOD_WORDS = {
    "broccoli": "broccoli", "tomato": "tomato", "tomatoes": "tomato", "cheese": "cheese", "chicken": "chicken",
    "salmon": "salmon", "mushroom": "mushroom", "mushrooms": "mushroom", "lentil": "lentil", "lentils": "lentil",
    "pasta": "pasta", "noodles": "noodle", "rice": "rice", "spinach": "spinach", "pepper": "pepper",
    "peppers": "pepper", "onion": "onion", "onions": "onion", "garlic": "garlic", "coconut": "coconut",
    "chili": "chili", "chilli": "chili", "spicy": "chili", "coriander": "coriander", "cilantro": "coriander",
    "potato": "potatoes", "potatoes": "potatoes", "beef": "beef", "tuna": "tuna", "curry": "curry",
    "eggs": "egg", "egg": "egg", "fish": "fish", "olive": "olive", "cucumber": "cucumber", "beans": "beans",
}
PANTRY_WORDS = ["eggs", "onion", "garlic", "pasta", "rice", "canned tomatoes", "tomatoes", "milk", "butter",
                "cheddar cheese", "cheese", "potatoes", "olive oil", "flour", "broccoli", "bell pepper", "spinach",
                "red lentils", "lentils", "chicken breast", "chicken", "salmon", "tuna", "yogurt", "mushrooms"]

NEVER_CUES = r"allerg|intoleran|can'?t eat|cannot eat|must not|never eat|don'?t eat|do not eat|avoid .* completely|celiac|coeliac"
MAYBE_CUES = r"not sure|maybe|i think|might be|a bit sensitive|sensitive to|probably"
LIKE_CUES = r"\blove\b|\blike\b|\benjoy|fan of|favou?rite|crave"
AVOID_CUES = r"hate|dislike|don'?t like|do not like|not a fan|rather not|can'?t stand|yuck|not really into"
HAVE_CUES = r"\bi have\b|\bi'?ve got\b|\bgot\b|in (my|the) fridge|at home|in stock|left ?over"
MEDICAL_CUES = r"diabet|pregnan|medication|medicine|blood sugar|cholesterol|kidney|is (it|this) (safe|ok|okay) for|doctor|my condition"


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"[.;!?\n]", text.lower()) if s.strip()]


def _parts(sentence: str) -> list[str]:
    return [p.strip() for p in re.split(r",|\band\b|\bbut\b|\balso\b", sentence) if p.strip()]


def _find(words: dict, clause: str) -> list[str]:
    found = []
    for w, key in sorted(words.items(), key=lambda kv: -len(kv[0])):  # longest first ("tree nuts" before "nuts")
        if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", clause) and key not in found:
            if w in ("nut", "nuts") and re.search(r"pea ?nuts?", clause):
                continue
            found.append(key)
    return found


def _cue(part: str) -> str | None:
    if re.search(MAYBE_CUES, part): return "maybe"
    if re.search(NEVER_CUES, part): return "never"
    if re.search(AVOID_CUES, part): return "avoid"
    if re.search(LIKE_CUES, part): return "like"
    return None


def parse_profile(text: str) -> dict:
    out = dict(never=[], maybe=[], like=[], avoid=[], limits={}, pantry=[], understood=[], engine=ENGINE)
    for s in _sentences(text):
        if re.search(HAVE_CUES, s):  # "I have eggs, rice and onion at home" -> pantry
            for p in PANTRY_WORDS:
                if re.search(r"(?<![a-z])" + re.escape(p) + r"(?![a-z])", s) and not any(p in x for x in out["pantry"]):
                    out["pantry"].append(p)
            continue
        cue = None  # a part without its own cue inherits the previous one ("I love broccoli and spicy food")
        for part in _parts(s):
            cue = _cue(part) or cue
            diets = _find(DIET_WORDS, part)
            out["never"] += [d for d in diets if d not in out["never"]]
            allergens = _find(ALLERGEN_WORDS, part)
            foods = [f for f in _find(FOOD_WORDS, part) if f not in allergens]
            items = allergens + foods
            if cue and items:
                out[cue] += [x for x in items if x not in out[cue]]
            if re.search(r"low[- ]carb|fewer carbs|less carbs|cut(ting)? (down on )?carbs|keto", part):
                out["limits"]["carbohydrates"] = 15.0
            if re.search(r"low[- ]fat|less fat|fewer fat", part):
                out["limits"]["fat"] = 10.0
            if re.search(r"lighter|calories|low[- ]cal|lose weight|losing weight|on a diet", part):
                out["limits"]["kcal"] = 150.0
    u = out["understood"]
    if out["never"]: u.append("never (please confirm): " + ", ".join(out["never"]))
    if out["maybe"]: u.append("not sure: " + ", ".join(out["maybe"]))
    if out["like"]: u.append("you like: " + ", ".join(out["like"]))
    if out["avoid"]: u.append("rather avoid: " + ", ".join(out["avoid"]))
    names = {"kcal": "lighter dishes", "carbohydrates": "lower carb", "fat": "lower fat"}
    if out["limits"]: u.append("goals: " + ", ".join(names[k] for k in out["limits"]))
    if out["pantry"]: u.append("in your kitchen: " + ", ".join(out["pantry"]))
    return out


def _minutes(t: str) -> int | None:
    m = re.search(r"(\d+)\s*(min|minutes|m\b)", t)
    if m:
        return int(m.group(1))
    if re.search(r"half an hour", t): return 30
    if re.search(r"quick|fast|hurry|short", t): return 15
    if re.search(r"an hour|hour", t): return 60
    return None


def _time_option(mins: int) -> str:
    return str(min([15, 30, 45], key=lambda o: abs(o - mins))) if mins <= 50 else "0"


def parse_turn(text: str, expecting: str | None) -> dict:
    t = text.lower().strip()
    res = dict(intent="unknown", value=None, items=[], understood="", engine=ENGINE)
    if re.search(MEDICAL_CUES, t):
        return {**res, "intent": "medical", "understood": "a health question"}
    m = re.search(r"allerg\w* to ([a-z ]+)|can'?t eat ([a-z ]+)|intoleran\w* to ([a-z ]+)", t)
    if m:
        items = _find(ALLERGEN_WORDS, t) or _find(FOOD_WORDS, t)
        if items:
            return {**res, "intent": "add_never", "items": items, "understood": "a new limit: " + ", ".join(items)}
    if re.search(r"none of (these|them)|something else|other (ones|options|ideas)|show (me )?(more|others)|anything else", t):
        return {**res, "intent": "more", "understood": "show other suggestions"}
    m = re.search(r"\b(?:no|not|without|skip)\s+([a-z ]+?)(?:\s+today|\s+tonight|$|,)", t)
    if m and expecting in ("recommend", "time", None):
        items = _find(FOOD_WORDS, m.group(1)) or _find(ALLERGEN_WORDS, m.group(1))
        if items:
            mins = _minutes(t) if expecting == "time" else None  # "half an hour, no fish today"
            value = _time_option(mins) if mins is not None else None
            und = "no " + ", ".join(items) + " this time"
            if value is not None:
                und = (f"{value} minutes" if value != "0" else "no time limit") + ", " + und
            return {**res, "intent": "avoid_today", "items": items, "value": value, "understood": und}
    yes = re.search(r"^(yes|yeah|yep|sure|ok|okay|please|go ahead|fine)\b", t)
    no = re.search(r"^(no|nope|nah|not now|no thanks)\b", t)
    if expecting == "goal":
        if re.search(r"what i have|leftover|fridge|pantry|at home|use up", t):
            return {**res, "intent": "answer", "value": "at_hand", "understood": "cook with what you have"}
        if re.search(r"new|different|surprise|bored|adventur", t):
            return {**res, "intent": "answer", "value": "new", "understood": "something new"}
    if expecting in ("time", "relax_time"):
        if re.search(r"no rush|plenty|all (day|evening)|don'?t care|any time|whatever|no limit|^any", t) or (expecting == "relax_time" and yes):
            return {**res, "intent": "answer", "value": "0" if expecting == "time" else "time:0", "understood": "no time limit"}
        if expecting == "relax_time" and no:
            return {**res, "intent": "answer", "value": "stop", "understood": "keep the time limit"}
        mins = _minutes(t)
        if mins is not None:
            opt = _time_option(mins)
            return {**res, "intent": "answer", "value": opt, "understood": f"{opt} minutes" if opt != "0" else "no time limit"}
    if expecting == "relax_unsure":
        if re.search(r"strict|never|allerg|no way|really can'?t", t):
            return {**res, "intent": "answer", "value": "strict", "understood": "it's a strict no"}
        if re.search(r"dislike|just|fine|okay|ok|not strict|rather|prefer", t):
            return {**res, "intent": "answer", "value": "dislike", "understood": "just a dislike"}
    if expecting == "pantry" and (yes or re.search(r"continue|anyway|go on", t)):
        return {**res, "intent": "answer", "value": "continue", "understood": "continue without pantry"}
    if expecting == "restock" and (yes or no):
        return {**res, "intent": "answer", "value": "yes" if yes else "no", "understood": "add it" if yes else "not this time"}
    return res
