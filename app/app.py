"""Demo interface for the RecSys26 food counselling assistant (6 Dec 2026, RS with Claude; PROPOSED).

One web page, Python standard library only:
    python app.py            -> open http://localhost:8000
    python app.py --db PATH  -> use another database (e.g. one with the lab's all_recipe.csv loaded)
    python app.py --phone    -> also open it on a phone in the same Wi-Fi

What it shows (sketch of 22 Nov + scope v2):
  * UC1 cooking with what is at hand, UC2 something new but enjoyable (UC3 restaurants: not in this demo)
  * requirements 1-8: hard limits never broken, unsure limits treated as hard until confirmed, few questions,
    one relaxation when nothing fits, one-sentence explanations, weekly variety, per-user adaptation,
    offers as a soft signal (new recipe in UC2, restock of usual ingredients in UC1)
The "assistant" here is the FIXED QUESTION SCRIPT, i.e. the baseline of D-008; the RL policy replaces
`next_system_turn` later. Everything entered is stored in SQLite through ../db/foodrec_db.py (D-011).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "db"))
import foodrec_db as db  # noqa: E402
import demo_data  # noqa: E402
import nlu_mock as nlu  # noqa: E402  (D-012 mock; swap for an LLM module with the same functions)

DB_PATH = HERE / "foodrec_demo.db"
SESSIONS: dict[int, dict] = {}  # dialogue state of open sessions (lost on restart; turns are in the DB)
TIME_OPTIONS = [15, 30, 45, 0]  # 0 = no limit
FSA_FAT_LOW, FSA_FAT_HIGH = 3.0, 17.5  # g/100 g, handbook p. 910, Table 6 (also in kb_rules)

# Knowledge base for the safety check and the setup wizard (11 Dec 2026, D-015 proposed).
# The 14 allergen groups are those of Regulation (EU) No 1169/2011, Annex II ("substances or products causing
# allergies or intolerances"), read on legislation.gov.uk on 11 Dec 2026. The INGREDIENT TERMS under each group are
# ours (common recipe words, English, as in the Allrecipes data): incomplete, not legal advice. Matching is by substring
# on normalised ingredient names, so it errs on the safe side ("egg" also blocks "eggplant"); a real system needs
# ingredient normalisation against the lab data and a review of every term.
#   (key, label shown, icon, ingredient terms)
ALLERGENS = [
    ("gluten", "Gluten (wheat, rye, barley, oats)", "wheat",
     ["wheat", "flour", "bread", "breadcrumb", "pasta", "spaghetti", "noodle", "couscous", "bulgur", "semolina",
      "spelt", "rye", "barley", "oat", "tortilla", "gnocchi", "pizza dough", "soy sauce", "beer"]),
    ("crustaceans", "Crustaceans", "shell", ["shrimp", "prawn", "crab", "lobster", "crayfish", "langoustine"]),
    ("egg", "Eggs", "egg", ["egg", "mayonnaise", "meringue"]),
    ("fish", "Fish", "fish", ["fish", "salmon", "tuna", "cod", "anchov", "sardine", "trout", "mackerel", "haddock"]),
    ("peanut", "Peanuts", "nut", ["peanut", "groundnut"]),
    ("soy", "Soy", "bean", ["soy", "tofu", "edamame", "tempeh", "miso"]),
    ("milk", "Milk (incl. lactose)", "milk",
     ["milk", "cheese", "butter", "cream", "yogurt", "yoghurt", "feta", "parmesan", "cheddar", "mozzarella", "ghee",
      "whey", "custard"]),
    ("tree nuts", "Tree nuts", "nut",
     ["almond", "hazelnut", "walnut", "cashew", "pecan", "brazil nut", "pistachio", "macadamia"]),
    ("celery", "Celery", "leaf", ["celery", "celeriac"]),
    ("mustard", "Mustard", "flame", ["mustard"]),
    ("sesame", "Sesame", "sprout", ["sesame", "tahini"]),
    ("sulphites", "Sulphites", "cherry", ["wine", "sulphite", "sulfite", "dried apricot"]),
    ("lupin", "Lupin", "bean", ["lupin"]),
    ("molluscs", "Molluscs", "shell", ["mussel", "clam", "oyster", "squid", "calamari", "octopus", "scallop", "snail"]),
]
MEAT = ["chicken", "beef", "pork", "bacon", "ham", "lamb", "sausage", "turkey", "veal", "salami", "prosciutto",
        "chorizo", "duck", "gelatin", "lard"]
#   diets are kept apart from allergies in the app (they are choices, also stored as strict limits)
DIETS = [("vegetarian", "Vegetarian", "salad"), ("vegan", "Vegan", "vegan"), ("pescatarian", "Pescatarian", "fish"),
         ("no pork", "No pork", "ban"), ("no beef", "No beef", "beef")]
GROUPS = {k: terms for k, _, _, terms in ALLERGENS}
GROUPS["meat"] = MEAT
GROUPS["pescatarian"] = MEAT
GROUPS["vegetarian"] = MEAT + GROUPS["fish"] + GROUPS["crustaceans"] + GROUPS["molluscs"]
GROUPS["vegan"] = GROUPS["vegetarian"] + GROUPS["milk"] + GROUPS["egg"] + ["honey"]
GROUPS["no pork"] = ["pork", "bacon", "ham", "salami", "prosciutto", "chorizo", "lard", "gelatin", "sausage"]
GROUPS["no beef"] = ["beef", "veal", "steak"]
GROUPS["dairy"] = GROUPS["milk"]                                  # keys used before 11 Dec (old databases)
GROUPS["shellfish"] = GROUPS["crustaceans"] + GROUPS["molluscs"]
TERM_LABELS = {"anchov": "anchovies", "oat": "oats", "breadcrumb": "breadcrumbs", "sulphite": "sulphites (E220–E228)",
               "sulfite": None, "groundnut": None}   # display names; None = matching term only, not shown as a chip
SAFETY_OPTIONS = ([dict(value=k, label=l, icon=i, group="allergen", terms=t,
                        items=[[x, TERM_LABELS.get(x, x)] for x in t if x != k and TERM_LABELS.get(x, x)])
                   for k, l, i, t in ALLERGENS] +
                  [dict(value=k, label=l, icon=i, group="diet") for k, l, i in DIETS])

# Quick-pick ingredients for "What can I make with...?" (demo; the lab data would give the most frequent ones).
STAPLES = ["eggs", "onion", "garlic", "pasta", "rice", "canned tomatoes", "milk", "cheddar cheese", "potatoes",
           "broccoli", "bell pepper", "chicken breast", "spinach", "mushrooms"]
# Reasons offered after "Nope" (critiquing, D-013). key -> (attribute logged in dialogue_turns, label)
CRITIQUES = {"too_long": ("duration", "Takes too long"), "too_heavy": ("kcal", "Too heavy"),
             "had_recently": ("recency", "Had it lately"), "not_today": ("mood", "Just not today")}


def singular(word: str) -> str:
    """'peanuts' -> 'peanut', 'cherries' -> 'cherry', 'tomatoes' -> 'tomato' (simple English rules; matching is by
    substring, so a plural like 'peanuts' would otherwise miss 'peanut butter' -- found in the UX review, 11 Dec)."""
    w = word.strip().lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith("oes"):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def terms(value: str) -> list[str]:
    v = value.strip().lower()
    if v in GROUPS:
        return GROUPS[v]
    if v in ("nut", "nuts"):  # UX re-review 11 Dec: a plain "nuts" must also block peanuts (safe side)
        return list(dict.fromkeys(GROUPS["tree nuts"] + GROUPS["peanut"]))
    key = nlu.ALLERGEN_WORDS.get(v) or nlu.ALLERGEN_WORDS.get(singular(v))  # e.g. "nuts" -> tree nuts group
    if key in GROUPS:
        return GROUPS[key]
    return list(dict.fromkeys([v, singular(v)]))


# ---------------------------------------------------------------- database helpers
def con():
    return db.connect(DB_PATH)


def setup(path: Path) -> None:
    global DB_PATH
    DB_PATH = path
    c = db.init_db(path)
    if c.execute("SELECT COUNT(*) FROM recipes").fetchone()[0] == 0:
        for rid, title, minutes, kcal, p, carbs, fat, ings in demo_data.RECIPES:
            db.add_recipe(c, rid, title, ings, kcal=kcal, protein=p, carbohydrates=carbs, fat=fat)
            c.execute("UPDATE recipes SET duration=?, source='demo' WHERE recipe_id=?", (str(minutes), rid))
        c.commit()
    for rid, steps in demo_data.STEPS.items():  # invented demo steps; never overwrite steps that are already there
        c.execute("UPDATE recipes SET preparation_steps=? WHERE recipe_id=? AND (preparation_steps IS NULL "
                  "OR preparation_steps='')", (json.dumps(steps), rid))
    c.commit()
    if c.execute("SELECT COUNT(*) FROM offers").fetchone()[0] == 0:
        c.executemany("INSERT INTO offers (store, ingredient, product, price_eur, source) VALUES (?,?,?,?,'demo')",
                      demo_data.OFFERS)
        c.commit()
    c.close()


KITCHEN_BASICS = ("salt", "pepper", "black pepper", "ground pepper", "salt and pepper", "water", "oil",
                  "vegetable oil", "cooking oil")  # assumed at home; shown as a line, counted as "have"


def is_basic(ing: str) -> bool:
    return ing in KITCHEN_BASICS or ing.endswith(" oil") or ing.endswith(" salt")


def parse_steps(text) -> list[str]:
    """preparation_steps as a list: JSON / Python list (demo) or plain text split by lines.
    The lab's `preperation_steps` is only a step COUNT (e.g. 3, see the GRIPS notebook) -> no step text."""
    if not text or re.fullmatch(r"\s*\d+(\.0)?\s*", str(text)):
        return []
    try:
        items = json.loads(text)
    except (ValueError, TypeError):
        try:
            import ast
            items = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            items = [x for x in re.split(r"\n+", str(text))]
    if isinstance(items, str):
        items = [items]
    return [str(x).strip() for x in items if str(x).strip()]


def recipe_detail(c, user, rid):
    """What the user needs to cook it (shown after "Cook this" and from Recently chosen)."""
    r = c.execute("SELECT recipe_id, title, duration, kcal, preparation_steps, source FROM recipes WHERE recipe_id=?",
                  (rid,)).fetchone()
    if not r:
        return {"error": "unknown recipe"}
    have = pantry(c, user)
    ings = sorted(i for (i,) in c.execute("SELECT ingredient FROM recipe_ingredients WHERE recipe_id=?", (rid,)))
    conflict = hard_conflict(c, user, rid)  # UX re-review 11 Dec: a limit added later must show here too
    count = re.fullmatch(r"\s*(\d+)(\.0)?\s*", str(r[4] or ""))
    return dict(id=r[0], title=r[1], minutes=minutes(r[2]), kcal=r[3], steps=parse_steps(r[4]),
                step_count=int(count.group(1)) if count else None,
                url=r[0] if str(r[0]).startswith("http") else None,  # lab recipe_id = the Allrecipes page
                demo=r[5] == "demo", basics=list(KITCHEN_BASICS[:2]) + ["oil", "water"],
                ingredients=[dict(name=i, have=i in have or is_basic(i)) for i in ings],
                conflict=conflict)


def hard_conflict(c, user, rid) -> str | None:
    """Label of the user's hard limit this recipe breaks now (None if it is safe)."""
    rec = next((r for r in load_recipes(c) if r["id"] == rid), None)
    k = violates_hard(rec, constraints(c, user)) if rec else None
    if not k:
        return None
    return k["value"] if k["attribute"] == "ingredient" else f'{k["attribute"]} {k["operator"]} {k["value"]}'


def minutes(duration) -> int | None:
    m = re.findall(r"\d+", str(duration or ""))
    return int(m[0]) if m else None


def load_recipes(c):
    rows = c.execute("SELECT recipe_id, title, duration, kcal, protein, carbohydrates, fat FROM recipes").fetchall()
    ings: dict[str, set] = {}
    for rid, ing in c.execute("SELECT recipe_id, ingredient FROM recipe_ingredients"):
        ings.setdefault(rid, set()).add(ing)
    return [dict(id=r[0], title=r[1], minutes=minutes(r[2]), kcal=r[3], protein=r[4], carbs=r[5], fat=r[6],
                 ings=ings.get(r[0], set())) for r in rows]


def constraints(c, user):
    rows = c.execute("SELECT k.constraint_id, strength, attribute, operator, value, weight, origin, confidence, "
                     "s.source FROM user_constraints k LEFT JOIN constraint_source s USING(constraint_id) "
                     "WHERE user_id=? ORDER BY k.constraint_id", (user,)).fetchall()
    keys = ["id", "strength", "attribute", "operator", "value", "weight", "origin", "confidence", "source"]
    return [dict(zip(keys, r)) for r in rows]


def pantry(c, user):
    return {r[0] for r in c.execute("SELECT ingredient FROM pantry WHERE user_id=?", (user,))}


def offers(c):
    return {r[0]: dict(store=r[1], product=r[2], price=r[3])
            for r in c.execute("SELECT ingredient, store, product, price_eur FROM offers")}


def history(c, user):
    """Accepted / cooked recipes with dates (most recent first)."""
    return c.execute("SELECT i.recipe_id, r.title, i.type, i.value, i.ts FROM interactions i "
                     "JOIN recipes r USING(recipe_id) WHERE i.user_id=? AND i.type IN ('accept','cooked') "
                     "ORDER BY i.ts DESC, i.interaction_id DESC", (user,)).fetchall()


def usual_ingredients(c, user) -> Counter:
    """How often the user had an ingredient: pantry additions + ingredients of accepted/cooked recipes."""
    cnt = Counter(r[0] for r in c.execute(
        "SELECT ingredient FROM pantry_log WHERE user_id=? AND action='add'", (user,)))
    for (rid,) in c.execute("SELECT recipe_id FROM interactions WHERE user_id=? AND type IN ('accept','cooked')",
                            (user,)):
        cnt.update(r[0] for r in c.execute("SELECT ingredient FROM recipe_ingredients WHERE recipe_id=?", (rid,)))
    return cnt


# ---------------------------------------------------------------- knowledge-based filter (requirement 1, 2)
def violates_hard(recipe, cons) -> dict | None:
    """Return the first hard constraint the recipe breaks. 'Unsure' limits (confidence < 1) count as hard."""
    for k in cons:
        if k["strength"] != "hard":
            continue
        v = k["value"].lower()
        if k["attribute"] == "ingredient" and k["operator"] == "exclude":
            if any(term in ing for term in terms(v) for ing in recipe["ings"]):
                return k
        elif k["operator"] == "<=":
            val = {"kcal": recipe["kcal"], "carbohydrates": recipe["carbs"], "fat": recipe["fat"]}.get(k["attribute"])
            if val is not None and val > float(v):
                return k
    return None


def fsa_fat(fat):
    if fat is None:
        return None
    return "low" if fat <= FSA_FAT_LOW else "high" if fat > FSA_FAT_HIGH else "medium"


# ---------------------------------------------------------------- ranking + explanation (req. 5, 6, 7, 8)
def rank(c, user, state):
    cons = constraints(c, user)
    have, offer = pantry(c, user), offers(c)
    hist = history(c, user)
    cooked_ids = {h[0] for h in hist}
    recent = [h[0] for h in hist[:7]]  # proxy for "this week" (req. 6)
    recipes = {r["id"]: r for r in load_recipes(c)}
    recent_ings = Counter(i for rid in recent if rid in recipes for i in recipes[rid]["ings"])
    known = set(usual_ingredients(c, user))
    soft = [k for k in cons if k["strength"] == "soft"]

    out, blocked = [], Counter()
    for r in recipes.values():
        if r["id"] in state["shown"]:
            continue
        if any(term in i for a in state.get("avoid_today", ()) for term in terms(a) for i in r["ings"]):
            continue  # "not fish today": soft, only for this conversation
        hit = violates_hard(r, cons)
        if hit:
            blocked[hit["id"]] += 1
            continue
        if state["max_minutes"] and r["minutes"] and r["minutes"] > state["max_minutes"]:
            blocked["time"] += 1
            continue
        if state["goal"] == "new" and r["id"] in cooked_ids:
            continue
        score, why = 0.0, []
        if state["goal"] == "at_hand":
            focus = state.get("focus") or set()
            used = sorted(f for f in focus if any(f in i or i in f for i in r["ings"]))
            if focus and not used:
                blocked["focus"] += 1
                continue  # "what can I make with X": only recipes that use at least one of X
            share = len(r["ings"] & have) / max(len(r["ings"]), 1)
            score += 3 * share + 2 * len(used)
            n_have = len(r["ings"] & have)
            missing = len(r["ings"]) - n_have
            # one reason, not two (UX review 11 Dec): what it uses + what's missing
            lead = ("uses your " + " and ".join(used[:2])) if used else "uses what's in your kitchen" if n_have else ""
            if lead:
                why.append(lead + (", nothing else to buy" if missing == 0 else f", {missing} more to get"))
        else:
            new_ings = r["ings"] - known
            score += 0.3 * len(new_ings)
            avoided = {k["value"] for k in soft if k["operator"] == "avoid" or (k["weight"] or 0) < 0}
            nice_new = sorted(i for i in new_ings if not any(a in i for a in avoided))
            # "first time with X" only makes sense once we know what the user has cooked (UX review 11 Dec)
            why.append("new for you" + (f" (first time with {nice_new[0]})" if nice_new and hist else ""))
            on_offer = sorted(r["ings"] & set(offer))
            if on_offer:  # requirement 8a: offers favour a NEW recipe
                score += 0.5 * len(on_offer)
                o = offer[on_offer[0]]
                why.append(f"{on_offer[0]} is on offer at {o['store']} this week")
        for k in soft:
            v = k["value"].lower()
            if k["attribute"] == "ingredient" and any(term in i for term in terms(v) for i in r["ings"]):
                w = k["weight"] or 0.0
                if k["operator"] == "avoid":
                    w = -abs(w)
                score += w
                if w > 0.3:
                    why.append(f"you like {v}" if k["origin"] == "stated" else f"you enjoyed dishes with {v}")
        if r["id"] in recent:
            score -= 2  # requirement 6: variety
        elif sum(recent_ings[i] for i in r["ings"]) >= 4:
            score -= 1
        label = fsa_fat(r["fat"])
        if label == "low":
            why.append("low in fat (FSA green)")
        if r["minutes"]:
            why.append(f"ready in {r['minutes']} min")
        out.append((score, r, why))
    out.sort(key=lambda x: -x[0])
    return out, blocked, cons


def sentence(why):
    """Requirement 5: one sentence, at most three reasons."""
    parts = why[:3]
    if not parts:
        return "Fits all your limits."
    parts[0] = parts[0][0].upper() + parts[0][1:]
    if len(parts) == 1:
        return parts[0] + "."
    return ", ".join(parts[:-1]) + (", and " if len(parts) > 2 else " and ") + parts[-1] + "."


# ---------------------------------------------------------------- fixed question script (baseline, D-008)
def system(c, sid, action, text, attribute=None, **payload):
    db.log_turn(c, sid, "system", action, attribute=attribute, payload=dict(text=text, **payload), action_prob=1.0)
    st = SESSIONS.get(sid)
    if st is not None and action != "info":  # what a typed answer would refer to (for the language layer)
        st["expecting"] = {"ask": attribute, "recommend": "recommend", "restock": "restock",
                           "relax": "relax_time" if attribute == "time" else "relax_unsure"}.get(action)
        if action == "restock":
            st["restock_item"] = payload.get("ingredient")
    return dict(role="system", kind=action, text=text, attribute=attribute, **payload)


def next_system_turn(c, user, sid):
    """Ask only what is missing (req. 3), then recommend; relax one soft limit if nothing fits (req. 4)."""
    st = SESSIONS[sid]
    if st["goal"] is None:
        return [system(c, sid, "ask", "What would help right now?", "goal", options=[
            dict(label="What can I make with…?", value="at_hand"), dict(label="Surprise me!", value="new")])]
    if not safety_checked(c, user):
        # Red line (D-013/D-014): hard limits are asked once, explicitly, by tapping tiles -- never by swiping.
        return [system(c, sid, "ask", "Two quick questions before I suggest anything, so I never show you "
                       "something you can't eat.", "never",
                       options=SAFETY_OPTIONS)]
    if st["goal"] == "at_hand" and st.get("focus") is None:
        have = sorted(pantry(c, user))
        return [system(c, sid, "ask", "What have you got? Tap or type an ingredient or two.", "have",
                       options=[dict(label=i, value=i, on=True) for i in have] +
                               [dict(label=i, value=i) for i in STAPLES if i not in have])]
    if st["max_minutes"] is None:
        return [system(c, sid, "ask", "How much time have you got?", "time", options=[
            dict(label=f"{m} min" if m else "No rush", value=str(m)) for m in TIME_OPTIONS])]

    ranked, blocked, cons = rank(c, user, st)
    if ranked:
        top = ranked[:3]
        first_round = not st["shown"]
        st["shown"].update(r["id"] for _, r, _ in top)
        recs = [dict(id=r["id"], title=r["title"], minutes=r["minutes"], kcal=r["kcal"], fat=fsa_fat(r["fat"]),
                     why=sentence(why), ingredients=sorted(r["ings"])) for _, r, why in top]
        msgs = [system(c, sid, "recommend", "Swipe right if it looks yummy, left if not. Tap a card to see "
                       "what's in it." if first_round else "Here's another round:", recipes=recs)]
        if st["goal"] == "at_hand" and not st.get("restock_done"):
            st["restock_done"] = True
            msgs += restock_turns(c, user, sid)
        return msgs
    return relax_turn(c, user, sid, blocked, cons)


def restock_turns(c, user, sid):
    """Requirement 8b: an ingredient the user USUALLY has, not in the pantry now, and on offer."""
    usual, have, offer = usual_ingredients(c, user), pantry(c, user), offers(c)
    picks = [i for i, n in usual.most_common() if n >= 2 and i not in have and i in offer][:2]
    return [system(c, sid, "restock", f"You usually have {i}, and it is on offer at {offer[i]['store']} "
                   f"({offer[i]['product']}, €{offer[i]['price']:.2f}). Add it to your pantry?", "restock",
                   ingredient=i, options=[dict(label="Yes, add", value=f"restock:{i}"),
                                          dict(label="No thanks", value=f"norestock:{i}")]) for i in picks]


def relax_turn(c, user, sid, blocked, cons):
    st = SESSIONS[sid]
    by_id = {k["id"]: k for k in cons}
    # 1) an UNSURE limit that blocks many recipes: ask whether it is really strict (req. 2)
    unsure = [(n, by_id[k]) for k, n in blocked.items() if k not in ("time", "focus") and (by_id[k]["confidence"] or 1) < 1]
    if unsure:
        n, k = max(unsure, key=lambda x: x[0])
        st["pending"] = k["id"]
        return [system(c, sid, "relax", f"Nothing fits right now. Is '{k['value']}' a strict no for you, "
                       "or just something you'd rather avoid?", k["attribute"], constraint_id=k["id"], options=[
                           dict(label="Strict, never", value="strict"),
                           dict(label="Just a dislike", value="dislike")])]
    # 2) "what can I make with X": nothing with X fits -> offer to drop X (soft, this conversation only)
    if blocked.get("focus") and st.get("focus"):
        names = " or ".join(sorted(st["focus"]))
        return [system(c, sid, "relax", f"I can't find anything with {names} that fits. Show other ideas from your "
                       "kitchen instead?", "focus", options=[dict(label="Yes, show others", value="focus:clear"),
                                                             dict(label="No, stop here", value="stop")])]
    # 3) the session's time limit is soft: offer one relaxation (req. 4)
    if blocked.get("time") and st["max_minutes"]:
        return [system(c, sid, "relax", f"Nothing fits in {st['max_minutes']} minutes. Allow more time?", "time",
                       options=[dict(label="Yes, any time", value="time:0"),
                                dict(label="No, stop here", value="stop")])]
    # 4) confirmed hard limits are never relaxed (req. 1)
    db.end_session(c, sid, "no_match")
    if st["shown"]:  # UX re-review 11 Dec: usually we simply ran out of new ideas, not into a strict limit
        msg = system(c, sid, "info", f"That's all {len(st['shown'])} ideas that fit you for now.")
    else:
        msg = system(c, sid, "info", "I can't find a recipe that respects all your strict limits. "
                     "You can check them under Me.")
    msg["ended"] = True
    return [msg]


def handle_answer(c, user, sid, value):
    st = SESSIONS[sid]
    out = []
    db.log_turn(c, sid, "user", "answer", attribute=st.get("expecting"), payload=dict(value=value))
    if value == "focus:clear":
        st["focus"] = set()
    elif value in ("at_hand", "new"):
        st["goal"] = value
    elif value == "continue":
        pass
    elif value.startswith("safety:"):  # "safety:never=peanut|walnut;maybe=celery;text=kiwi;nlu=7" (explicit taps only)
        parts = dict(p.split("=", 1) for p in value[7:].split(";") if "=" in p)
        from_text = set(filter(None, parts.get("text", "").split("|")))
        nlu_id = int(parts["nlu"]) if parts.get("nlu", "").isdigit() else None
        src_text = None
        if nlu_id:
            row = c.execute("SELECT input_text FROM nlu_log WHERE nlu_id=? AND user_id=?", (nlu_id, user)).fetchone()
            src_text = row[0] if row else None
        saved = {}
        for kind, conf in (("never", 1.0), ("maybe", 0.5)):
            for item in filter(None, parts.get(kind, "").split("|")):
                item = item.strip().lower()
                cid = db.add_constraint(c, user, "hard", "ingredient", "exclude", item, origin="stated", confidence=conf)
                c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?,?,?)",
                          (cid, "text" if item in from_text else "tapped", src_text if item in from_text else None))
                saved.setdefault(kind, []).append(item)
        if nlu_id:  # what the user finally confirmed from the interpreted text (D-012 evaluation data)
            c.execute("UPDATE nlu_log SET confirmed=? WHERE nlu_id=? AND user_id=?",
                      (json.dumps({k: [i for i in v if i in from_text] for k, v in saved.items()}), nlu_id, user))
        c.execute("INSERT OR REPLACE INTO user_settings VALUES (?, 'safety_checked', '1')", (user,))
        c.execute("INSERT INTO user_profile (user_id, onboarded_at) VALUES (?, datetime('now')) "
                  "ON CONFLICT(user_id) DO UPDATE SET onboarded_at=COALESCE(onboarded_at, datetime('now'))", (user,))
        c.commit()
    elif value.startswith("have:"):  # "have:eggs|rice" -> this session's focus, also kept in the pantry
        items = [i.strip().lower() for i in value[5:].split("|") if i.strip()]
        st["focus"] = set(items)
        new = [i for i in items if i not in pantry(c, user)]
        if new:
            db.add_pantry(c, user, new)
    elif value.isdigit():
        st["max_minutes"] = int(value)
    elif value.startswith("time:"):
        st["max_minutes"] = int(value.split(":")[1])
    elif value == "stop":
        db.end_session(c, sid, "abandoned")
        return [dict(role="system", kind="info", text="OK. Start a new conversation any time.")]
    elif value in ("strict", "dislike") and st.get("pending"):
        cid = st.pop("pending")
        if value == "strict":
            c.execute("UPDATE user_constraints SET confidence=1.0, updated_at=datetime('now') WHERE constraint_id=?",
                      (cid,))
        else:  # learned: it is a soft preference (requirement 2)
            c.execute("UPDATE user_constraints SET strength='soft', operator='avoid', weight=1.0, origin='learned', "
                      "confidence=1.0, updated_at=datetime('now') WHERE constraint_id=?", (cid,))
        c.commit()
        out.append(dict(role="system", kind="info", text="Thanks, I've updated your limits."))
    elif value.startswith("restock:"):
        ing = value.split(":", 1)[1]
        db.add_pantry(c, user, [ing])
        return [dict(role="system", kind="info", text=f"Added {ing} to your pantry.")]
    elif value.startswith("norestock:"):
        return [dict(role="system", kind="info", text="OK, not this time.")]
    elif value.startswith("addnever:"):  # confirmed by the user (requirement 9/10: nothing applies unconfirmed)
        for item in value.split(":", 1)[1].split("|"):
            cid = db.add_constraint(c, user, "hard", "ingredient", "exclude", item, origin="stated", confidence=1.0)
            c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?, 'chat', ?)", (cid, st.get("last_text")))
        c.commit()
        out.append(dict(role="system", kind="info", ai=True, text="Done. I'll never suggest that."))
    elif value == "keep":
        out.append(dict(role="system", kind="info", ai=True, text="OK, I won't add it."))
    return out + next_system_turn(c, user, sid)


def adapt(c, user, recipe_id, delta):
    """Requirement 7 (simple version): nudge learned soft preferences for the recipe's ingredients."""
    for (ing,) in c.execute("SELECT ingredient FROM recipe_ingredients WHERE recipe_id=?", (recipe_id,)).fetchall():
        row = c.execute("SELECT constraint_id, weight FROM user_constraints WHERE user_id=? AND origin='learned' "
                        "AND attribute='ingredient' AND operator='prefer' AND value=?", (user, ing)).fetchone()
        if row:
            w = max(-1.0, min(1.0, (row[1] or 0) + delta))
            c.execute("UPDATE user_constraints SET weight=?, updated_at=datetime('now') WHERE constraint_id=?",
                      (round(w, 2), row[0]))
        else:
            c.execute("INSERT INTO user_constraints (user_id, strength, attribute, operator, value, weight, origin, "
                      "confidence) VALUES (?, 'soft', 'ingredient', 'prefer', ?, ?, 'learned', 0.5)",
                      (user, ing, round(delta, 2)))
    c.commit()


def setting(c, user, key):
    row = c.execute("SELECT value FROM user_settings WHERE user_id=? AND key=?", (user, key)).fetchone()
    return row[0] if row else None


def safety_checked(c, user) -> bool:
    """The safety question counts as answered after the one-time check or the full setup wizard."""
    return setting(c, user, "safety_checked") == "1" or profile(c, user)["onboarded"]


def set_ingredient_pref(c, user, ing, like: bool, source="tapped"):
    """Ingredient-level feedback from a recipe card (D-014, proposed): a STATED soft preference, never a hard limit."""
    ing = ing.strip().lower()
    c.execute("DELETE FROM user_constraints WHERE user_id=? AND origin='stated' AND strength='soft' "
              "AND attribute='ingredient' AND value=?", (user, ing))
    cid = db.add_constraint(c, user, "soft", "ingredient", "prefer" if like else "avoid", ing, weight=1.0,
                            origin="stated")
    c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?,?,?)", (cid, source, None))
    c.commit()


def ai_on(c, user) -> bool:
    row = c.execute("SELECT value FROM user_settings WHERE user_id=? AND key='ai_consent'", (user,)).fetchone()
    return bool(row and row[0] == "1")


def say(c, user, sid, text):
    """Typed message -> language layer (mock) -> one of the policy's options. The layer never picks recipes or
    filters; new strict limits are only added after the user says yes (requirements 9, 10)."""
    st = SESSIONS[sid]
    st["last_text"] = text
    parsed = nlu.parse_turn(text, st.get("expecting"))
    c.execute("INSERT INTO nlu_log (user_id, context, input_text, output, engine) VALUES (?,?,?,?,?)",
              (user, f"turn:{st.get('expecting')}", text, json.dumps(parsed), parsed["engine"]))
    db.log_turn(c, sid, "user", "say", payload=dict(text=text, parsed=parsed))
    ai = lambda txt, **kw: dict(role="system", kind=kw.pop("kind", "info"), ai=True, text=txt, **kw)  # noqa: E731
    intent = parsed["intent"]
    if intent == "medical":
        return [ai("I can't give medical advice. If you have a medical limit, set it as a strict limit and I'll "
                   "respect it, for example a maximum of carbs per 100 g. Your doctor or a dietitian can tell you "
                   "which limits fit you.", options=[dict(label="Open my limits", value="nav:me")])]
    if intent == "add_never":
        items = parsed["items"]
        names = ", ".join(items)
        return [ai(f"Should I add {names} as a strict never? Then I'll never suggest it.", kind="relax",
                   options=[dict(label=f"Yes, never {names}", value="addnever:" + "|".join(items)),
                            dict(label="No, don't add", value="keep")])]
    if intent == "more":
        db.log_turn(c, sid, "user", "reject", payload=dict(value="none of these"), reward=0.0)
        return [ai("Got it: " + parsed["understood"] + ".")] + next_system_turn(c, user, sid)
    if intent == "avoid_today":
        st.setdefault("avoid_today", set()).update(parsed["items"])
        msgs = [ai("Got it: " + parsed["understood"] + ".")]
        if parsed.get("value") is not None:  # the same message also answered the time question
            return msgs + handle_answer(c, user, sid, parsed["value"])
        if st["goal"] and st["max_minutes"] is not None:
            st["shown"].clear()
        return msgs + next_system_turn(c, user, sid)
    if intent == "answer":
        value = parsed["value"]
        if st.get("expecting") == "restock" and st.get("restock_item"):
            value = ("restock:" if value == "yes" else "norestock:") + st["restock_item"]
        return [ai("Got it: " + parsed["understood"] + ".")] + handle_answer(c, user, sid, value)
    return [ai("Sorry, I didn't catch that. (This is a mock that only understands a few phrases.) "
               "You can also tap one of the buttons.")]


def signal(c, user, req):
    """One endpoint for the deck's extra signals. Each is logged where the RL/DL code can read it:
    view        -> interactions.type='view' (card opened)                                    [Tier A]
    swipe_right -> dialogue_turns user 'swipe_right' (looked yummy; accept only after 'Let's cook')  [D-014]
    critique    -> dialogue_turns user 'critique', attribute = duration|kcal|recency|mood       [Tier A]
    ingredient  -> soft prefer/avoid in user_constraints + dialogue_turns user 'ingredient_feedback'  [D-014]
    undo        -> dialogue_turns user 'undo'; the matching interactions reject row is deleted     [D-014, D-016]
    settle      -> reasons sheet closed; adapt(-0.1) only if NO reason was given                  [D-016]
    never       -> hard exclude (explicit confirm on the card back) + dialogue_turns 'add_never'   [D-016]"""
    kind, sid, rid = req.get("type"), req.get("session"), req.get("recipe_id")
    sid = int(sid) if sid is not None else None
    if kind == "view":
        db.log_feedback(c, user, rid, "view", session_id=sid)
        return []
    if sid is None:
        raise ValueError("signal needs a session")
    if kind == "swipe_right":
        db.log_turn(c, sid, "user", "swipe_right", payload=dict(recipe_id=rid))
        return []
    if kind == "undo":  # mis-swipe: the reject is taken back (the dialogue log keeps reject + undo turns)
        db.log_turn(c, sid, "user", "undo", payload=dict(recipe_id=rid, undone=req.get("undone")))
        row = c.execute("SELECT MAX(interaction_id) FROM interactions WHERE user_id=? AND recipe_id=? AND session_id=? "
                        "AND type='reject'", (user, rid, sid)).fetchone()
        if row and row[0]:
            c.execute("DELETE FROM interactions WHERE interaction_id=?", (row[0],))
            c.commit()
        return []
    if kind == "settle":  # the reasons sheet closed: a Nope WITHOUT a reason counts against the dish's ingredients
        if not req.get("explained"):  # with a reason (time, heaviness, recency, mood, ingredient) it does not
            adapt(c, user, rid, -0.1)
        return []
    if kind == "never":  # "I can't eat this" on the card back, after an explicit confirm (never by swipe)
        ing = str(req["ingredient"]).strip().lower()
        cid = db.add_constraint(c, user, "hard", "ingredient", "exclude", ing, origin="stated", confidence=1.0)
        c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?, 'tapped', NULL)", (cid,))
        c.commit()
        db.log_turn(c, sid, "user", "add_never", attribute="ingredient", payload=dict(recipe_id=rid, ingredient=ing))
        return []
    if kind == "critique":
        key = req.get("reason")
        attr, lbl = CRITIQUES[key]
        db.log_turn(c, sid, "user", "critique", attribute=attr, payload=dict(recipe_id=rid, reason=key))
        st = SESSIONS.get(sid)
        if key == "too_long" and st is not None and req.get("minutes"):
            # immediate effect inside this conversation: shorter than the rejected recipe (soft, session only)
            cap = max(15, int(req["minutes"]) - 5)
            st["max_minutes"] = min(st["max_minutes"] or cap, cap)
        return []
    if kind == "ingredient":
        ing, like = str(req["ingredient"]).strip().lower(), bool(req["like"])
        set_ingredient_pref(c, user, ing, like)
        db.log_turn(c, sid, "user", "ingredient_feedback", attribute="ingredient",
                    payload=dict(recipe_id=rid, ingredient=ing, value="like" if like else "dislike"))
        return []
    raise ValueError(f"unknown signal {kind}")


def profile(c, user):
    row = c.execute("SELECT display_name, onboarded_at, tour_done_at FROM user_profile WHERE user_id=?",
                    (user,)).fetchone()
    return dict(name=row[0] if row else None, onboarded=bool(row and row[1]), tour_done=bool(row and row[2]))


def save_setup(c, user, req):
    """Profile setup wizard: replaces the user's STATED limits and preferences (learned ones are kept)."""
    prior = {(r[0] if r[1] == "ingredient" else "limit:" + r[1]): (r[2], r[3]) for r in c.execute(
        "SELECT k.value, k.attribute, s.source, s.source_text FROM user_constraints k JOIN constraint_source s "
        "USING(constraint_id) WHERE k.user_id=? AND k.origin='stated' AND s.source IN ('text','chat')", (user,))}
    c.execute("DELETE FROM user_constraints WHERE user_id=? AND origin='stated'", (user,))
    from_text, src_text = set(req.get("from_text", [])), req.get("source_text")

    def add(v, *args, **kw):
        cid = db.add_constraint(c, user, *args, **kw)
        if v in from_text and src_text:
            source = ("text", src_text)
        else:  # keep where an entry originally came from (UX review 11 Dec: re-saving used to relabel it 'tapped')
            source = prior.get(v, ("text", None) if v in from_text else ("tapped", None))
        c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?,?,?)", (cid, *source))
    for v in req.get("strict", []):
        add(v, "hard", "ingredient", "exclude", v, origin="stated", confidence=1.0)
    for v in req.get("unsure", []):
        add(v, "hard", "ingredient", "exclude", v, origin="stated", confidence=0.5)
    for v in req.get("like", []):
        add(v, "soft", "ingredient", "prefer", v, weight=1.0, origin="stated")
    for v in req.get("avoid", []):
        add(v, "soft", "ingredient", "avoid", v, weight=1.0, origin="stated")
    for attr, val in (req.get("limits") or {}).items():
        if val and attr in ("kcal", "carbohydrates", "fat"):
            add("limit:" + attr, "hard", attr, "<=", float(val), origin="stated", confidence=1.0)
    if req.get("nlu_id"):
        c.execute("UPDATE nlu_log SET confirmed=? WHERE nlu_id=? AND user_id=?",
                  (json.dumps({k: req.get(k) for k in ("strict", "unsure", "like", "avoid", "limits", "pantry")}),
                   int(req["nlu_id"]), user))
    wanted = {i.strip().lower() for i in req.get("pantry", []) if i.strip()}
    have = pantry(c, user)
    for i in have - wanted:
        db.remove_pantry(c, user, i)
    db.add_pantry(c, user, sorted(wanted - have))
    c.execute("INSERT INTO user_profile (user_id, display_name, onboarded_at) VALUES (?,?,datetime('now')) "
              "ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name, onboarded_at=datetime('now')",
              (user, (req.get("name") or "").strip()[:40] or None))
    c.commit()


def to_rate(c, user):
    """Tier A (D-013): accepted recipes with no 'cooked' rating after the acceptance -> "How was it?" on Home."""
    rows = c.execute("SELECT a.recipe_id, r.title, MAX(a.ts) FROM interactions a JOIN recipes r USING(recipe_id) "
                     "WHERE a.user_id=? AND a.type='accept' AND NOT EXISTS (SELECT 1 FROM interactions b WHERE "
                     "b.user_id=a.user_id AND b.recipe_id=a.recipe_id AND b.type='cooked' AND b.ts >= a.ts) "
                     "AND NOT EXISTS (SELECT 1 FROM cook_outcomes o WHERE o.user_id=a.user_id AND "
                     "o.recipe_id=a.recipe_id AND o.ts >= a.ts) "
                     "GROUP BY a.recipe_id ORDER BY MAX(a.ts) DESC LIMIT 3", (user,)).fetchall()
    return [dict(id=r[0], title=r[1], accepted_at=r[2]) for r in rows]


def state_payload(c, user):
    have, offer = pantry(c, user), offers(c)
    usual = usual_ingredients(c, user)
    hist = history(c, user)
    return dict(
        user=user,
        profile=profile(c, user),
        settings=dict(c.execute("SELECT key, value FROM user_settings WHERE user_id=?", (user,)).fetchall()),
        restock=[dict(ingredient=i, **offer[i]) for i, n in usual.most_common() if n >= 2 and i in offer
                 and i not in have][:3],
        constraints=[k for k in constraints(c, user) if not (k["origin"] == "learned" and k["strength"] == "soft"
                                                              and abs(k["weight"] or 0) < 0.3)],
        pantry=sorted(have),
        offers=[dict(ingredient=i, **o, usual=usual.get(i, 0) >= 2, have=i in have) for i, o in sorted(offer.items())],
        history=list({h[0]: dict(id=h[0], title=h[1], type=h[2], rating=h[3], ts=h[4])
                      for h in reversed(hist)}.values())[::-1][:10],  # latest entry per recipe
        to_rate=to_rate(c, user),
        safety_options=SAFETY_OPTIONS,
        staples=STAPLES,
        safety_checked=safety_checked(c, user),
        n_recipes=c.execute("SELECT COUNT(*) FROM recipes").fetchone()[0],
        demo_data=c.execute("SELECT COUNT(*) FROM recipes WHERE source='demo'").fetchone()[0] > 0,
    )


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        static = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/index.html": ("index.html", "text/html; charset=utf-8"),
                  "/icons.js": ("icons.js", "text/javascript; charset=utf-8"),
                  "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
                  "/app-icon.svg": ("app-icon.svg", "image/svg+xml")}
        if self.path in static:
            name, ctype = static[self.path]
            return self._send(200, (HERE / name).read_bytes(), ctype)
        if self.path.startswith("/api/recipe?"):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            c = con()
            return self._send(200, recipe_detail(c, (q.get("user") or ["u_demo"])[0][:40], (q.get("id") or [""])[0]))
        if self.path.startswith("/api/state"):
            user = self.path.split("user=")[-1] if "user=" in self.path else "u_demo"
            c = con()
            db.add_user(c, user)
            return self._send(200, state_payload(c, user))
        self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        user = str(req.get("user") or "u_demo")[:40]
        c = con()
        db.add_user(c, user)
        try:
            msgs = self.route(c, user, req)
        except Exception as e:  # keep the demo running; show the error in the chat
            msgs = [dict(role="system", kind="info", text=f"Error: {e}")]
        self._send(200, dict(messages=msgs, state=state_payload(c, user)))

    def route(self, c, user, req):
        p = self.path
        if p == "/api/constraint":
            kind = req["kind"]  # strict | unsure | avoid | like
            strength = "hard" if kind in ("strict", "unsure") else "soft"
            op = {"strict": None, "unsure": None, "avoid": "avoid", "like": "prefer"}[kind]
            attr = req["attribute"]
            if op is None:
                op = "exclude" if attr == "ingredient" else "<="
            cid = db.add_constraint(c, user, strength, attr, op, str(req["value"]).strip().lower(),
                                    weight=1.0 if strength == "soft" else None, origin="stated",
                                    confidence={"strict": 1.0, "unsure": 0.5}.get(kind, 1.0))
            c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?, 'tapped', NULL)", (cid,))
            if strength == "hard":  # set in Me: don't ask the one-time safety check again (UX re-review 11 Dec)
                c.execute("INSERT OR REPLACE INTO user_settings VALUES (?, 'safety_checked', '1')", (user,))
            c.commit()
            return []
        if p == "/api/constraint/delete":
            c.execute("DELETE FROM user_constraints WHERE user_id=? AND constraint_id=?", (user, int(req["id"])))
            c.commit()
            return []
        if p == "/api/pantry":
            if req.get("action") == "remove":
                db.remove_pantry(c, user, req["ingredient"])
            else:
                db.add_pantry(c, user, [x for x in str(req["ingredient"]).split(",")])
            return []
        if p == "/api/setup":
            save_setup(c, user, req)
            return []
        if p == "/api/settings":
            c.execute("INSERT OR REPLACE INTO user_settings VALUES (?,?,?)", (user, str(req["key"]), str(req["value"])))
            c.commit()
            return []
        if p == "/api/nlu/profile":  # D-012 mock: free text -> suggested, unconfirmed profile entries
            if not ai_on(c, user):
                return [dict(role="system", kind="info", text="AI understanding is switched off.")]
            text = str(req.get("text", ""))[:2000]
            out = nlu.parse_profile(text)
            cur = c.execute("INSERT INTO nlu_log (user_id, context, input_text, output, engine) VALUES (?,?,?,?,?)",
                            (user, "profile", text, json.dumps(out), out["engine"]))
            c.commit()
            return [dict(role="system", kind="nlu", nlu_id=cur.lastrowid, suggestions=out)]
        if p == "/api/nlu/allergens":  # safety check "anything else?": free text -> SUGGESTED never items (D-012/D-015)
            text = str(req.get("text", ""))[:500]
            out = nlu.parse_allergens(text, [o["value"] for o in SAFETY_OPTIONS]) if ai_on(c, user) else \
                nlu.literal_items(text)  # AI off: each comma-separated entry is taken as an ingredient name
            cur = c.execute("INSERT INTO nlu_log (user_id, context, input_text, output, engine) VALUES (?,?,?,?,?)",
                            (user, "safety", text, json.dumps(out), out["engine"]))
            c.commit()
            return [dict(role="system", kind="nlu", nlu_id=cur.lastrowid, suggestions=out)]
        if p == "/api/chat/say":  # D-012 mock: typed message in the conversation
            sid = int(req["session"])
            if sid not in SESSIONS:
                return [dict(role="system", kind="info", text="This conversation has ended. Start a new one.")]
            if not ai_on(c, user):
                return [dict(role="system", kind="info", text="AI understanding is switched off. Please use the buttons.")]
            return say(c, user, sid, str(req.get("text", ""))[:500])
        if p == "/api/tour_done":
            c.execute("INSERT INTO user_profile (user_id, tour_done_at) VALUES (?, datetime('now')) "
                      "ON CONFLICT(user_id) DO UPDATE SET tour_done_at=datetime('now')", (user,))
            c.commit()
            return []
        if p == "/api/chat/start":
            for (old,) in c.execute("SELECT session_id FROM dialogue_sessions WHERE user_id=? AND outcome IS NULL",
                                    (user,)).fetchall():  # left without an outcome (back button, ←): abandoned
                db.end_session(c, old, "abandoned")
                SESSIONS.pop(old, None)
            sid = db.start_session(c, user, policy="script")
            goal = req.get("goal") if req.get("goal") in ("at_hand", "new") else None
            SESSIONS[sid] = dict(goal=goal, max_minutes=None, shown=set())
            if goal:
                db.log_turn(c, sid, "user", "answer", attribute="goal", payload=dict(value=goal))
            return [dict(role="system", kind="session", session=sid)] + next_system_turn(c, user, sid)
        if p == "/api/chat/answer":
            sid = int(req["session"])
            if sid not in SESSIONS:
                return [dict(role="system", kind="info", text="This conversation has ended. Start a new one.")]
            return handle_answer(c, user, sid, str(req["value"]))
        if p == "/api/feedback":
            sid, rid, accept = int(req["session"]), req["recipe_id"], bool(req["accept"])
            if accept and (bad := hard_conflict(c, user, rid)):  # never accept a recipe that breaks a hard limit
                return [dict(role="system", kind="info", blocked=True, conflict=bad,
                             text=f"That one clashes with \"{bad}\" on your never list, so I took it out.")]
            db.log_turn(c, sid, "user", "accept" if accept else "reject", payload=dict(recipe_id=rid),
                        reward=1.0 if accept else 0.0)
            db.log_feedback(c, user, rid, "accept" if accept else "reject", session_id=sid)
            if accept:  # a reject is only turned into a taste penalty once its reason is known (signal 'settle')
                adapt(c, user, rid, 0.2)
            if accept:
                db.end_session(c, sid, "accepted")
                SESSIONS.pop(sid, None)
                return [dict(role="system", kind="info", text="Enjoy! Next time you open the app I'll ask how it was.")]
            return [dict(role="system", kind="info", text="Noted.")]
        if p == "/api/signal":  # new feedback signals from the swipe deck (D-013 Tier A, D-014 proposed)
            return signal(c, user, req)
        if p == "/api/more":
            sid = int(req["session"])
            if sid not in SESSIONS:
                return []
            if req.get("had_yum"):  # a round with a saved yum is not "none of these" (UX review 11 Dec)
                db.log_turn(c, sid, "user", "more", payload=dict(value="show more", had_yum=True))
            else:
                db.log_turn(c, sid, "user", "reject", payload=dict(value="none of these"), reward=0.0)
            return next_system_turn(c, user, sid)
        if p == "/api/not_cooked":  # "Didn't cook it" on Home (D-016, proposed): stored, no rating, no penalty
            c.execute("INSERT INTO cook_outcomes (user_id, recipe_id, outcome, accepted_at) VALUES (?,?, 'not_cooked', ?)",
                      (user, req["recipe_id"], req.get("accepted_at")))
            c.commit()
            return []
        if p == "/api/constraint/update":  # Me tab: change a never into "not sure" or back (explicit tap)
            conf = 1.0 if float(req["confidence"]) >= 1 else 0.5
            c.execute("UPDATE user_constraints SET confidence=?, updated_at=datetime('now') WHERE user_id=? AND "
                      "constraint_id=? AND strength='hard'", (conf, user, int(req["id"])))
            c.commit()
            return []
        if p == "/api/rate":
            rating = max(1, min(5, int(req["rating"])))
            db.log_feedback(c, user, req["recipe_id"], "cooked", value=rating)
            adapt(c, user, req["recipe_id"], 0.1 * (rating - 3))
            return []
        if p == "/api/reset":  # demo convenience: wipe this user's data
            for t in ["dialogue_turns WHERE session_id IN (SELECT session_id FROM dialogue_sessions WHERE user_id=?)",
                      "interactions WHERE user_id=?", "dialogue_sessions WHERE user_id=?",
                      "user_constraints WHERE user_id=?", "pantry WHERE user_id=?", "pantry_log WHERE user_id=?", "cook_outcomes WHERE user_id=?",
                      "user_profile WHERE user_id=?", "user_settings WHERE user_id=?", "nlu_log WHERE user_id=?"]:
                c.execute("DELETE FROM " + t, (user,))
            c.commit()
            return []
        raise ValueError(f"unknown endpoint {p}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(DB_PATH))
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--phone", action="store_true",
                    help="also reachable from a phone in the same Wi-Fi (http://<this computer's IP>:PORT)")
    a = ap.parse_args()
    setup(Path(a.db))
    host = "0.0.0.0" if a.phone else "127.0.0.1"
    print(f"Food counselling assistant demo: http://localhost:{a.port}  (database: {a.db})")
    if a.phone:
        import socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("10.255.255.255", 1)); ip = s.getsockname()[0]
        except OSError:
            ip = "<this computer's IP>"
        print(f"On your phone (same Wi-Fi): http://{ip}:{a.port}")
    ThreadingHTTPServer((host, a.port), Handler).serve_forever()
