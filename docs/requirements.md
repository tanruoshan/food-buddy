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
| 1 | never break hard constraints (allergies, user-stated carb or calorie limits) | sent | "Never" items and limits filter recipes before anything else; never offered for relaxing |
| 2 | learn which other preferences are soft and may be gently challenged, treating unclear ones as hard until confirmed | sent | "Not sure" counts as never; when it blocks everything, the assistant asks "strict, or just a dislike?" and remembers |
| 3 | ask as few questions as possible | sent | Goal comes from the home screen; usually only "how much time?" |
| 4 | when nothing fits, propose relaxing one soft preference | sent | Asks about one "not sure" item or offers more time |
| 5 | explain each suggestion in one sentence | sent | Each card has one sentence with up to three reasons |
| 6 | keep variety over the week | sent | Recently chosen recipes are pushed down |
| 7 | adapt to the individual user over repeated sessions, starting from what works for most people | proposed | Accepting, skipping and rating adjust learned ingredient preferences |
| 8 | (optional) use ingredients on offer nearby as a soft signal (UC2 new recipe, UC1 restock) | proposed | Offers tab, restock nudges, offer reasons on cards |

## Interface (v1, proposed)
- Mobile-first web app; can be added to a phone's home screen.
- First visit: welcome → profile setup in 5 steps (name, must never eat, likes and dislikes, optional nutrition
  limits per 100 g, pantry) → 5-step tour (skippable, can be replayed).
- Tabs: **Home** (UC1, UC2, UC3 "later", restock nudges), **Pantry**, **Offers**, **Me** (limits, likes, learned
  preferences, history and ratings, edit setup).
- Conversation screen: one question at a time, recipe cards with reason, accept / skip / show others.

## Evaluation plan (sent)
In simulation, the RL policy is compared with a fixed question script and a confidence-threshold rule: success rate,
number of turns, and constraint violations (must be zero).

## Questions we'd like input on
- Are the use cases the right ones? Anything missing for everyday cooking?
- Is the setup too long or too short? Is "tap once / twice" clear?
- Which reasons on the recipe cards are actually useful?
- Is the offer/restock idea helpful or distracting?
