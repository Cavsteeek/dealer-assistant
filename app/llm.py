"""One place that talks to Gemini.

Everything else (workflow, agent, hybrid) calls generate() instead of using the
SDK directly. That gives us a single spot for retries, error handling, and
counting how many LLM calls a request cost.
"""
import time
from dataclasses import dataclass, field

from google import genai
from google.genai import errors

from app.config import GEMINI_API_KEY, GEMINI_MODEL


class LLMError(Exception):
    """Raised when the model can't be reached or isn't configured. The API turns it into a 503."""


@dataclass
class Trace:
    """A receipt for one request: how many LLM calls and which tools ran.

    Returned in every response so you can SEE the cost difference between the
    workflow (always 2 LLM calls) and the agent (varies per question).
    """
    llm_calls: int = 0
    tool_calls: list = field(default_factory=list)


_client = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        if not GEMINI_API_KEY:
            raise LLMError("GEMINI_API_KEY is not set. Add it to your .env file.")
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def generate(contents, config, trace: Trace):
    """Call the model, retrying briefly on rate limits (429) and overload (503)."""
    client = _get_client()
    for attempt in range(3):
        try:
            response = client.models.generate_content(model=GEMINI_MODEL, contents=contents, config=config)
            trace.llm_calls += 1
            return response
        except errors.APIError as e:
            if e.code in (429, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))  # wait 3s, then 6s: free tier limits reset per minute
                continue
            if e.code == 429:
                raise LLMError("Gemini free-tier rate limit hit. Wait a minute and try again.") from e
            raise LLMError(f"Gemini request failed ({e.code}): {e.message}") from e
