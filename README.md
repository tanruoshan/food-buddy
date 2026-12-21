# Food buddy: a learning food counselling assistant

RecSys26 course project (Prof. Bernd Ludwig, University of Regensburg, winter term 2026/27).
Ruo Shan Tan and Simon Manzenberger.

> **Status (12 Dec 2026): interface v2, ready for a first round of feedback.** No setup needed: start from
> "What can I make with…?" or "Surprise me!", answer two Yes/No safety questions, and swipe through recipe cards.
> The assistant behind it is still a fixed question script (our planned baseline); the reinforcement learning policy
> and the deep learning taste model come later. Recipes, steps and offers are **sample data** until the course's
> AllRecipes data is plugged in. Comments and ideas are very welcome: open an issue or message Ruo Shan.

![Screens: home, safety check, recipe card, recipe](docs/screens.png)

## What it is
Deciding what to eat depends on taste, what is at hand, time and personal dietary limits. Food buddy gathers the
missing context in a short conversation, never breaks your limits, and suggests dishes you are likely to enjoy. Over time
it learns which of your preferences are strict and which are flexible.

The use cases and requirements are in **[docs/requirements.md](docs/requirements.md)**.
Limited use of a language model (proposed): you can describe your eating habits or allergies in your own words. It is in
the app as a **mock** (simple keyword matching instead of a real model, labelled "AI · mock"), and anything it reads only
counts after you tap to confirm it. See *Limited LLM support* in the requirements and
[foodbuddy/NLU_CONTRACT.md](foodbuddy/NLU_CONTRACT.md) for what a real model backend must provide.

## Try the app

The app is a small [Flask](https://flask.palletsprojects.com) application, set up like the course's
RecSys26 template so it can be deployed on the university server. You need **Python 3.10 or newer**
(the server runs Python 3.14).

### On a laptop
```bash
git clone <this repository's URL>
cd <repository folder>
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Then open **http://localhost:5000** in your browser. Keep the terminal open while you use the app; press `Ctrl+C` to stop.
On Windows you may need `py` instead of `python`.

### On a phone
1. Start the app on your laptop with `flask --app app run --host 0.0.0.0`. Find your laptop's address
   (e.g. `ipconfig` on Windows) and use `http://<that address>:5000`.
2. Connect your phone to the **same Wi-Fi** as the laptop and open that address in the phone's browser.
   If Windows asks whether Python may use the network, allow it for private networks.
3. Optional: in the browser menu choose **Add to Home Screen**. It then opens full-screen with its own icon, like an app.

### On the university server
Deployed automatically from `main` to https://recsys.uni-regensburg.de/group98/ (university network or VPN).
The server imports `app` from `app.py` and sets `RECSYS_DATA_DIR`, where the database is kept. Only push tested,
working versions to `main`.

### What to try
1. **What can I make with…?** Answer the two safety questions (*No, No* if you eat everything; *Yes* opens the EU's
   14 allergens, single ingredients and diets), type or tap an ingredient, pick a time.
2. **Recipe cards:** *Cook this* accepts in one tap and shows the recipe; ♥ (or swipe right) saves it to "Your yums";
   ✕ (or swipe left) says no, with optional reasons and Undo. Tap a card to 👍 / 👎 / 🚫 single ingredients.
3. **Surprise me!** Dishes you haven't had yet; ingredients on offer are mentioned.
4. Open the app again later: Home asks **"How was it?"** with five faces, or *Didn't cook it*.
5. **Me:** tap an allergy, diet or limit to change it (*Not sure* / *Never*) or remove it; *+ Add* for new ones.
   The full setup wizard is still there but optional.
6. **AI mock** (switch on "Use AI to understand what I type" under *Me*; without it everything works with buttons):
   - safety check: *Yes* → *Something not listed?* → type e.g. *"lactose intolerant, maybe celery"* → tap the
     suggestions you want to keep;
   - conversation: type *"half an hour, no fish today"*, *"show me something else"*, *"I'm allergic to nuts"* (asks before
     adding), or a health question (you get a fixed reply, no medical advice);
   - full setup (under *Me*), step 2: describe how you eat → *Understand my text* → confirm in the next steps.
   The mock only knows a few phrases; that is expected. The mic buttons are placeholders for voice input.

![AI mock: free-text setup, safety check suggestions to confirm, typed chat](docs/llm-mock.png)

Your entries are saved in `data/foodrec_demo.db` locally, or in `RECSYS_DATA_DIR` on the server (created on first start, not in git). Delete it to start fresh, or use
*Me → Reset my data*.

## How it is built (short)
- `app.py`: Flask entry point (the object `app`): serves the page and the JSON API under `/api/...`.
- `foodbuddy/core.py`: the conversation logic and API handlers.
- `foodbuddy/nlu_mock.py`: mock language layer (keyword matching); a real LLM would replace these two functions.
- `templates/index.html`: the whole interface (mobile first). A mic button calls a stub, `startVoice()`, as the hook
  for voice input (Samantha). URLs come from Flask (`url_for`, `ROOT`), so the app works under `/group98/` too.
- `static/`: icons, app icon and web manifest. Icons: [Lucide](https://lucide.dev), ISC licence
  (`static/LICENSE-lucide.txt`).
- `db/`: SQLite database layer that stores everything you enter and every signal the app learns from (swipes, reasons,
  ingredient thumbs, ratings). The full database design will be shared later.

Planned architecture: knowledge-based rules (hard limits) → deep learning taste model trained on the course's
AllRecipes ratings → reinforcement learning policy that decides each turn whether to ask, recommend or suggest relaxing
a preference, trained against simulated users.

## Branches
- `main`: the app as described above.
- `bob-berry`: **Bob Berry**, our fly mascot (work in progress, not wired into the app yet). Open
  `app/mascot/buddy-fly-demo.html` on that branch to see the animations. Art: CC0 (see `app/mascot/README.md`).

## Not in this repository
Course material, the course's AllRecipes data and our internal notes stay out of git (see `.gitignore`).
