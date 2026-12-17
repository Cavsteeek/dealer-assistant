"""PATTERN 1: WORKFLOW. Your code owns the control flow; the LLM fills in two steps.

    question --> [LLM #1: turn the question into a structured plan]
             --> [your code: run the matching tool]
             --> [LLM #2: write a friendly answer from the results]

Always exactly 2 LLM calls, and the order never changes. That makes it cheap,
fast and easy to test. The price: it can only do what the plan can express
(a single search or a single car lookup). Anything else is flagged
`can_handle = False`, which is exactly the signal the hybrid router uses.
"""
import json
from typing import Literal, Optional

from google.genai import types
from pydantic import BaseModel, Field

from app.llm import Trace, generate
from app.tools import run_tool


class QueryPlan(BaseModel):
    """What the LLM must produce in step 1. Gemini is forced to return JSON in this shape."""

    can_handle: bool = Field(
        description="True ONLY if the question is a plain inventory search or a single-car lookup."
    )
    reason: str = Field(description="One short sentence explaining the decision.")
    car_id: Optional[int] = Field(default=None, description="Set when the user asks about one specific car id.")
    make: Optional[str] = None
    model: Optional[str] = None
    body_type: Optional[str] = None
    min_price: Optional[int] = Field(default=None, description="Naira as a whole number, e.g. 5000000")
    max_price: Optional[int] = Field(default=None, description="Naira as a whole number, e.g. 5000000")
    min_year: Optional[int] = None
    max_year: Optional[int] = None
    condition: Optional[Literal["Tokunbo", "Nigerian used"]] = None
    sort_by: Optional[Literal["price", "year", "mileage", "days_in_stock"]] = None
    sort_order: Optional[Literal["asc", "desc"]] = None
    limit: Optional[int] = None

    def search_filters(self) -> dict:
        """The arguments for search_cars: every plan field except the bookkeeping ones, minus Nones."""
        data = self.model_dump(exclude={"can_handle", "reason", "car_id"})
        return {k: v for k, v in data.items() if v is not None}


PLAN_SYSTEM = """You turn a car dealer's question into a structured query plan for an inventory database.

Set can_handle = true ONLY when the question is one of:
  - a search/filter/list of cars (by price, make, model, year, body type, condition, mileage), or
  - a lookup of one specific car by id.

Set can_handle = false (and leave all filters empty) when the question needs anything more:
comparing cars, counts or averages, statistics, 'which brand sits longest', multi-step reasoning,
advice or recommendations, or anything that is not about the inventory.

Price rules: '5m' or '5 million' = 5000000. '₦850k' = 850000. 'under X' means max_price = X.
'over X' means min_price = X. 'cheapest' means sort_by price, sort_order asc.
Do not invent filters the user did not ask for."""

ANSWER_SYSTEM = """You are a helpful assistant for a Nigerian car dealer. Answer using ONLY the inventory data provided.
- Prices are in naira. Use the price_display field exactly as given.
- Be concise. For a list, give one short line per car: id, year make model, price, mileage, condition.
- If total_matches is larger than count, say it is a partial list, e.g. "Showing 10 of 11 matches".
- If no cars match, say so plainly and suggest loosening one filter.
- Never invent cars or numbers that are not in the data."""


def plan_query(question: str, trace: Trace) -> QueryPlan:
    """LLM step 1. Structured output: the model must return JSON matching QueryPlan."""
    config = types.GenerateContentConfig(
        system_instruction=PLAN_SYSTEM,
        response_mime_type="application/json",
        response_schema=QueryPlan,
        temperature=0,  # we want the same question to give the same plan every time
    )
    response = generate(question, config, trace)
    try:
        return QueryPlan.model_validate_json(response.text)
    except Exception:  # noqa: BLE001 - empty or malformed output
        # Failing safe: if we can't read the plan, say "I can't handle this" so the hybrid
        # router falls back to the agent instead of returning garbage.
        return QueryPlan(can_handle=False, reason="Planner output could not be parsed.")


def execute_plan(plan: QueryPlan, trace: Trace) -> dict:
    """Step 2, plain Python, no LLM. The model had no say in which tool runs here."""
    if plan.car_id is not None:
        name, args = "get_car", {"car_id": plan.car_id}
    else:
        name, args = "search_cars", plan.search_filters()
    trace.tool_calls.append({"name": name, "args": args})
    return run_tool(name, args)


def write_answer(question: str, data: dict, trace: Trace) -> str:
    """LLM step 3. The model only phrases results it was handed; it does not look anything up."""
    config = types.GenerateContentConfig(system_instruction=ANSWER_SYSTEM, temperature=0.3)
    contents = f"Dealer's question: {question}\n\nInventory data (JSON):\n{json.dumps(data, ensure_ascii=False)}"
    response = generate(contents, config, trace)
    return (response.text or "").strip() or "I couldn't put an answer together. Please try again."


def answer_from_plan(question: str, plan: QueryPlan, trace: Trace) -> str:
    """Run steps 2 and 3 for a plan that can_handle. The hybrid router reuses this."""
    data = execute_plan(plan, trace)
    return write_answer(question, data, trace)


def run_workflow(question: str) -> dict:
    """The standalone workflow endpoint: plan, then execute, or politely decline."""
    trace = Trace()
    plan = plan_query(question, trace)
    if not plan.can_handle:
        answer = (
            "This question needs more than a simple search, so the fixed workflow can't answer it. "
            "Try /chat/agent (or /chat, which routes automatically)."
        )
    else:
        answer = answer_from_plan(question, plan, trace)
    return {
        "answer": answer,
        "route": "workflow",
        "llm_calls": trace.llm_calls,
        "tool_calls": trace.tool_calls,
        "routing_reason": plan.reason,
    }
