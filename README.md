# Food buddy: a learning food counselling assistant

RecSys26 course project (Prof. Bernd Ludwig, University of Regensburg, winter term 2026/27).
Ruo Shan Tan and Simon Manzenberger.

> **Status (6 Dec 2026): early demo for feedback.** The interface works end to end, but the assistant behind it is still
> a fixed question script (our planned baseline). The reinforcement learning policy and the deep learning taste model
> come later. Recipes and offers in the demo are sample data. Comments and ideas are very welcome: open an issue or
> message Ruo Shan.

![Screens: welcome, setup, home, conversation](docs/screens.png)

## What it is
Deciding what to eat depends on taste, what is at hand, time and personal dietary limits. Food buddy gathers the
missing context in a short conversation, never breaks your limits, and suggests dishes you are likely to enjoy. Over time
it learns which of your preferences are strict and which are flexible.

The use cases and requirements are in **[docs/requirements.md](docs/requirements.md)**.
New (6 Dec, proposed): limited use of a language model so you can describe your eating habits in your own words. It is in
the app as a **mock** (simple keyword matching instead of a real model, labelled "AI · mock"). See *Limited LLM support*
in the requirements and [app/NLU_CONTRACT.md](app/NLU_CONTRACT.md) for what a real model backend must provide.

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
1. Go through the **setup** (about a minute) and the short **tour**.
2. **Cook with what I have:** answer the time question, look at the suggestions and why they were picked, accept one.
3. **Something new:** suggestions you haven't had yet; ingredients on offer are mentioned.
4. Mark something as **"not sure"** in the setup: when it blocks everything, the assistant asks whether it is really strict.
5. **Me:** rate what you "cooked" and see what the app learned from your choices.
6. **AI mock** (switch "Use AI to understand what I type" on in setup step 2 or under *Me*):
   - setup: type e.g. *"I'm lactose intolerant and hate coriander. I love broccoli and spicy food, and I'm trying to eat
     fewer carbs. I have eggs, rice and onions at home."* → *Understand my text* → confirm the suggestions in the next steps;
   - conversation: type *"half an hour, no fish today"*, *"show me something else"*, *"I'm allergic to nuts"* (asks before
     adding), or a health question (you get a fixed reply, no medical advice).
   The mock only knows a few phrases; that is expected.

![AI mock: free-text setup, suggestions to confirm, typed chat](docs/llm-mock.png)

Your entries are saved in `app/foodrec_demo.db` (created on first start, not in git). Delete it to start fresh, or use
*Me → Reset my data*.

## How it is built (short)
- `app/app.py`: small web server (Python standard library) and the conversation logic.
- `app/nlu_mock.py`: mock language layer (keyword matching); a real LLM would replace these two functions.
- `app/index.html`: the whole interface (mobile first). Icons: [Lucide](https://lucide.dev), ISC licence (`app/LICENSE-lucide.txt`).
- `db/`: SQLite database layer that the app needs to store what you enter. The full database design will be shared later.

Planned architecture: knowledge-based rules (hard limits) → deep learning taste model trained on the course's
AllRecipes ratings → reinforcement learning policy that decides each turn whether to ask, recommend or suggest relaxing
a preference, trained against simulated users.

## Not in this repository
Course material, the course's AllRecipes data and our internal notes stay out of git (see `.gitignore`).
