"""Shared FastAPI dependencies."""

from __future__ import annotations

from functools import lru_cache

from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.runtime import ensure_catalog
from restaurant_recommender.services.recommend import RecommendationEngine


@lru_cache(maxsize=1)
def get_repository() -> RestaurantRepository:
    ensure_catalog()
    return RestaurantRepository()


@lru_cache(maxsize=1)
def get_engine() -> RecommendationEngine:
    return RecommendationEngine(repository=get_repository())
