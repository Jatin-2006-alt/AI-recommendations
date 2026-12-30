"""Soft ranking for shortlisted filter matches."""

from __future__ import annotations

import math
from typing import Sequence

from restaurant_recommender.catalog.models import RestaurantCandidate
from restaurant_recommender.config import (
    SCORE_WEIGHT_CUISINE,
    SCORE_WEIGHT_KEYWORDS,
    SCORE_WEIGHT_RATING,
    SCORE_WEIGHT_VOTES,
)


def score_candidates(
    candidates: Sequence[RestaurantCandidate],
    *,
    requested_cuisines: Sequence[str],
    keywords: Sequence[str],
) -> list[RestaurantCandidate]:
    if not candidates:
        return []

    ratings = [c.rating if c.rating is not None else 0.0 for c in candidates]
    votes = [math.log1p(max(0, c.votes)) for c in candidates]
    max_rating = max(ratings) or 1.0
    max_votes = max(votes) or 1.0
    requested = {c.lower() for c in requested_cuisines}

    scored: list[RestaurantCandidate] = []
    for candidate, rating, vote_norm_raw in zip(candidates, ratings, votes, strict=True):
        rating_norm = rating / max_rating
        votes_norm = vote_norm_raw / max_votes
        cuisine_bonus = _cuisine_match_bonus(candidate.cuisines, requested)
        keyword_bonus = _keyword_bonus(candidate, keywords)
        score = (
            SCORE_WEIGHT_RATING * rating_norm
            + SCORE_WEIGHT_VOTES * votes_norm
            + SCORE_WEIGHT_CUISINE * cuisine_bonus
            + SCORE_WEIGHT_KEYWORDS * keyword_bonus
        )
        scored.append(candidate.model_copy(update={"retrieval_score": round(score, 6)}))

    scored.sort(
        key=lambda item: (
            item.retrieval_score,
            item.rating if item.rating is not None else -1.0,
            item.votes,
        ),
        reverse=True,
    )
    return scored


def _cuisine_match_bonus(cuisines: Sequence[str], requested: set[str]) -> float:
    if not requested:
        return 0.5  # neutral when user did not constrain cuisine
    available = {c.lower() for c in cuisines}
    if not available:
        return 0.0
    overlap = len(available & requested)
    return overlap / len(requested)


def _keyword_bonus(candidate: RestaurantCandidate, keywords: Sequence[str]) -> float:
    if not keywords:
        return 0.0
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
    hits = sum(1 for keyword in keywords if keyword in haystack)
    return hits / len(keywords)