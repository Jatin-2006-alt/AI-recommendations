"""Deterministic 'why this matched' chips for result cards."""

from __future__ import annotations

from restaurant_recommender.catalog.models import RestaurantCandidate, UserPreferences
from restaurant_recommender.retrieval.tags import extract_preference_keywords


def build_match_reasons(
    prefs: UserPreferences,
    candidate: RestaurantCandidate | None,
    *,
    limit: int = 4,
) -> list[str]:
    if candidate is None:
        return []

    reasons: list[str] = []
    requested = {c.strip().lower() for c in prefs.cuisines if c.strip()}
    available = {c.strip().lower() for c in candidate.cuisines if c.strip()}
    overlap = sorted(requested & available)
    if overlap:
        lower_map = {c.lower(): c for c in candidate.cuisines}
        display = [lower_map.get(item, item.title()) for item in overlap[:2]]
        reasons.append(f"Matches {', '.join(display)}")

    keywords = extract_preference_keywords(prefs.additional_notes or "")
    if keywords:
        haystack = " ".join(
            filter(
                None,
                [
                    candidate.name,
                    candidate.rest_type,
                    candidate.dish_liked,
                    " ".join(candidate.cuisines),
                    candidate.neighborhood,
                ],
            )
        ).lower()
        for keyword in keywords:
            if keyword in haystack:
                pretty = keyword.replace("-", " ")
                reasons.append(f"Fits “{pretty}”")
                break

    if (
        prefs.budget
        and candidate.cost_for_two is not None
        and candidate.cost_for_two <= prefs.budget
    ):
        reasons.append(f"Under ₹{prefs.budget:,}")

    if (
        prefs.min_rating > 0
        and candidate.rating is not None
        and candidate.rating + 1e-9 >= prefs.min_rating
    ):
        reasons.append(f"{candidate.rating:.1f}★ meets min")

    requested_areas = [
        name.strip().lower()
        for name in (*prefs.localities, *((prefs.locality,) if prefs.locality else ()))
        if name and str(name).strip()
    ]
    if requested_areas and candidate.neighborhood:
        hood = candidate.neighborhood.strip().lower()
        if any(loc == hood or loc in hood or hood in loc for loc in requested_areas):
            reasons.append(f"In {candidate.neighborhood}")

    # Dedupe while preserving order
    unique: list[str] = []
    seen: set[str] = set()
    for reason in reasons:
        if reason in seen:
            continue
        seen.add(reason)
        unique.append(reason)
    return unique[:limit]
