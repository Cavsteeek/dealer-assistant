"""Request and response shapes for the API. FastAPI validates them automatically."""
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500, examples=["Which cars in stock are under ₦5m?"])


class ChatResponse(BaseModel):
    answer: str
    route: Literal["workflow", "agent"]        # which path produced the answer
    llm_calls: int                             # cost: how many model calls this request used
    tool_calls: list[dict[str, Any]]           # what ran against the database, in order
    routing_reason: Optional[str] = None       # why the router chose this path
