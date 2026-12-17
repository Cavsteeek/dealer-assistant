# Dealer Assistant

A chat API for car dealers. Ask things like *"Which cars in stock are under ₦5m?"* and it answers from a real Postgres inventory by calling tools. Built to compare three ways of putting an LLM behind an API.

**Stack:** FastAPI, Postgres (Docker), Google Gemini (free tier), plain SQL via psycopg.

## The three patterns

| | Who controls the flow? | LLM calls | Good at | Weak at |
|---|---|---|---|---|
| **Workflow** `POST /chat/workflow` | Your code | Always 2 | Common questions: cheap, fast, predictable | Anything it wasn't designed for |
| **Agent** `POST /chat/agent` | The LLM, in a loop | 2 to 7 | Messy, multi-step questions | Slower, costs more, less predictable |
| **Hybrid** `POST /chat` | A router picks per request | 2 or more | Both: cheap by default, flexible when needed | Misrouted questions cost one extra call |

**Workflow:** question → LLM turns it into a structured plan (JSON) → your code runs the tool → LLM writes the answer.

**Agent:** the LLM is given tools (`search_cars`, `get_car`, `compare_cars`, `get_inventory_stats`) and loops: call a tool, read the result, decide what to do next, until it can answer. Capped at `MAX_AGENT_STEPS`.

**Hybrid:** the workflow's planning step doubles as the router. If the plan says `can_handle: false`, the question goes to the agent. No extra routing call.

Every response includes `route`, `llm_calls` and `tool_calls`, so you can see what each question cost.

## Run it

1. Get a free API key from [Google AI Studio](https://aistudio.google.com) (API keys).
2. Configure and start:

```bash
cp .env.example .env        # then paste your key into GEMINI_API_KEY
docker compose up --build
```

3. Open **http://localhost:8000/docs** and try the endpoints from the built-in UI.

The first start creates the `cars` table and seeds 42 fake cars. Postgres is also exposed on host port **5433** (not 5432, so it won't clash with a local Postgres).

## Try these questions

| Question | Expected route | Why |
|---|---|---|
| Which cars in stock are under ₦5m? | workflow | One filtered search |
| Show me car 14 | workflow | Single lookup |
| Toyota SUVs from 2012 or newer, newest first | workflow | Search with sorting |
| What's my cheapest SUV and how long has it been sitting? | agent | Needs sorting plus reading a derived field |
| Compare the cheapest Camry and the cheapest Corolla | agent | Search twice, then compare |
| Which body type has the highest average price? | agent | Aggregation |
| Delete all sold cars | agent, refuses | Tools are read-only |

Run the same question through `/chat/workflow`, `/chat/agent` and `/chat` and compare `llm_calls`.

## Endpoints

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/cars` | Plain filtered list, no AI (`make`, `max_price`, `status`, `limit`) |
| GET | `/cars/{id}` | One car, no AI |
| POST | `/chat/workflow` | Fixed-steps pipeline |
| POST | `/chat/agent` | Tool-calling loop |
| POST | `/chat` | Hybrid router |

Body for the chat endpoints: `{"message": "Which cars are under ₦5m?"}`

## Project layout

```
app/
  main.py       HTTP layer: endpoints, startup, error handling
  config.py     Settings from environment variables
  db.py         Connections (with read-only mode) and table creation
  seed.py       42 fake cars; only inserts into an empty table
  tools.py      The tools the LLM can use, plus their descriptions
  llm.py        The single place that calls Gemini (retries, errors, call counting)
  workflow.py   Pattern 1
  agent.py      Pattern 2
  hybrid.py     Pattern 3
  schemas.py    Request/response models
```

## Design decisions worth explaining

- **The LLM never writes SQL.** It picks a tool and fills in arguments. The SQL is fixed and parameterized, and anything that must go in the SQL text (sort column, group-by column) comes from an allow-list.
- **Read-only by construction.** Tools run on a Postgres connection set to read-only, so the database itself refuses writes.
- **Guardrails on the agent:** a step cap, a forced final answer when the cap is hit, a 25-row limit per search, and tool errors returned to the model as data so it can correct itself.
- **`total_matches`:** searches report how many rows matched before the limit, so the assistant says "10 of 11" instead of presenting a partial list as complete.
- **Fail safe:** if the planner's output can't be parsed, the hybrid router falls back to the agent.
- **Formatted prices come from code** (`price_display`), so the LLM copies naira amounts instead of formatting them.

## Limits and next steps

- Free-tier Gemini has low requests-per-minute limits. The agent makes several calls per question, so you may hit a rate limit; the API returns a clean 503.
- No conversation memory yet: each request is independent.
- No auth. Add it before anything is exposed publicly.
- Ideas: stream responses, add conversation history, add a `WRITE` tool behind human confirmation, add evals (a list of questions with expected tool calls).

## Push to GitHub

```bash
git init
git add .
git commit -m "Dealer assistant: workflow, agent and hybrid"
git branch -M main
git remote add origin https://github.com/<your-username>/dealer-assistant.git
git push -u origin main
```

`.env` is in `.gitignore`, so your API key won't be committed. Check with `git status` before your first push.
