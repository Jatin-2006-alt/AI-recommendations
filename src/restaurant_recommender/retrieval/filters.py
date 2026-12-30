"""Preference normalization and hard-filter helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass

from restaurant_recommender.catalog.models import CuisineMatch, UserPreferences
from restaurant_recommender.config import CITY_ALIASES
from restaurant_recommender.ingest.normalize import normalize_city
from restaurant_recommender.retrieval.tags import extract_preference_keywords

# Default catalog city for this dataset dump.
DEFAULT_CITY = "Bangalore"


@dataclass(frozen=True)
class NormalizedPreferences:
    city: str
    localities: tuple[str, ...]
    budget: int  # max cost for two (INR)
    max_cost_for_two: int
    cuisines: tuple[str, ...]
    cuisine_match: CuisineMatch
    min_rating: float
    keywords: tuple[str, ...]
    shortlist_k: int
    top_n: int
    raw_city_input: str

    @property
    def locality(self) -> str | None:
        """Single-locality mirror for older call sites."""
        if len(self.localities) == 1:
            return self.localities[0]
        return None


def normalize_preferences(
    prefs: UserPreferences,
    *,
    shortlist_k_default: int,
) -> NormalizedPreferences:
    city = normalize_city(prefs.city) or prefs.city.strip()
    # Prefer alias map when title-casing alone is wrong (e.g. blr).
    aliased = CITY_ALIASES.get(prefs.city.strip().lower())
    if aliased:
        city = aliased

    cuisines = tuple(dict.fromkeys(c.strip() for c in prefs.cuisines if c.strip()))
    localities = tuple(dict.fromkeys(c.strip() for c in prefs.localities if c.strip()))
    keywords = extract_preference_keywords(prefs.additional_notes)
    k = prefs.shortlist_k if prefs.shortlist_k is not None else shortlist_k_default
    budget = int(prefs.budget)

    return NormalizedPreferences(
        city=city,
        localities=localities,
        budget=budget,
        max_cost_for_two=budget,
        cuisines=cuisines,
        cuisine_match=prefs.cuisine_match,
        min_rating=float(prefs.min_rating),
        keywords=keywords,
        shortlist_k=k,
        top_n=prefs.top_n,
        raw_city_input=prefs.city.strip(),
    )


def widen_budget(max_cost_for_two: int, *, factor: float = 1.25, min_extra: int = 150) -> int:
    """Widen max cost for sparse matches (never shrinks)."""
    if max_cost_for_two <= 0:
        return max_cost_for_two
    widened = max(
        int(math.ceil(max_cost_for_two * factor)),
        max_cost_for_two + min_extra,
    )
    return widened


def relax_min_rating(min_rating: float, *, step: float = 0.5, floor: float = 3.0) -> float:
    if min_rating <= 0:
        return 0.0
    return max(floor, round(min_rating - step, 2))
