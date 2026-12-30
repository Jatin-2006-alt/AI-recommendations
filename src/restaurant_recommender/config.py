"""Project paths and ingest defaults."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.getenv("DATA_DIR", PROJECT_ROOT / "data"))
SNAPSHOTS_DIR = DATA_DIR / "snapshots"
DEFAULT_DB_PATH = Path(os.getenv("DATABASE_PATH", DATA_DIR / "catalog.db"))
DEFAULT_SNAPSHOT_VERSION = os.getenv("SNAPSHOT_VERSION", "v1")
# Fixed shortlist size sent to Gemini (keep small for latency).
SHORTLIST_K = int(os.getenv("SHORTLIST_K", "20"))
DEFAULT_TOP_N = int(os.getenv("DEFAULT_TOP_N", "5"))
# How many ranked restaurants to fetch per search (UI paginates with View more).
FETCH_TOP_N = int(os.getenv("FETCH_TOP_N", "12"))
DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Bangalore").strip() or "Bangalore"
DEFAULT_BUDGET_INR = int(os.getenv("DEFAULT_BUDGET_INR", "500"))

# Phase 3+ — Google Gemini (API key must live in .env, never commit)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.3"))
GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "1024"))
# Cap Gemini wait; on 503/timeout we degrade to filter-only instead of hanging.
# Google GenAI rejects deadlines under 10s; keep headroom for slow model spikes.
GEMINI_TIMEOUT_MS = max(10_000, int(os.getenv("GEMINI_TIMEOUT_MS", "45000")))

# Phase 4 — orchestrator / cache / API
RETRIEVAL_ONLY = os.getenv("RETRIEVAL_ONLY", "0").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "86400"))
CACHE_DB_PATH = Path(os.getenv("CACHE_DB_PATH", DATA_DIR / "llm_cache.db"))
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))

HF_DATASET_ID = "ManikaSaini/zomato-restaurant-recommendation"
HF_SPLIT = "train"
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").strip() or "*"


def reload_from_env() -> None:
    """Re-read process env after Streamlit secrets or dotenv hydration."""
    global DATA_DIR, SNAPSHOTS_DIR, DEFAULT_DB_PATH, DEFAULT_SNAPSHOT_VERSION
    global SHORTLIST_K, DEFAULT_TOP_N, FETCH_TOP_N, DEFAULT_CITY, DEFAULT_BUDGET_INR
    global GEMINI_API_KEY, GEMINI_MODEL, GEMINI_TEMPERATURE, GEMINI_MAX_OUTPUT_TOKENS
    global GEMINI_TIMEOUT_MS, RETRIEVAL_ONLY, CACHE_TTL_SECONDS, CACHE_DB_PATH
    global API_HOST, API_PORT, CORS_ORIGINS

    DATA_DIR = Path(os.getenv("DATA_DIR", PROJECT_ROOT / "data"))
    SNAPSHOTS_DIR = DATA_DIR / "snapshots"
    DEFAULT_DB_PATH = Path(os.getenv("DATABASE_PATH", DATA_DIR / "catalog.db"))
    DEFAULT_SNAPSHOT_VERSION = os.getenv("SNAPSHOT_VERSION", "v1")
    SHORTLIST_K = int(os.getenv("SHORTLIST_K", "20"))
    DEFAULT_TOP_N = int(os.getenv("DEFAULT_TOP_N", "5"))
    FETCH_TOP_N = int(os.getenv("FETCH_TOP_N", "12"))
    DEFAULT_CITY = os.getenv("DEFAULT_CITY", "Bangalore").strip() or "Bangalore"
    DEFAULT_BUDGET_INR = int(os.getenv("DEFAULT_BUDGET_INR", "500"))
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
    GEMINI_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.3"))
    GEMINI_MAX_OUTPUT_TOKENS = int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "1024"))
    GEMINI_TIMEOUT_MS = max(10_000, int(os.getenv("GEMINI_TIMEOUT_MS", "45000")))
    RETRIEVAL_ONLY = os.getenv("RETRIEVAL_ONLY", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "86400"))
    CACHE_DB_PATH = Path(os.getenv("CACHE_DB_PATH", DATA_DIR / "llm_cache.db"))
    API_HOST = os.getenv("API_HOST", "127.0.0.1")
    API_PORT = int(os.getenv("API_PORT", "8000"))
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").strip() or "*"

# Soft ranking weights (must sum ~1.0)
SCORE_WEIGHT_RATING = 0.40
SCORE_WEIGHT_VOTES = 0.20
SCORE_WEIGHT_CUISINE = 0.20
SCORE_WEIGHT_KEYWORDS = 0.20

# Rows with city sample size below this use global cost percentiles.
MIN_CITY_ROWS_FOR_BANDS = 30

CITY_ALIASES: dict[str, str] = {
    "bengaluru": "Bangalore",
    "bangalore": "Bangalore",
    "blr": "Bangalore",
    "new delhi": "Delhi",
    "delhi ncr": "Delhi",
    "ncr": "Delhi",
}

# Metro cities detectable from free-text addresses in this dataset.
METRO_CITY_PATTERNS: tuple[str, ...] = (
    "bangalore",
    "bengaluru",
    "mumbai",
    "delhi",
    "new delhi",
    "hyderabad",
    "chennai",
    "kolkata",
    "pune",
    "gurgaon",
    "gurugram",
    "noida",
)