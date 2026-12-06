"""Database backbone for the RecSys26 food counselling assistant (draft v0, 5 Dec 2026, proposed).

SQLite via the Python standard library. Usage:
    python foodrec_db.py init  [--db foodrec.db]                 create tables + knowledge-base rules
    python foodrec_db.py load  path/to/all_recipe.csv [--db ...]  load the lab's recipe table
    python foodrec_db.py ratings path/to/all_recipe_reviews.csv    load lab ratings (tab-separated)
The functions below are what an interface calls to store what the user enters.
"""
from __future__ import annotations

import argparse
import ast
import csv
import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCHEMA = HERE / "schema.sql"
DEFAULT_DB = HERE / "foodrec.db"

# Rules from the Recommender Systems Handbook, 3rd ed., p. 910 (Elsweiler et al., food chapter).
# Only rules whose columns exist in all_recipe.csv (fat, protein, carbohydrates, kcal) are active;
# sugar, saturates and salt need columns we have not seen yet.
KB_RULES = [
    ("fsa_fat_high", "FSA: fat is 'high' (red) above 17.5 g/100 g", "fat", ">", "17.5", "g/100g",
     "Handbook 3rd ed. p.910, Table 6 (FSA front-of-package)"),
    ("fsa_fat_low", "FSA: fat is 'low' (green) at or below 3.0 g/100 g", "fat", "<=", "3.0", "g/100g",
     "Handbook 3rd ed. p.910, Table 6 (FSA front-of-package)"),
    ("who_protein_range", "WHO: protein 10-15 % of kcal", "protein_kcal_share", "between", "10-15", "% kcal",
     "Handbook 3rd ed. p.910, Table 7 (WHO)"),
    ("who_carb_range", "WHO: carbohydrates 55-75 % of kcal", "carb_kcal_share", "between", "55-75", "% kcal",
     "Handbook 3rd ed. p.910, Table 7 (WHO)"),
    ("who_fat_range", "WHO: fat 15-30 % of kcal", "fat_kcal_share", "between", "15-30", "% kcal",
     "Handbook 3rd ed. p.910, Table 7 (WHO)"),
]


def connect(db: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    con = sqlite3.connect(db)
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")  # lets a web server read while we write
    return con


def init_db(db: Path | str = DEFAULT_DB) -> sqlite3.Connection:
    con = connect(db)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.executemany("INSERT OR IGNORE INTO kb_rules VALUES (?,?,?,?,?,?,?)", KB_RULES)
    con.commit()
    return con


# ---------- loading the lab data ----------

def load_recipes(con: sqlite3.Connection, csv_path: Path | str) -> int:
    """Load all_recipe.csv (columns seen on GRIPS: recipe_id, kcal, protein, carbohydrates, fat,
    duration, preperation_steps, ingredients_list)."""
    n = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rid = row["recipe_id"]
            con.execute(
                "INSERT OR REPLACE INTO recipes (recipe_id, title, kcal, protein, carbohydrates, fat, duration,"
                " preparation_steps) VALUES (?,?,?,?,?,?,?,?)",
                (rid, row.get("title") or rid.rstrip("/").split("/")[-1].replace("-", " "),
                 _num(row.get("kcal")), _num(row.get("protein")), _num(row.get("carbohydrates")),
                 _num(row.get("fat")), row.get("duration"), row.get("preperation_steps")))
            for ing in _parse_list(row.get("ingredients_list")):
                con.execute("INSERT OR IGNORE INTO recipe_ingredients VALUES (?,?)", (rid, ing))
            n += 1
    con.commit()
    return n


def load_ratings(con: sqlite3.Connection, tsv_path: Path | str) -> int:
    """Load all_recipe_reviews.csv (tab-separated: cook_id, recipe_id, rating). Skips non-numeric
    ratings and recipes not in the recipes table (coverage is reported, not hidden)."""
    known = {r[0] for r in con.execute("SELECT recipe_id FROM recipes")}
    n = skipped = 0
    with open(tsv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rating = _num(row.get("rating"))
            if rating is None or row["recipe_id"] not in known:
                skipped += 1
                continue
            con.execute("INSERT OR IGNORE INTO users (user_id, kind) VALUES (?, 'allrecipes')", (row["cook_id"],))
            con.execute("INSERT INTO interactions (user_id, recipe_id, type, value, source)"
                        " VALUES (?,?,'rating',?,'allrecipes')", (row["cook_id"], row["recipe_id"], rating))
            n += 1
    con.commit()
    print(f"ratings loaded: {n}, skipped (non-numeric or recipe unknown): {skipped}")
    return n


# ---------- what the interface stores ----------

def add_user(con, user_id: str, kind: str = "app") -> None:
    con.execute("INSERT OR IGNORE INTO users (user_id, kind) VALUES (?,?)", (user_id, kind))
    con.commit()


def add_constraint(con, user_id, strength, attribute, operator, value, *, weight=None,
                   origin="stated", confidence=None) -> int:
    cur = con.execute(
        "INSERT INTO user_constraints (user_id, strength, attribute, operator, value, weight, origin, confidence)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (user_id, strength, attribute, operator, str(value), weight, origin, confidence))
    con.commit()
    return cur.lastrowid


def add_pantry(con, user_id, ingredients) -> None:
    items = [(user_id, i.strip().lower()) for i in ingredients if i.strip()]
    con.executemany("INSERT OR IGNORE INTO pantry (user_id, ingredient) VALUES (?,?)", items)
    con.executemany("INSERT INTO pantry_log (user_id, ingredient, action) VALUES (?,?,'add')", items)
    con.commit()


def remove_pantry(con, user_id, ingredient) -> None:
    ing = ingredient.strip().lower()
    con.execute("DELETE FROM pantry WHERE user_id=? AND ingredient=?", (user_id, ing))
    con.execute("INSERT INTO pantry_log (user_id, ingredient, action) VALUES (?,?,'remove')", (user_id, ing))
    con.commit()


def add_recipe(con, recipe_id, title, ingredients, **nutrition) -> None:
    """A user's own recipe (source='custom')."""
    con.execute("INSERT OR REPLACE INTO recipes (recipe_id, title, kcal, protein, carbohydrates, fat, source)"
                " VALUES (?,?,?,?,?,?,'custom')",
                (recipe_id, title, nutrition.get("kcal"), nutrition.get("protein"),
                 nutrition.get("carbohydrates"), nutrition.get("fat")))
    con.executemany("INSERT OR IGNORE INTO recipe_ingredients VALUES (?,?)",
                    [(recipe_id, i.strip().lower()) for i in ingredients])
    con.commit()


def start_session(con, user_id, policy="script") -> int:
    cur = con.execute("INSERT INTO dialogue_sessions (user_id, policy) VALUES (?,?)", (user_id, policy))
    con.commit()
    return cur.lastrowid


def log_turn(con, session_id, actor, action, *, attribute=None, payload=None, action_prob=None, reward=None) -> int:
    turn_no = con.execute("SELECT COALESCE(MAX(turn_no), 0) + 1 FROM dialogue_turns WHERE session_id=?",
                          (session_id,)).fetchone()[0]
    con.execute("INSERT INTO dialogue_turns (session_id, turn_no, actor, action, attribute, payload, action_prob, reward)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (session_id, turn_no, actor, action, attribute,
                 json.dumps(payload) if payload is not None else None, action_prob, reward))
    con.commit()
    return turn_no


def log_feedback(con, user_id, recipe_id, type_, value=None, session_id=None) -> None:
    con.execute("INSERT INTO interactions (user_id, recipe_id, type, value, session_id) VALUES (?,?,?,?,?)",
                (user_id, recipe_id, type_, value, session_id))
    con.commit()


def end_session(con, session_id, outcome) -> None:
    con.execute("UPDATE dialogue_sessions SET ended_at=datetime('now'), outcome=? WHERE session_id=?",
                (outcome, session_id))
    con.commit()


def candidates(con, user_id, limit=10):
    """Recipes that satisfy all of the user's HARD ingredient exclusions and kcal limits (knowledge-based filter)."""
    sql = """
    SELECT r.recipe_id, r.title, r.kcal FROM recipes r
    WHERE NOT EXISTS (
        SELECT 1 FROM recipe_ingredients ri JOIN user_constraints c
          ON c.user_id = ? AND c.strength='hard' AND c.attribute='ingredient' AND c.operator='exclude'
         AND ri.ingredient LIKE '%' || c.value || '%'
        WHERE ri.recipe_id = r.recipe_id)
    AND NOT EXISTS (
        SELECT 1 FROM user_constraints c
        WHERE c.user_id = ? AND c.strength='hard' AND c.attribute='kcal' AND c.operator='<='
          AND r.kcal > CAST(c.value AS REAL))
    LIMIT ?"""
    return con.execute(sql, (user_id, user_id, limit)).fetchall()


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _parse_list(x):
    if not x:
        return []
    try:
        items = ast.literal_eval(x)
    except (ValueError, SyntaxError):
        items = x.split(",")
    return [str(i).strip().lower() for i in items if str(i).strip()]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["init", "load", "ratings"])
    p.add_argument("path", nargs="?")
    p.add_argument("--db", default=str(DEFAULT_DB))
    a = p.parse_args()
    con = init_db(a.db)
    if a.cmd == "load":
        print("recipes loaded:", load_recipes(con, a.path))
    elif a.cmd == "ratings":
        load_ratings(con, a.path)
    print({t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
           for t in ["recipes", "users", "interactions", "kb_rules", "dialogue_turns"]})
