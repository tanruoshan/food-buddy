-- RecSys26 food counselling assistant: database backbone (draft v0, 5 Dec 2026, PROPOSED - see 02_Scoping/db-backbone-plan.md)
-- SQLite. One file, Python standard library, no server. Tables follow our design (D-002, D-004, D-008).
PRAGMA foreign_keys = ON;

-- Items: one row per recipe, columns as in the lab's all_recipe.csv (GRIPS notebook, 26 Oct 2026).
CREATE TABLE IF NOT EXISTS recipes (
    recipe_id       TEXT PRIMARY KEY,          -- Allrecipes URL, same format as in all_recipe_reviews.csv
    title           TEXT,
    kcal            REAL,                       -- per 100 g
    protein         REAL,
    carbohydrates   REAL,
    fat             REAL,
    duration        TEXT,
    preparation_steps TEXT,                     -- lab column is spelled 'preperation_steps'
    source          TEXT NOT NULL DEFAULT 'allrecipes'   -- 'allrecipes' | 'custom' (user's own recipe)
);

-- Ingredients as rows, so hard rules ("no peanuts") are a plain SQL filter.
CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id   TEXT NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    ingredient  TEXT NOT NULL,                  -- normalised lower-case name
    PRIMARY KEY (recipe_id, ingredient)
);
CREATE INDEX IF NOT EXISTS idx_ingredient ON recipe_ingredients(ingredient);

-- Users: lab reviewers, people using our interface, and simulated users for RL training.
CREATE TABLE IF NOT EXISTS users (
    user_id     TEXT PRIMARY KEY,               -- cook_id for lab users
    kind        TEXT NOT NULL CHECK (kind IN ('allrecipes','app','simulated')),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- User preferences and limits. One table for both, separated by 'strength' (D-004):
-- hard = never violated (allergy, medical limit); soft = preference that may be relaxed or learned.
CREATE TABLE IF NOT EXISTS user_constraints (
    constraint_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    strength    TEXT NOT NULL CHECK (strength IN ('hard','soft')),
    attribute   TEXT NOT NULL,                  -- 'ingredient' | 'kcal' | 'fat' | 'duration' | 'diet' ...
    operator    TEXT NOT NULL CHECK (operator IN ('exclude','include','<=','>=','prefer','avoid')),
    value       TEXT NOT NULL,                  -- e.g. 'peanut', '600', 'vegetarian'
    weight      REAL,                           -- soft only: strength of preference
    origin      TEXT NOT NULL CHECK (origin IN ('stated','learned','kb_default')),
    confidence  REAL,                           -- learned only
    updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- What the user has at home (use case 1: cooking with what is at hand).
CREATE TABLE IF NOT EXISTS pantry (
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient  TEXT NOT NULL,
    added_at    TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, ingredient)
);

-- Knowledge base: the hard nutrition rules, with their source (handbook p. 910, FSA Table 6 / WHO Table 7).
CREATE TABLE IF NOT EXISTS kb_rules (
    rule_id     TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    attribute   TEXT NOT NULL,
    operator    TEXT NOT NULL CHECK (operator IN ('<=','>=','<','>','between','exclude')),
    threshold   TEXT NOT NULL,
    unit        TEXT,
    source      TEXT NOT NULL                   -- citation, e.g. 'Handbook 3rd ed. p.910, Table 6 (FSA)'
);

-- User-item interactions: lab ratings and feedback given in our interface.
CREATE TABLE IF NOT EXISTS interactions (
    interaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    recipe_id   TEXT NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    type        TEXT NOT NULL CHECK (type IN ('rating','accept','reject','cooked','view')),  -- 'view' = recipe card opened (written since 11 Dec)
    value       REAL,                           -- rating 1-5; NULL for accept/reject/view
    session_id  INTEGER REFERENCES dialogue_sessions(session_id),
    ts          TEXT NOT NULL DEFAULT (datetime('now')),
    source      TEXT NOT NULL DEFAULT 'app'     -- 'allrecipes' | 'app' | 'simulator'
);
CREATE INDEX IF NOT EXISTS idx_inter_user ON interactions(user_id);

-- Dialogue logs: what the RL policy is trained and evaluated on (D-008).
CREATE TABLE IF NOT EXISTS dialogue_sessions (
    session_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    policy      TEXT NOT NULL CHECK (policy IN ('script','confidence_rule','rl','random')),
    started_at  TEXT NOT NULL DEFAULT (datetime('now')),
    ended_at    TEXT,
    outcome     TEXT CHECK (outcome IN ('accepted','abandoned','no_match') OR outcome IS NULL)
);

CREATE TABLE IF NOT EXISTS dialogue_turns (
    session_id  INTEGER NOT NULL REFERENCES dialogue_sessions(session_id) ON DELETE CASCADE,
    turn_no     INTEGER NOT NULL,
    actor       TEXT NOT NULL CHECK (actor IN ('system','user')),
    action      TEXT NOT NULL,                  -- system: ask | recommend | relax ; user: answer | accept | reject | quit
                                                -- + (11 Dec, D-013/D-014 proposed) user: critique | ingredient_feedback | swipe_right | undo | say
    attribute   TEXT,                           -- e.g. 'cuisine' for ask(cuisine)
    payload     TEXT,                           -- JSON: question text, recipe ids shown, user answer
    action_prob REAL,                           -- probability the policy gave this action; needed for off-policy evaluation
    reward      REAL,
    ts          TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (session_id, turn_no)
);

-- Added 6 Dec 2026 (D-006 update, proposed): pantry history and weekly offers for the demo.
-- Pantry history: lets us tell which ingredients a user USUALLY has (for restock suggestions, UC1).
CREATE TABLE IF NOT EXISTS pantry_log (
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    ingredient  TEXT NOT NULL,
    action      TEXT NOT NULL CHECK (action IN ('add','remove')),
    ts          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Weekly offers near the user. Demo: a small hand-made snapshot, never scraped (aggregator terms, see D-006).
CREATE TABLE IF NOT EXISTS offers (
    offer_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    store       TEXT NOT NULL,
    ingredient  TEXT NOT NULL,                  -- matched to recipe_ingredients by name
    product     TEXT,
    price_eur   REAL,
    valid_from  TEXT,
    valid_to    TEXT,
    source      TEXT NOT NULL DEFAULT 'demo'    -- 'demo' = invented for the interface demo
);
CREATE INDEX IF NOT EXISTS idx_offer_ingredient ON offers(ingredient);

-- Added 6 Dec 2026 (interface v1, proposed): display name and onboarding progress for the app.
CREATE TABLE IF NOT EXISTS user_profile (
    user_id       TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
    display_name  TEXT,
    onboarded_at  TEXT,                         -- profile setup finished
    tour_done_at  TEXT                          -- first-time app tour finished or skipped
);

-- Added 6 Dec 2026 (D-012 mock, proposed): settings, provenance of profile entries, and a log of the language layer.
CREATE TABLE IF NOT EXISTS user_settings (
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    key         TEXT NOT NULL,                  -- e.g. 'ai_consent'
    value       TEXT,
    PRIMARY KEY (user_id, key)
);
CREATE TABLE IF NOT EXISTS constraint_source (
    constraint_id INTEGER PRIMARY KEY REFERENCES user_constraints(constraint_id) ON DELETE CASCADE,
    source      TEXT NOT NULL CHECK (source IN ('tapped','text','chat')),
    source_text TEXT
);
-- Every call of the language layer (mock or LLM): input, output, engine. Becomes the evaluation data for D-012.
CREATE TABLE IF NOT EXISTS nlu_log (
    nlu_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     TEXT,
    context     TEXT NOT NULL,                  -- 'profile' | 'turn:<expecting>'
    input_text  TEXT NOT NULL,
    output      TEXT NOT NULL,                  -- JSON
    engine      TEXT NOT NULL,                  -- 'mock-keywords' | model name
    confirmed   TEXT,                           -- what the user finally accepted (JSON), filled later
    ts          TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Added 11 Dec 2026 (D-016, proposed; UX review): what happened after an accepted recipe besides a rating.
-- Separate table because interactions.type has a CHECK constraint that existing databases can't change in place.
CREATE TABLE IF NOT EXISTS cook_outcomes (
    user_id     TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    recipe_id   TEXT NOT NULL REFERENCES recipes(recipe_id) ON DELETE CASCADE,
    outcome     TEXT NOT NULL CHECK (outcome IN ('not_cooked')),
    accepted_at TEXT,                           -- ts of the accept it answers
    ts          TEXT NOT NULL DEFAULT (datetime('now'))
);
