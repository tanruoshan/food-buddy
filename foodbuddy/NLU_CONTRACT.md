# Language layer: what the backend must provide (D-012, proposed)

The app talks to the language layer only through two functions in `nlu_mock.py`. Today they use keyword matching
(**mock**, also the planned evaluation baseline). A real LLM backend (e.g. GWDG Chat AI, OpenAI-compatible API) replaces
them by implementing the same two functions in a new module and changing one import in `foodbuddy/core.py`.

| Function | Called by | Input | Output (JSON-like dict) |
|---|---|---|---|
| `parse_profile(text)` | `POST /api/nlu/profile` (setup step "Tell me in your own words") | free text, ≤ 2,000 chars | `never`, `maybe`, `like`, `avoid` (lists of group keys such as `dairy`, `gluten`, `vegetarian`, or ingredient names), `limits` (`kcal` / `carbohydrates` / `fat` → number per 100 g), `pantry` (list), `understood` (short lines shown to the user), `engine` |
| `parse_turn(text, expecting)` | `POST /api/chat/say` (text field in the conversation) | free text ≤ 500 chars + what the last question was about: `goal`, `time`, `pantry`, `relax_unsure`, `relax_time`, `restock`, `recommend` | `intent` ∈ `answer` · `more` · `avoid_today` · `add_never` · `medical` · `unknown`; `value` (one of the options the policy offered, e.g. `30`, `at_hand`, `strict`, `time:0`); `items` (ingredients); `understood` (paraphrase shown as "Got it: …"); `engine` |

Rules the real model must keep (requirements 9 and 10):
1. Output only the fields above (use JSON mode / a JSON schema); unknown → `intent: "unknown"`, never a guess.
2. Never choose recipes, never answer whether something is safe, never relax a limit. Those stay with the rules and
   the policy. `medical` questions get the app's fixed reply.
3. Everything is a **suggestion**: setup items are confirmed by tapping; `add_never` triggers a yes/no question first.
4. Every call is logged in `nlu_log` (input, output, engine, what the user finally confirmed) → evaluation data.
5. If the user switches AI off (`user_settings.ai_consent = 0`) or the service fails, the app works with buttons only.

Evaluation (D-012): labelled test sentences; precision/recall per field; missed `never` items reported separately;
mock (keywords) vs. LLM; setup by typing vs. tapping (time, corrections).

## Voice input hook (11 Dec 2026; for Samantha, not built)

Mic buttons sit next to the ingredient field ("What have you got?") and the chat text field. They call
`startVoice(inputId, onDone)` in `index.html`, which today only shows "coming soon". To build it, replace that function:
put the recognised text into the input with id `inputId`, then call `onDone()` (`addHave` or `sayText`). The text then
takes exactly the same path as typed text, so **no backend change** is needed and logging stays the same
(`pantry_log` for ingredients, `nlu_log` + `dialogue_turns` 'say' for chat). Options: the browser's Web Speech API
(`SpeechRecognition`, needs Chrome/Edge or Safari; check privacy, since Chrome sends audio to Google) or a server-side
speech-to-text call. Set `VOICE.available = true` once it works. If voice should be logged separately (e.g. to compare
typed vs. spoken answers), add `"via": "voice"` to the request and propose it in `decisions.md` first.
