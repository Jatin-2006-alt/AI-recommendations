"""Deploy-time helpers: Streamlit secrets, CORS, and catalog bootstrap."""

from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

SECRET_KEYS = (
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "GEMINI_TEMPERATURE",
    "GEMINI_MAX_OUTPUT_TOKENS",
    "GEMINI_TIMEOUT_MS",
    "HF_TOKEN",
    "HUGGINGFACE_HUB_TOKEN",
    "DATABASE_PATH",
    "CACHE_DB_PATH",
    "DATA_DIR",
    "SNAPSHOT_VERSION",
    "SHORTLIST_K",
    "DEFAULT_TOP_N",
    "FETCH_TOP_N",
    "DEFAULT_CITY",
    "DEFAULT_BUDGET_INR",
    "RETRIEVAL_ONLY",
    "CACHE_TTL_SECONDS",
    "CORS_ORIGINS",
)

_INGEST_LOCK = threading.Lock()


def _secret_value(secrets: Any, key: str) -> str | None:
    try:
        if key in secrets:
            value = secrets[key]
            if value is None:
                return None
            return str(value).strip()
    except Exception:  # noqa: BLE001
        return None
    return None


def hydrate_runtime_env(project_root: Path | None = None) -> None:
    """Load `.env`, then copy Streamlit Cloud secrets into process env."""
    root = project_root or Path(__file__).resolve().parents[2]
    load_dotenv(root / ".env")

    secrets: Any = None
    try:
        import streamlit as st

        secrets = st.secrets
    except Exception:  # noqa: BLE001
        secrets = None

    if secrets is not None:
        for key in SECRET_KEYS:
            if os.getenv(key, "").strip():
                continue
            value = _secret_value(secrets, key)
            if value:
                os.environ[key] = value
        nested = None
        try:
            nested = secrets.get("gemini") if hasattr(secrets, "get") else None
        except Exception:  # noqa: BLE001
            nested = None
        if nested is not None and not os.getenv("GEMINI_API_KEY", "").strip():
            nested_key = None
            try:
                nested_key = nested.get("api_key") or nested.get("GEMINI_API_KEY")
            except Exception:  # noqa: BLE001
                nested_key = None
            if nested_key:
                os.environ["GEMINI_API_KEY"] = str(nested_key).strip()

    from restaurant_recommender.config import reload_from_env

    reload_from_env()


def cors_allow_origins() -> list[str]:
    from restaurant_recommender import config

    raw = (config.CORS_ORIGINS or "*").strip() or "*"
    if raw == "*":
        return ["*"]
    return [item.strip() for item in raw.split(",") if item.strip()]


def cors_allow_credentials() -> bool:
    return cors_allow_origins() != ["*"]


def ensure_catalog(*, force: bool = False) -> Path:
    """Build the SQLite catalog when the Streamlit host has no local DB yet."""
    from restaurant_recommender import config
    from restaurant_recommender.ingest.pipeline import run_ingest

    db_path = Path(config.DEFAULT_DB_PATH)
    if db_path.exists() and not force:
        return db_path

    with _INGEST_LOCK:
        if db_path.exists() and not force:
            return db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Catalog missing at %s; running ingest", db_path)
        try:
            run_ingest(db_path=db_path, force=force or not db_path.exists())
        except Exception as exc:  # noqa: BLE001
            raise FileNotFoundError(
                f"Catalog DB not found at {db_path}, and automatic ingest failed: {exc}"
            ) from exc
        if not db_path.exists():
            raise FileNotFoundError(
                f"Catalog DB was not created at {db_path}. Run scripts/ingest.py first."
            )
        return db_path
