"""Health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from restaurant_recommender import config
from restaurant_recommender.api.deps import get_repository
from restaurant_recommender.catalog.repository import RestaurantRepository

router = APIRouter(tags=["health"])


@router.get("/health")
def health(repo: RestaurantRepository = Depends(get_repository)) -> dict[str, object]:
    db_ok = repo.db_path.exists()
    return {
        "status": "ok" if db_ok else "degraded",
        "database_path": str(repo.db_path),
        "database_present": db_ok,
        "gemini_key_configured": bool(config.GEMINI_API_KEY),
        "gemini_model": config.GEMINI_MODEL,
        "retrieval_only": config.RETRIEVAL_ONLY,
    }
