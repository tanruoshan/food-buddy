"""Food buddy: Flask entry point (RecSys26, University of Regensburg).

The deployment server imports `app` from this file (`from app import app`); locally run `python app.py`
and open http://localhost:5000. The conversation logic lives in foodbuddy/core.py.

Persistent data (the SQLite database) goes into RECSYS_DATA_DIR on the server and into ./data locally.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from foodbuddy import core

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("RECSYS_DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_PATH = Path(os.environ.get("FOODBUDDY_DB", DATA_DIR / "foodrec_demo.db"))

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("foodbuddy")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # API bodies are small JSON; no uploads

core.setup(DATABASE_PATH)  # creates tables and demo recipes on first start
log.info("Food buddy ready, database: %s", DATABASE_PATH)


def user_id(value) -> str:
    return str(value or "u_demo")[:40]


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/api/state")
def api_state():
    user = user_id(request.args.get("user"))
    c = core.con()
    try:
        core.db.add_user(c, user)
        return jsonify(core.state_payload(c, user))
    finally:
        c.close()


@app.get("/api/recipe")
def api_recipe():
    user = user_id(request.args.get("user"))
    c = core.con()
    try:
        return jsonify(core.recipe_detail(c, user, request.args.get("id", "")))
    finally:
        c.close()


@app.post("/api/<path:endpoint>")
def api_post(endpoint):
    req = request.get_json(silent=True) or {}
    user = user_id(req.get("user"))
    c = core.con()
    try:
        core.db.add_user(c, user)
        try:
            msgs = core.route(c, user, "/api/" + endpoint, req)
        except Exception as e:  # keep the demo running; show the error in the chat
            log.exception("POST /api/%s failed", endpoint)
            msgs = [dict(role="system", kind="info", text=f"Error: {e}")]
        return jsonify(messages=msgs, state=core.state_payload(c, user))
    finally:
        c.close()


if __name__ == "__main__":
    # Local development only; on the server Apache/mod_wsgi runs the app (debug stays off there).
    app.run(host="127.0.0.1", port=5000, debug=True)
