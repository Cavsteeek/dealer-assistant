"""All settings in one place, read from environment variables.

Inside Docker, docker-compose injects these. Outside Docker (running uvicorn
directly on your machine), python-dotenv loads them from your .env file.
"""
import os

from dotenv import load_dotenv

load_dotenv()

# Default points at the Postgres container's published port (5433) for local runs.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://dealer:dealer@localhost:5433/dealer")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-latest")

# Hard cap on LLM calls per agent run. Stops runaway loops and protects free-tier quota.
MAX_AGENT_STEPS = int(os.getenv("MAX_AGENT_STEPS", "6"))
