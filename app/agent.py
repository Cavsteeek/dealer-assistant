"""PATTERN 2: AGENT. The LLM owns the control flow: it loops, choosing tools, until it can answer.

    messages = [question]
    repeat (up to MAX_AGENT_STEPS):
        ask the model what to do next, given the tools and everything so far
        if it asks for tool calls -> run them, append the results, go round again
        if it answers in plain text -> done

The number of LLM calls is not fixed. A simple question may need 2, a messy one 5.
That flexibility is the whole point, and also the cost: slower, pricier and harder
to predict than the workflow. So we add guardrails: a step cap, read-only tools,
and tool errors returned as data.
"""
from google.genai import types

from app.config import MAX_AGENT_STEPS
from app.llm import Trace, generate
from app.tools import TOOLS, run_tool

AGENT_SYSTEM = """You are an inventory assistant for a Nigerian car dealer. You answer questions by calling tools.
- Always use the tools to get facts. Never guess prices, counts or availability.
- You may call several tools, or call a tool again with different arguments, to answer fully.
- Prices are in naira. Use the price_display field exactly as given.
- search_cars returns total_matches. If it is larger than count, say the list is partial (e.g. "10 of 11"), or search again with a higher limit.
- The tools are read-only. If asked to add, change, delete or mark cars as sold, explain that you can't do that.
- If the question isn't about the dealer's inventory, say you can only help with inventory.
- Be concise. Lead with the answer, then give the supporting numbers."""

# Convert our plain-dict tool declarations into the SDK's format, once, at import time.
GEMINI_TOOL = types.Tool(function_declarations=[spec["declaration"] for spec in TOOLS.values()])


def run_agent(question: str, trace: Trace | None = None) -> dict:
    trace = trace or Trace()

    config = types.GenerateContentConfig(
        system_instruction=AGENT_SYSTEM,
        tools=[GEMINI_TOOL],
        # We run the loop ourselves so you can see every step. (The SDK can automate this;
        # that is convenient in production but hides the mechanics we're here to learn.)
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0,
    )

    # `contents` is the whole conversation so far. Every turn we add to it and resend all of it,
    # because the model has no memory between calls. This list IS the agent's memory.
    contents = [types.Content(role="user", parts=[types.Part.from_text(text=question)])]

    for _ in range(MAX_AGENT_STEPS):
        response = generate(contents, config, trace)
        calls = response.function_calls or []

        if not calls:  # no tool requested -> the model is giving its final answer
            return _finish(response.text, trace)

        # 1) Put the model's own turn (its tool requests) into the history. We append the
        #    response object untouched on purpose: newer Gemini models attach hidden
        #    "thought signatures" to it that must be sent back or later calls can fail.
        contents.append(response.candidates[0].content)

        # 2) Run each requested tool and report the result back as a "function response".
        result_parts = []
        for call in calls:
            args = dict(call.args or {})
            trace.tool_calls.append({"name": call.name, "args": args})
            result = run_tool(call.name, args)
            result_parts.append(types.Part.from_function_response(name=call.name, response={"result": result}))
        contents.append(types.Content(role="user", parts=result_parts))
        # ...then loop: the model sees the results and decides whether to call more tools or answer.

    # Step cap reached. Make one last call with tools switched OFF (mode NONE) so the model must
    # answer from what it has already gathered instead of requesting yet another tool.
    final_config = config.model_copy(
        update={"tool_config": types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="NONE"))}
    )
    response = generate(contents, final_config, trace)
    return _finish(response.text, trace, hit_step_limit=True)


def _finish(text: str | None, trace: Trace, hit_step_limit: bool = False) -> dict:
    answer = (text or "").strip() or "I couldn't put an answer together. Please try rephrasing."
    return {
        "answer": answer,
        "route": "agent",
        "llm_calls": trace.llm_calls,
        "tool_calls": trace.tool_calls,
        "routing_reason": "Hit the step limit; answered from partial results." if hit_step_limit else None,
    }
