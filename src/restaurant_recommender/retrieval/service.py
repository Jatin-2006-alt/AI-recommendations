"""Orchestrate hard filters, soft ranking, shortlist, and fallbacks."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from restaurant_recommender.catalog.models import (
    CuisineMatch,
    RestaurantCandidate,
    SearchResult,
    UserPreferences,
)
from restaurant_recommender.config import SHORTLIST_K
from restaurant_recommender.retrieval.filters import (
    NormalizedPreferences,
    normalize_preferences,
    relax_min_rating,
    widen_budget,
)
from restaurant_recommender.retrieval.scoring import score_candidates

if TYPE_CHECKING:
    from restaurant_recommender.catalog.repository import RestaurantRepository

logger = logging.getLogger(__name__)


class RetrievalService:
    def __init__(
        self,
        repository: RestaurantRepository | None = None,
        *,
        shortlist_k: int | None = None,
    ) -> None:
        if repository is None:
            from restaurant_recommender.catalog.repository import RestaurantRepository

            repository = RestaurantRepository()
        self.repository = repository
        self.shortlist_k = shortlist_k or SHORTLIST_K

    def search(self, prefs: UserPreferences) -> SearchResult:
        normalized = normalize_preferences(prefs, shortlist_k_default=self.shortlist_k)
        resolved_city = self.repository.resolve_city(normalized.city)

        if resolved_city is None:
            suggested = self.repository.suggest_cities()
            message = (
                f"No restaurants found for city '{normalized.raw_city_input}'. "
                f"Try one of: {', '.join(suggested) if suggested else '(catalog empty)'}"
            )
            return SearchResult(
                candidates=[],
                warnings=[message],
                filters_applied=_filters_dict(normalized, resolved_city=None),
                suggested_cities=suggested,
                empty=True,
                empty_message=message,
            )

        normalized = NormalizedPreferences(
            city=resolved_city,
            localities=normalized.localities,
            budget=normalized.budget,
            max_cost_for_two=normalized.max_cost_for_two,
            cuisines=normalized.cuisines,
            cuisine_match=normalized.cuisine_match,
            min_rating=normalized.min_rating,
            keywords=normalized.keywords,
            shortlist_k=normalized.shortlist_k,
            top_n=normalized.top_n,
            raw_city_input=normalized.raw_city_input,
        )

        warnings: list[str] = []
        candidates, warnings = self._search_with_fallbacks(normalized, warnings)

        if not candidates:
            suggested = self.repository.suggest_cities()
            message = (
                f"No restaurants matched your filters in {resolved_city}. "
                "Try raising your budget, lowering min rating, or changing cuisine."
            )
            return SearchResult(
                candidates=[],
                warnings=[*warnings, message],
                filters_applied=_filters_dict(normalized, resolved_city=resolved_city),
                suggested_cities=suggested,
                empty=True,
                empty_message=message,
            )

        scored = score_candidates(
            candidates,
            requested_cuisines=normalized.cuisines,
            keywords=normalized.keywords,
        )[: normalized.shortlist_k]

        return SearchResult(
            candidates=scored,
            warnings=warnings,
            filters_applied=_filters_dict(
                normalized,
                resolved_city=resolved_city,
                shortlist_size=len(scored),
            ),
            suggested_cities=[],
            empty=False,
            empty_message=None,
        )

    def _search_with_fallbacks(
        self,
        prefs: NormalizedPreferences,
        warnings: list[str],
    ) -> tuple[list[RestaurantCandidate], list[str]]:
        # 1) Strict filters
        rows = self._fetch(prefs)
        if rows:
            return rows, warnings

        # 2) Widen max cost for two
        widened_budget = widen_budget(prefs.max_cost_for_two)
        if widened_budget != prefs.max_cost_for_two:
            attempt = NormalizedPreferences(
                **{**prefs.__dict__, "max_cost_for_two": widened_budget}
            )
            rows = self._fetch(attempt)
            if rows:
                warnings.append(
                    f"No exact budget matches at ₹{prefs.budget} for two; "
                    f"widened to ₹{widened_budget}."
                )
                return rows, warnings

        # 3) Relax cuisine_match all → any
        if prefs.cuisine_match == CuisineMatch.ALL and prefs.cuisines:
            attempt = NormalizedPreferences(
                **{
                    **prefs.__dict__,
                    "max_cost_for_two": widened_budget,
                    "cuisine_match": CuisineMatch.ANY,
                }
            )
            rows = self._fetch(attempt)
            if rows:
                warnings.append(
                    "No restaurants matched all requested cuisines; "
                    "relaxed to match any cuisine."
                )
                return rows, warnings

        # 4) Lower min_rating by 0.5 (floor 3.0), keep widened budget
        if prefs.min_rating > 0:
            relaxed_rating = relax_min_rating(prefs.min_rating)
            if relaxed_rating < prefs.min_rating:
                attempt = NormalizedPreferences(
                    **{
                        **prefs.__dict__,
                        "max_cost_for_two": widened_budget,
                        "cuisine_match": (
                            CuisineMatch.ANY
                            if prefs.cuisines
                            else prefs.cuisine_match
                        ),
                        "min_rating": relaxed_rating,
                    }
                )
                rows = self._fetch(attempt)
                if rows:
                    warnings.append(
                        f"Relaxed minimum rating from {prefs.min_rating} to {relaxed_rating}."
                    )
                    return rows, warnings

        # 5) Drop cuisine constraint entirely
        if prefs.cuisines:
            attempt = NormalizedPreferences(
                **{
                    **prefs.__dict__,
                    "max_cost_for_two": widened_budget,
                    "cuisines": (),
                    "cuisine_match": CuisineMatch.ANY,
                    "min_rating": (
                        relax_min_rating(prefs.min_rating)
                        if prefs.min_rating > 0
                        else prefs.min_rating
                    ),
                }
            )
            rows = self._fetch(attempt)
            if rows:
                warnings.append(
                    "No cuisine matches after fallbacks; showing top city results "
                    "without cuisine filter."
                )
                return rows, warnings

        # 6) Drop localities so sparse neighborhoods still return city-wide picks
        if prefs.localities:
            attempt = NormalizedPreferences(
                **{
                    **prefs.__dict__,
                    "localities": (),
                    "max_cost_for_two": widened_budget,
                    "cuisines": (),
                    "cuisine_match": CuisineMatch.ANY,
                    "min_rating": (
                        relax_min_rating(prefs.min_rating)
                        if prefs.min_rating > 0
                        else prefs.min_rating
                    ),
                }
            )
            rows = self._fetch(attempt)
            if rows:
                label = ", ".join(prefs.localities[:3])
                if len(prefs.localities) > 3:
                    label += f" +{len(prefs.localities) - 3} more"
                warnings.append(
                    f"Few matches in {label}; showing more options across Bangalore."
                )
                return rows, warnings

        return [], warnings

    def _fetch(self, prefs: NormalizedPreferences) -> list[RestaurantCandidate]:
        # Over-fetch slightly so soft ranking has room before shortlist cut.
        limit = max(prefs.shortlist_k * 3, prefs.shortlist_k)
        return self.repository.fetch_filtered(
            city=prefs.city,
            max_cost_for_two=prefs.max_cost_for_two,
            min_rating=prefs.min_rating,
            cuisines=prefs.cuisines,
            cuisine_match=prefs.cuisine_match,
            localities=prefs.localities,
            limit=limit,
        )


def _filters_dict(
    prefs: NormalizedPreferences,
    *,
    resolved_city: str | None,
    shortlist_size: int | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "city": resolved_city or prefs.city,
        "localities": list(prefs.localities),
        "locality": prefs.locality,
        "budget": prefs.budget,
        "max_cost_for_two": prefs.max_cost_for_two,
        "cuisines": list(prefs.cuisines),
        "cuisine_match": prefs.cuisine_match.value,
        "min_rating": prefs.min_rating,
        "keywords": list(prefs.keywords),
        "shortlist_k": prefs.shortlist_k,
    }
    if shortlist_size is not None:
        payload["shortlist_size"] = shortlist_size
    return payload
