"""Domain contracts for preferences, candidates, and search results."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class CuisineMatch(str, Enum):
    ANY = "any"
    ALL = "all"


def _coerce_name_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    raise TypeError("expected a string or list of strings")


class UserPreferences(BaseModel):
    """User search preferences.

    ``budget`` is the maximum estimated cost for two people (INR), not a
    low/medium/high band. Catalog filtering uses ``cost_for_two <= budget``.
    """

    city: str = Field(default="Bangalore", min_length=1)
    localities: list[str] = Field(
        default_factory=list,
        description="Bangalore neighborhoods; empty = anywhere in the city",
    )
    locality: str | None = Field(
        default=None,
        description="Deprecated single locality; merged into localities when present",
    )
    budget: int = Field(
        default=500,
        ge=50,
        le=20000,
        description="Max cost for two (INR)",
    )
    cuisines: list[str] = Field(default_factory=list)
    cuisine_match: CuisineMatch = CuisineMatch.ANY
    min_rating: float = Field(default=0.0, ge=0.0, le=5.0)
    additional_notes: str = Field(default="", max_length=500)
    top_n: int = Field(default=5, ge=1, le=40)
    shortlist_k: int | None = Field(
        default=None,
        ge=1,
        le=100,
        description="Override SHORTLIST_K; None uses config default",
    )

    @field_validator("cuisines", mode="before")
    @classmethod
    def _coerce_cuisines(cls, value: object) -> list[str]:
        return _coerce_name_list(value)

    @field_validator("localities", mode="before")
    @classmethod
    def _coerce_localities(cls, value: object) -> list[str]:
        return _coerce_name_list(value)

    @field_validator("additional_notes", mode="before")
    @classmethod
    def _coerce_notes(cls, value: object) -> str:
        if value is None:
            return ""
        return str(value).strip()

    @field_validator("locality", mode="before")
    @classmethod
    def _coerce_locality(cls, value: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, list):
            # Legacy clients may send a list on locality; fold later.
            return None
        text = str(value).strip()
        if not text or text.lower() in {"anywhere", "any", "all"}:
            return None
        return text

    @model_validator(mode="after")
    def _merge_locality_fields(self) -> UserPreferences:
        merged: list[str] = []
        seen: set[str] = set()
        for name in [*self.localities, *([self.locality] if self.locality else [])]:
            cleaned = name.strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in {"anywhere", "any", "all"} or key in seen:
                continue
            seen.add(key)
            merged.append(cleaned)
        self.localities = merged
        # Keep locality as a convenience mirror for single-select callers.
        self.locality = merged[0] if len(merged) == 1 else None
        return self

    @field_validator("budget", mode="before")
    @classmethod
    def _coerce_budget(cls, value: object) -> int:
        """Accept legacy low/medium/high strings for one release of API clients."""
        if isinstance(value, str):
            legacy = {
                "low": 300,
                "medium": 500,
                "high": 1200,
            }
            key = value.strip().lower()
            if key in legacy:
                return legacy[key]
            return int(float(value))
        if isinstance(value, float):
            return int(value)
        return int(value)  # type: ignore[arg-type]


class RestaurantCandidate(BaseModel):
    id: int
    name: str
    city: str
    neighborhood: str | None = None
    listed_in_city: str | None = None
    address: str | None = None
    cuisines: list[str] = Field(default_factory=list)
    rating: float | None = None
    votes: int = 0
    cost_for_two: int | None = None
    cost_band: Literal["low", "medium", "high"] | None = None
    rest_type: str | None = None
    dish_liked: str | None = None
    url: str | None = None
    retrieval_score: float = 0.0


class SearchResult(BaseModel):
    """Shortlist plus explicit empty-result / fallback messaging."""

    candidates: list[RestaurantCandidate]
    warnings: list[str] = Field(default_factory=list)
    filters_applied: dict[str, object] = Field(default_factory=dict)
    suggested_cities: list[str] = Field(default_factory=list)
    empty: bool = False
    empty_message: str | None = None


class LLMRankingItem(BaseModel):
    restaurant_id: int
    rank: int = Field(..., ge=1)
    explanation: str = Field(..., min_length=1)


class LLMRankingResponse(BaseModel):
    summary: str = ""
    rankings: list[LLMRankingItem] = Field(default_factory=list)


class RankedRecommendation(BaseModel):
    """Hydrated display row (Problem Statement § Output Display)."""

    rank: int
    restaurant_id: int
    name: str
    cuisines_display: str
    rating: float | None = None
    estimated_cost_for_two: int | None = None
    cost_band: Literal["low", "medium", "high"] | None = None
    neighborhood: str | None = None
    explanation: str
    url: str | None = None
    dish_liked: str | None = None
    match_reasons: list[str] = Field(default_factory=list)


class IntegrationResult(BaseModel):
    """Phase 3 integration output: Gemini ranks + explanations + summary."""

    mode: Literal["gemini", "filter_only"] = "gemini"
    summary: str = ""
    items: list[RankedRecommendation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    filters_applied: dict[str, object] = Field(default_factory=dict)
    empty: bool = False
    empty_message: str | None = None
    shortlist_ids: list[int] = Field(default_factory=list)


class RecommendationResponse(BaseModel):
    """Phase 4 orchestrator response for API / CLI consumers."""

    request_id: str
    mode: Literal["gemini", "filter_only"]
    summary: str = ""
    items: list[RankedRecommendation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    filters_applied: dict[str, object] = Field(default_factory=dict)
    empty: bool = False
    empty_message: str | None = None
    cache_hit: bool = False
    latency_ms: float = 0.0
    model: str | None = None
    dataset_version: str | None = None
    shortlist_size: int = 0
    token_estimate: int | None = None
