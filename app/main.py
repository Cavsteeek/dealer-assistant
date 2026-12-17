"""The FastAPI app: the HTTP layer on top of the tools, workflow, agent and hybrid router.

Endpoints are plain `def` (not `async def`) because the Postgres and Gemini clients are
synchronous. FastAPI runs sync endpoints in a thread pool, so slow LLM calls won't block
other requests. Simple and correct for this project.
"""
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse

from app.agent import run_agent
from app.db import init_db
from app.hybrid import run_hybrid
from app.llm import LLMError
from app.schemas import ChatRequest, ChatResponse
from app.tools import get_car, search_cars
from app.workflow import run_workflow


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()  # runs once on startup: create the table and seed demo data if empty
    yield


app = FastAPI(title="Dealer Assistant", version="0.1.0", lifespan=lifespan)


@app.exception_handler(LLMError)
async def llm_error_handler(_, exc: LLMError):
    # Missing key or Gemini unreachable/rate limited: a 503 tells the caller "try again later".
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.get("/health")
def health():
    return {"status": "ok"}


# --- Step 1: a plain endpoint with NO AI, so you can see the data the assistant works from ---

@app.get("/cars")
def list_cars(
    make: Optional[str] = None,
    max_price: Optional[int] = None,
    status: str = "available",
    limit: int = 10,
):
    return search_cars(make=make, max_price=max_price, status=status, limit=limit)


@app.get("/cars/{car_id}")
def read_car(car_id: int):
    result = get_car(car_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# --- Steps 2-4: the three chat endpoints ---

@app.post("/chat/workflow", response_model=ChatResponse)
def chat_workflow(body: ChatRequest):
    return run_workflow(body.message)


@app.post("/chat/agent", response_model=ChatResponse)
def chat_agent(body: ChatRequest):
    return run_agent(body.message)


@app.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest):
    return run_hybrid(body.message)
