"""Recommendation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from restaurant_recommender.api.deps import get_engine
from restaurant_recommender.catalog.models import RecommendationResponse, UserPreferences
from restaurant_recommender.services.recommend import RecommendationEngine

router = APIRouter(tags=["recommend"])


@router.post("/recommend", response_model=RecommendationResponse)
def recommend(
    prefs: UserPreferences,
    engine: RecommendationEngine = Depends(get_engine),
) -> RecommendationResponse:
    try:
        return engine.recommend(prefs)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
