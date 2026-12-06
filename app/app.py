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

# Knowledge base for the setup screen: a limit like "dairy" stands for several ingredient names.
# DEMO ONLY, incomplete: a real allergen list needs the 14 EU allergens (Regulation (EU) 1169/2011, Annex II)
# and proper ingredient normalisation.
GROUPS = {
    "peanut": ["peanut"],
    "tree nuts": ["almond", "walnut", "hazelnut", "cashew", "pistachio", "pecan"],
    "dairy": ["milk", "cheese", "butter", "yogurt", "cream", "feta", "parmesan", "cheddar"],
    "egg": ["egg"],
    "gluten": ["flour", "pasta", "noodle", "bread", "tortilla", "gnocchi", "wheat"],
    "fish": ["fish", "salmon", "tuna", "cod"],
    "shellfish": ["shrimp", "prawn", "mussel", "crab", "lobster"],
    "soy": ["soy", "tofu"],
    "sesame": ["sesame", "tahini"],
    "meat": ["chicken", "beef", "pork", "bacon", "ham", "lamb", "sausage", "turkey"],
}
GROUPS["vegetarian"] = GROUPS["meat"] + GROUPS["fish"] + GROUPS["shellfish"]
GROUPS["vegan"] = GROUPS["vegetarian"] + GROUPS["dairy"] + GROUPS["egg"] + ["honey"]


def terms(value: str) -> list[str]:
    return GROUPS.get(value, [value])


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
    if c.execute("SELECT COUNT(*) FROM offers").fetchone()[0] == 0:
        c.executemany("INSERT INTO offers (store, ingredient, product, price_eur, source) VALUES (?,?,?,?,'demo')",
                      demo_data.OFFERS)
        c.commit()
    c.close()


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
            share = len(r["ings"] & have) / max(len(r["ings"]), 1)
            score += 3 * share
            n_have = len(r["ings"] & have)
            if n_have == len(r["ings"]):
                why.append(f"uses only ingredients from your pantry")
            elif n_have:
                why.append(f"uses {n_have} of its {len(r['ings'])} ingredients from your pantry")
        else:
            new_ings = r["ings"] - known
            score += 0.3 * len(new_ings)
            avoided = {k["value"] for k in soft if k["operator"] == "avoid" or (k["weight"] or 0) < 0}
            nice_new = sorted(i for i in new_ings if not any(a in i for a in avoided))
            why.append("new for you" + (f" (first time with {nice_new[0]})" if nice_new else ""))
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
    return dict(role="system", kind=action, text=text, **payload)


def next_system_turn(c, user, sid):
    """Ask only what is missing (req. 3), then recommend; relax one soft limit if nothing fits (req. 4)."""
    st = SESSIONS[sid]
    if st["goal"] is None:
        return [system(c, sid, "ask", "What would help right now?", "goal", options=[
            dict(label="Cook with what I have", value="at_hand"), dict(label="Something new", value="new")])]
    if st["goal"] == "at_hand" and not pantry(c, user) and not st.get("asked_pantry"):
        st["asked_pantry"] = True
        return [system(c, sid, "ask", "Your pantry is empty. Add a few things you have at home, so I can use them.",
                       "pantry", options=[dict(label="Open my pantry", value="nav:pantry"),
                                          dict(label="Continue anyway", value="continue")])]
    if st["max_minutes"] is None:
        return [system(c, sid, "ask", "How much time do you have?", "time", options=[
            dict(label=f"{m} min" if m else "No limit", value=str(m)) for m in TIME_OPTIONS])]

    ranked, blocked, cons = rank(c, user, st)
    if ranked:
        top = ranked[:3]
        st["shown"].update(r["id"] for _, r, _ in top)
        recs = [dict(id=r["id"], title=r["title"], minutes=r["minutes"], kcal=r["kcal"], fat=fsa_fat(r["fat"]),
                     why=sentence(why)) for _, r, why in top]
        msgs = [system(c, sid, "recommend", "Here is what I suggest:", recipes=recs)]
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
    unsure = [(n, by_id[k]) for k, n in blocked.items() if k != "time" and (by_id[k]["confidence"] or 1) < 1]
    if unsure:
        n, k = max(unsure, key=lambda x: x[0])
        st["pending"] = k["id"]
        return [system(c, sid, "relax", f"Nothing fits right now. Is '{k['value']}' a strict no for you, "
                       "or just something you'd rather avoid?", k["attribute"], constraint_id=k["id"], options=[
                           dict(label="Strict, never", value="strict"),
                           dict(label="Just a dislike", value="dislike")])]
    # 2) the session's time limit is soft: offer one relaxation (req. 4)
    if blocked.get("time") and st["max_minutes"]:
        return [system(c, sid, "relax", f"Nothing fits in {st['max_minutes']} minutes. Allow more time?", "time",
                       options=[dict(label="Yes, any time", value="time:0"),
                                dict(label="No, stop here", value="stop")])]
    # 3) confirmed hard limits are never relaxed (req. 1)
    db.end_session(c, sid, "no_match")
    return [system(c, sid, "info", "I can't find a recipe that respects all your strict limits. "
                   "Try adding pantry items or changing a soft preference.")]


def handle_answer(c, user, sid, value):
    st = SESSIONS[sid]
    out = []
    db.log_turn(c, sid, "user", "answer", payload=dict(value=value))
    if value in ("at_hand", "new"):
        st["goal"] = value
    elif value == "continue":
        pass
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


def profile(c, user):
    row = c.execute("SELECT display_name, onboarded_at, tour_done_at FROM user_profile WHERE user_id=?",
                    (user,)).fetchone()
    return dict(name=row[0] if row else None, onboarded=bool(row and row[1]), tour_done=bool(row and row[2]))


def save_setup(c, user, req):
    """Profile setup wizard: replaces the user's STATED limits and preferences (learned ones are kept)."""
    c.execute("DELETE FROM user_constraints WHERE user_id=? AND origin='stated'", (user,))
    from_text, src_text = set(req.get("from_text", [])), req.get("source_text")

    def add(v, *args, **kw):
        cid = db.add_constraint(c, user, *args, **kw)
        c.execute("INSERT OR REPLACE INTO constraint_source VALUES (?,?,?)",
                  (cid, "text" if v in from_text else "tapped", src_text if v in from_text else None))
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
            db.add_constraint(c, user, strength, attr, op, str(req["value"]).strip().lower(),
                              weight=1.0 if strength == "soft" else None, origin="stated",
                              confidence={"strict": 1.0, "unsure": 0.5}.get(kind, 1.0))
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
            db.log_turn(c, sid, "user", "accept" if accept else "reject", payload=dict(recipe_id=rid),
                        reward=1.0 if accept else 0.0)
            db.log_feedback(c, user, rid, "accept" if accept else "reject", session_id=sid)
            adapt(c, user, rid, 0.2 if accept else -0.1)
            if accept:
                db.end_session(c, sid, "accepted")
                SESSIONS.pop(sid, None)
                return [dict(role="system", kind="info", text="Enjoy! Rate it under 'My history' once you've cooked it.")]
            return [dict(role="system", kind="info", text="Noted.")]
        if p == "/api/more":
            sid = int(req["session"])
            if sid not in SESSIONS:
                return []
            db.log_turn(c, sid, "user", "reject", payload=dict(value="none of these"), reward=0.0)
            return next_system_turn(c, user, sid)
        if p == "/api/rate":
            rating = max(1, min(5, int(req["rating"])))
            db.log_feedback(c, user, req["recipe_id"], "cooked", value=rating)
            adapt(c, user, req["recipe_id"], 0.1 * (rating - 3))
            return []
        if p == "/api/reset":  # demo convenience: wipe this user's data
            for t in ["dialogue_turns WHERE session_id IN (SELECT session_id FROM dialogue_sessions WHERE user_id=?)",
                      "interactions WHERE user_id=?", "dialogue_sessions WHERE user_id=?",
                      "user_constraints WHERE user_id=?", "pantry WHERE user_id=?", "pantry_log WHERE user_id=?",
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
