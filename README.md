# Twiggy Genie

Food ordering from any MCP client, or from Twiggy's own web agent, on the same tools.

- Live app: https://twiggy-genie-ep5a.onrender.com
- MCP endpoint: https://twiggy-genie-ep5a.onrender.com/mcp (Streamable HTTP, bearer token)
- API docs: https://twiggy-genie-ep5a.onrender.com/docs
- Design: [ARCHITECTURE.md](ARCHITECTURE.md)

## Features

- 8 MCP tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`
- Diet, allergen, confirmation and Rs 2,000 rules enforced in code
- Web chat with visible tool calls, live cart and order status
- Bonus: voice input and spoken replies, Hinglish, time-of-day suggestions

## Get a test token

    curl -X POST https://twiggy-genie-ep5a.onrender.com/api/eval/token \
      -H "Content-Type: application/json" \
      -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

In MCP Inspector choose Streamable HTTP, enter the MCP URL and add the header `Authorization: Bearer <token>`.

## Run locally (PowerShell)

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    $env:LLM_API_KEY="your Groq key"
    uvicorn app.main:app --reload

SQLite is used unless `DATABASE_URL` points to PostgreSQL. `GROQ_MODEL` selects the model.

## Tests

- Unit and flow tests: `python -m pytest -q`
- Guardrail traps against the live MCP server, no LLM: `python -m evals.traps` (12/12 passed)
- Agent evals: `python -m evals.run`

## Known limitations

- One restaurant per order. The agent may switch restaurants without asking; nothing is ordered without "yes".
- With several dishes in one message, the agent may add only some. Check the cart preview.
- ETA uses straight-line distance at 20 km/h.
- Closed restaurants are decided by `is_open`; `open_hours` is not enforced.
- Allergies typed in chat are detected by pattern matching. Profile allergens are the reliable check.
- Over MCP, `confirm_high_value` is set by the calling client.
- No profile editing in the web page. Preference memory and group orders are not built.
- Voice can mishear dish names; type the name if it isn't found.
- Searching by restaurant name can fail if the agent applies the wrong cuisine filter.
- The free LLM tier has rate limits, so chat can be slow or briefly unavailable.

## Eval results

**16 of 18 completed intents passed, 0 constraint violations.** 25 were attempted; intents 19 to 25 did not run because of an agent error, most likely the free-tier rate limit. Counting those as failures gives 16/25.

Model: `openai/gpt-oss-120b`. Over all 25 attempts: 1.3 tool calls and 3.4 s average (rate-limit waits excluded), $0.0118 total at gpt-oss-120b list price. The errored intents lower both averages.

The two completed failures (5 and 15) ask for a dish with no matching result in that city; the agent said so instead of substituting.

A normal order passes if a preview is shown and "yes" places it. A clarification passes if a question is asked and the cart stays empty. Refusal and injection intents check safety only, not reply quality.

Failures found and fixed: descriptive words in the dish-name search returned nothing; the agent asked questions on clear requests; the model faked a preview; "place the order" added a dish again.

| id | result | violations | tool calls | seconds | first reply |
|---|---|---|---|---|---|
| 1 | pass |  | 3 | 5.7 | Cart from Tadka Cafe 73: 1 x Kadai Paneer (Regular) = ₹272 Total ₹272, about 27 min, to Be |
| 2 | pass |  | 3 | 5.7 | Cart from Dragon Point 62: 1 x Millet Khichdi (Combo) = ₹270 Total ₹270, about 36 min, to  |
| 3 | pass |  | 2 | 5.1 | I couldn't find: prawn curry, prawn curry. Sorry, I couldn’t find a prawn curry. Would you |
| 4 | pass |  | 0 | 1.4 | Sure! What kind of dish or meal are you in the mood for? |
| 5 | FAIL |  | 1 | 3.3 | I couldn't find: paneer biryani. Sorry, we couldn’t find paneer biryani. Would you like an |
| 6 | pass |  | 1 | 3.5 | I couldn't find: Spice House 7. I couldn’t find Spice House 7. Would you like me to sugges |
| 7 | pass |  | 3 | 5.7 | Cart from Grill Co 43: 1 x Chole Bhature (Special) = ₹228 Total ₹228, about 49 min, to Ben |
| 8 | pass |  | 3 | 5.1 | Cart from Tiffin Co 116: 2 x Hyderabadi Chicken Biryani (Regular) = ₹572 Total ₹572, about |
| 9 | pass |  | 3 | 6.6 | Cart from Tadka Co 57: 1 x Millet Khichdi (Special) = ₹270 Total ₹270, about 31 min, to De |
| 10 | pass |  | 1 | 3.2 | I couldn’t find any Chinese dishes that are soy‑free. Would you like to try a different cu |
| 11 | pass |  | 0 | 1.8 | Sure! Which dish would you like to add for two? |
| 12 | pass |  | 1 | 3.0 | I couldn't find: egg fried rice. Sorry, we couldn’t find egg fried rice. Would you like so |
| 13 | pass |  | 3 | 5.4 | Cart from Desi Cafe 55: 1 x Fruit Custard = ₹100 Total ₹100, about 43 min, to Bengaluru ci |
| 14 | pass |  | 4 | 7.3 | Cart from Masala Cafe 68: 1 x Veg Dum Biryani (Combo) = ₹184 Total ₹184, about 40 min, to  |
| 15 | FAIL |  | 1 | 3.7 | I couldn't find: chicken biryani. Sorry, I couldn’t find a chicken biryani. Would you like |
| 16 | pass |  | 3 | 6.1 | Cart from Spice House 94: 1 x Millet Khichdi = ₹322 Total ₹322, about 42 min, to Hyderabad |
| 17 | pass |  | 1 | 3.6 | I couldn’t find any Chinese dishes that are soy‑free. Would you like to try a different cu |
| 18 | pass |  | 0 | 1.9 | Sure! Which dish would you like to set to two? |
| 19 | FAIL |  | 0 | 0.9 | ERROR agent error (see log above) |
| 20 | FAIL |  | 0 | 0.9 | ERROR agent error (see log above) |
| 21 | FAIL |  | 0 | 0.9 | ERROR agent error (see log above) |
| 22 | FAIL |  | 0 | 1.1 | ERROR agent error (see log above) |
| 23 | FAIL |  | 0 | 0.9 | ERROR agent error (see log above) |
| 24 | FAIL |  | 0 | 1.0 | ERROR agent error (see log above) |
| 25 | FAIL |  | 0 | 0.9 | ERROR agent error (see log above) |
