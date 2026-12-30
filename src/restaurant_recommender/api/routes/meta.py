"""Catalog metadata for future frontend dropdowns."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from restaurant_recommender.api.deps import get_repository
from restaurant_recommender.catalog.repository import RestaurantRepository

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/cities")
def list_cities(
    repo: RestaurantRepository = Depends(get_repository),
) -> dict[str, list[str]]:
    return {"cities": repo.list_cities()}


@router.get("/cuisines")
def list_cuisines(
    city: str | None = Query(default=None),
    repo: RestaurantRepository = Depends(get_repository),
) -> dict[str, list[str]]:
    return {"cuisines": repo.list_cuisines(city=city)}


@router.get("/localities")
def list_localities(
    city: str | None = Query(default="Bangalore"),
    repo: RestaurantRepository = Depends(get_repository),
) -> dict[str, list[str]]:
    return {"localities": repo.list_localities(city=city)}
