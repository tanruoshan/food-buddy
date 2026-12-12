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
[app/NLU_CONTRACT.md](app/NLU_CONTRACT.md) for what a real model backend must provide.

## Try the app

You need **Python 3.10 or newer**. Nothing else to install.

### On a laptop
```bash
git clone <this repository's URL>
cd <repository folder>/app
python app.py
```
Then open **http://localhost:8000** in your browser. Keep the terminal open while you use the app; press `Ctrl+C` to stop.
On Windows you may need `py app.py` instead of `python app.py`.

### On a phone
1. Start the app on your laptop with `python app.py --phone`. It prints an address like `http://192.168.1.23:8000`.
2. Connect your phone to the **same Wi-Fi** as the laptop and open that address in the phone's browser.
   If Windows asks whether Python may use the network, allow it for private networks.
3. Optional: in the browser menu choose **Add to Home Screen**. It then opens full-screen with its own icon, like an app.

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

Your entries are saved in `app/foodrec_demo.db` (created on first start, not in git). Delete it to start fresh, or use
*Me → Reset my data*.

## How it is built (short)
- `app/app.py`: small web server (Python standard library) and the conversation logic.
- `app/nlu_mock.py`: mock language layer (keyword matching); a real LLM would replace these two functions.
- `app/index.html`: the whole interface (mobile first). A mic button calls a stub, `startVoice()`, as the hook for voice
  input (Samantha). Icons: [Lucide](https://lucide.dev), ISC licence (`app/LICENSE-lucide.txt`).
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
