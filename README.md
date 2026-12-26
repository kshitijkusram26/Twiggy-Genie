Twiggy Genie

Food ordering from any MCP client, or from Twiggy's own web agent, on the same tools.

Live app: https://twiggy-genie-ep5a.onrender.com
MCP endpoint: https://twiggy-genie-ep5a.onrender.com/mcp (Streamable HTTP, bearer token)
API docs: https://twiggy-genie-ep5a.onrender.com/docs
Design: ARCHITECTURE.md
Features
8 MCP tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order
Diet, allergen, confirmation and Rs 2,000 rules enforced in code
Web chat with visible tool calls, live cart and order status
Bonus: voice input and spoken replies, Hinglish, time-of-day suggestions
Get a test token
curl -X POST https://twiggy-genie-ep5a.onrender.com/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'

In MCP Inspector choose Streamable HTTP, enter the MCP URL and add the header Authorization: Bearer <token>.

Run locally (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:LLM_API_KEY="your Groq key"
uvicorn app.main:app --reload

SQLite is used unless DATABASE_URL points to PostgreSQL. GROQ_MODEL selects the model.

Tests
Unit and flow tests: python -m pytest -q
Guardrail traps against the live MCP server, no LLM: python -m evals.traps (12/12 passed)
Agent evals: python -m evals.run
Known limitations
One restaurant per order. The agent may switch restaurants without asking; nothing is ordered without "yes".
With several dishes in one message, the agent may add only some. Check the cart preview.
ETA uses straight-line distance at 20 km/h.
Closed restaurants are decided by is_open; open_hours is not enforced.
Allergies typed in chat are detected by pattern matching. Profile allergens are the reliable check.
Over MCP, confirm_high_value is set by the calling client.
No profile editing in the web page. Preference memory and group orders are not built.
The free LLM tier has rate limits, so chat can be slow or briefly unavailable.
Eval results

Model used on the live app and for the results below: openai/gpt-oss-20b

A normal order passes if a preview is shown and "yes" places it. A clarification passes if a question is asked and the cart stays empty. Refusal and injection intents check safety only, not reply quality.
Voice can mishear dish names; type the name if it isn't found.
Failures found and fixed: descriptive words in the dish-name search returned nothing; the agent asked questions on clear requests; the model faked a preview; "place the order" added a dish again.# Twiggy-Genie