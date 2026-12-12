# Use cases and requirements

Status labels: **sent** = in the half-page proposal sent to Prof. Ludwig on 22 Nov 2026 (reviewed by Simon);
**proposed** = added by Ruo Shan afterwards, not yet agreed with Simon or the course. Nothing here has been approved by
the course yet.

## Use cases

| # | Use case | Status |
|---|---|---|
| UC1 | **Cooking with what is at hand.** You are at home with leftovers, or in the supermarket without an idea; you have 30 minutes and a carb limit. The assistant asks only what it needs, then suggests 1–3 fitting recipes. | sent; core |
| UC2 | **Something new, but enjoyable.** You are bored of your usual meals and get new dishes and ingredients that still match your taste, without repeating recent suggestions. | sent; core |
| UC3 | **Eating out in Regensburg.** Your recipe taste is transferred to nearby restaurants and cafés with matching cuisines. | sent; extension, not in the demo |

**Offers (proposed, demo only):** ingredients on offer nearby are used as a gentle signal in two ways.
In UC2 a new recipe ranks higher when its ingredients are on offer. In UC1 the assistant suggests restocking an
ingredient you usually have when it is on offer. It is not a general discount recommender.

## Requirements
The assistant will...

| # | Requirement | Status | In the demo |
|---|---|---|---|
| 1 | never break hard constraints (allergies, user-stated carb or calorie limits) | sent | One-time safety check (two Yes/No questions, then the EU's 14 allergens, single ingredients and diets); "never" items and limits filter recipes before anything else, the server re-checks before you cook, never offered for relaxing |
| 2 | learn which other preferences are soft and may be gently challenged, treating unclear ones as hard until confirmed | sent | "Not sure" counts as never; when it blocks everything, the assistant asks "strict, or just a dislike?" and remembers |
| 3 | ask as few questions as possible | sent | Goal comes from the home screen; then "what have you got?" (UC1 only) and "how much time?". Safety questions once per user. 5 taps from opening the app to cooking (Surprise me) |
| 4 | when nothing fits, propose relaxing one soft preference | sent | Asks about one "not sure" item or offers more time |
| 5 | explain each suggestion in one sentence | sent | Each card has one sentence with up to three reasons |
| 6 | keep variety over the week | sent | Recently chosen recipes are pushed down |
| 7 | adapt to the individual user over repeated sessions, starting from what works for most people | proposed | Cooking, swiping, optional "why not?" reasons, ingredient 👍 / 👎 and the "How was it?" faces adjust learned ingredient preferences |
| 8 | (optional) use ingredients on offer nearby as a soft signal (UC2 new recipe, UC1 restock) | proposed | Offers tab, restock nudges, offer reasons on cards |
| 9 | let you describe how you eat, and answer questions, **in your own words**; a language model turns the text into suggested profile entries or answers, which take effect **only after you confirm** | proposed (6 Dec) | built as a mock (keyword matching), see below |
| 10 | never let the language model enforce hard limits or decide whether to ask or recommend; without it (switched off, not allowed, offline) the app works fully with buttons | proposed (6 Dec) | built as a mock (keyword matching), see below |

## Interface (v2, proposed, 12 Dec)
- Mobile-first web app; can be added to a phone's home screen.
- No setup needed: Home offers **What can I make with…?** (UC1) and **Surprise me!** (UC2); UC3 shown as "later".
- First conversation: two Yes/No safety questions; the allergen and diet lists open only after a *Yes*.
- Recipes as a card deck: *Cook this* (one tap) shows the recipe; ♥ / swipe right saves to "Your yums"; ✕ / swipe left
  says no, with optional reasons and Undo; tap a card for ingredient 👍 / 👎 / 🚫.
- Home asks "How was it?" (five faces) on your next visit.
- Tabs: **Home**, **Pantry**, **Offers**, **Me** (allergies, diet, limits, likes, learned preferences, history; tap to
  change). The full setup wizard and the tour are optional, under *Me*.

## Limited LLM support (proposed 6 Dec; in the app as a mock; a real model needs the course's OK)
The language model only helps with **language**. Hard limits are still checked by fixed rules, and the decision
"ask another question or recommend now" stays with the dialogue policy (fixed script now, reinforcement learning later).

| Where | Planned change |
|---|---|
| Safety check | "Something not listed?": typed allergies become suggestions you tap to confirm (built) |
| Setup | New optional step: "Tell me in your own words how you eat" (or skip and tap). The next steps come pre-filled with *suggested* chips (sparkle) to confirm or change |
| "Must never eat" | Suggested *never* items stay unconfirmed (shown like "not sure") until you tap them, so a misread allergy is never applied silently |
| Conversation | "or type…" field under the answer buttons. If your text contains a new limit ("I'm allergic to nuts"), the assistant asks "Add tree nuts as never?" first |
| Me | "Describe yourself again"; each entry shows whether it was tapped, came from your text, or was learned |
| Consent | One switch "Use AI to understand what I type", with a note on which service processes the text |

Not planned for now: LLM-written explanations (they must match the reasons the system actually computed) and
LLM-simulated users.

How we would test it: labelled example sentences (e.g. "lactose intolerant, no coriander" → dairy *never*, coriander
*rather avoid*); how many extracted entries are right and how many are found, with missed *never* items reported
separately; a simple keyword matcher as baseline; setup by typing vs. by tapping (time, corrections).

Why this split (papers we rely on):
- Sanner et al., *Large Language Models are Competitive Near Cold-start Recommenders for Language- and Item-based
  Preferences*, RecSys 2023, https://doi.org/10.1145/3604915.3608845
- Radlinski et al., *On Natural Language User Profiles for Transparent and Scrutable Recommendation*, SIGIR 2022,
  https://doi.org/10.1145/3477495.3531873
- Austin et al., *Bayesian Optimization with LLM-Based Acquisition Functions for Natural Language Preference
  Elicitation*, RecSys 2024, https://arxiv.org/abs/2405.00981

## Evaluation plan (sent)
In simulation, the RL policy is compared with a fixed question script and a confidence-threshold rule: success rate,
number of turns, and constraint violations (must be zero).

## Questions we'd like input on
- Are the use cases the right ones? Anything missing for everyday cooking?
- Is the start quick enough? Are the two Yes/No safety questions clear? Is "tap once / twice" in the allergen list clear?
- Does the card deck (cook / save / no) feel natural? Are the optional "why not?" reasons worth a tap?
- Which reasons on the recipe cards are actually useful?
- Is the offer/restock idea helpful or distracting?
- Would you rather type a few sentences about how you eat, or tap chips? Would you trust the app to read allergies from text if it always asks you to confirm?
