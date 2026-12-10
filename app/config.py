"""Central configuration (read lazily so tests can override env vars)."""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def db_path() -> str:
    p = os.getenv("PREPPILOT_DB", "data/preppilot.db")
    if p == ":memory:" or os.path.isabs(p):
        return p
    return str(ROOT / p)


def provider() -> str:
    return os.getenv("LLM_PROVIDER", "mock").lower()
