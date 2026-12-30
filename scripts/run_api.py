#!/usr/bin/env python
"""Start the Phase 4 FastAPI backend."""

from __future__ import annotations

import sys
from pathlib import Path

import uvicorn
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env")

from restaurant_recommender import config


def main() -> None:
    uvicorn.run(
        "restaurant_recommender.api.main:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=False,
    )


if __name__ == "__main__":
    main()
