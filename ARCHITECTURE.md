# Architecture

One FastAPI service, PostgreSQL (Neon), deployed on Render.

```mermaid
flowchart TD
  UI[Web UI] -->|/api/chat| Agent[Genie agent]
  Agent --> LLM[Groq gpt-oss]
  UI -->|audio| STT[Groq Whisper]
  Agent -->|bearer token| MCP["/mcp"]
  Client[External MCP client] --> MCP
  UI --> REST[REST API]
  MCP --> Rules[services.py, orders.py, rules.py]
  REST --> Rules
  Rules --> DB[(PostgreSQL)]
```

## Decisions

- **One rules layer.** REST, MCP and the agent use the same functions, so no path skips diet or allergen checks.
- **Confirmation id in code.** `place_order` checks that the id exists, belongs to the user, is unused and unexpired, and that the cart still matches the preview.
- **The model cannot order.** The agent's model is not given `place_order` or `preview_order`. Code shows the preview and places the order only on a clear "yes", twice above Rs 2,000.
- **Ask or act.** The model asks one question only when there is nothing to search for.
- **Injection defence.** Restaurant descriptions are never returned by any tool.
- **Auth.** Passwords are hashed with scrypt. Only token hashes are stored. No tool accepts a user id.
- **Order simulator.** Status is derived from the order's age, so it survives restarts.
- **Stateless MCP.** No session is held in memory.
- **Checkout without the model.** Phrases like "place the order" show the preview from code.
- **Voice.** The browser records audio, Whisper transcribes it, and the text goes through the same chat path and guardrails.
