"""PATTERN 3: HYBRID. A router picks the cheap workflow or the flexible agent per request.

We don't spend an extra LLM call on routing. The workflow's planning step (LLM #1)
already has to understand the question, so we let it double as the router through
its `can_handle` flag:

    can_handle = True   -> finish the workflow (2 LLM calls total)
    can_handle = False  -> hand the question to the agent (1 wasted planning call + the agent's calls)

Trade-off: a misrouted question costs one extra call. In return, the common case
("cars under X", "show me car 14") stays fast and cheap, and only genuinely open-ended
questions pay for the agent. The agent keeps its guardrails (read-only tools, step cap).
"""
from app.agent import run_agent
from app.llm import Trace
from app.workflow import answer_from_plan, plan_query


def run_hybrid(question: str) -> dict:
    trace = Trace()  # shared across both paths so llm_calls shows the TRUE total cost
    plan = plan_query(question, trace)

    if plan.can_handle:
        answer = answer_from_plan(question, plan, trace)
        return {
            "answer": answer,
            "route": "workflow",
            "llm_calls": trace.llm_calls,
            "tool_calls": trace.tool_calls,
            "routing_reason": plan.reason,
        }

    result = run_agent(question, trace)
    result["routing_reason"] = plan.reason  # why we escalated to the agent
    return result
