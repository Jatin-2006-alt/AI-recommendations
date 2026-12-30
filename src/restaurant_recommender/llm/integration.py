"""Integration layer: retrieve shortlist → Gemini prompt → parse → hydrate."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Sequence

from restaurant_recommender.catalog.models import (
    IntegrationResult,
    LLMRankingResponse,
    RankedRecommendation,
    RestaurantCandidate,
    SearchResult,
    UserPreferences,
)
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.llm.client import GeminiClient, GeminiClientError, LLMClient
from restaurant_recommender.llm.parser import (
    LLMParseError,
    backfill_rankings,
    extract_json_object,
    parse_ranking_response,
)
from restaurant_recommender.llm.prompts import PromptBuilder
from restaurant_recommender.retrieval.service import RetrievalService

logger = logging.getLogger(__name__)


class IntegrationLayer:
    """
    Problem Statement § Integration Layer + rank/explain/summarize via Gemini.

    Flow: preferences → Phase 2 shortlist → prompt → Gemini → validated rankings.
    """

    def __init__(
        self,
        *,
        repository: RestaurantRepository | None = None,
        retrieval: RetrievalService | None = None,
        llm_client: LLMClient | None = None,
        prompt_builder: PromptBuilder | None = None,
        llm_client_factory: Callable[[], LLMClient] | None = None,
        db_path: Path | str | None = None,
    ) -> None:
        self.repository = repository or RestaurantRepository(db_path)
        self.retrieval = retrieval or RetrievalService(repository=self.repository)
        self.prompt_builder = prompt_builder or PromptBuilder()
        self._llm_client = llm_client
        self._llm_client_factory = llm_client_factory or GeminiClient

    @property
    def llm_client(self) -> LLMClient:
        if self._llm_client is None:
            self._llm_client = self._llm_client_factory()
        return self._llm_client

    def rank(self, prefs: UserPreferences) -> IntegrationResult:
        search = self.retrieval.search(prefs)
        return self.rank_from_search(prefs, search)

    def rank_from_search(
        self,
        prefs: UserPreferences,
        search: SearchResult,
    ) -> IntegrationResult:
        warnings = list(search.warnings)
        if search.empty or not search.candidates:
            message = search.empty_message or "No restaurants matched your preferences."
            return IntegrationResult(
                mode="gemini",
                summary="",
                items=[],
                warnings=warnings,
                filters_applied=search.filters_applied,
                empty=True,
                empty_message=message,
                shortlist_ids=[],
            )
        return self.rank_candidates(prefs, search.candidates, warnings, search.filters_applied)

    def rank_candidates(
        self,
        prefs: UserPreferences,
        shortlist: Sequence[RestaurantCandidate],
        warnings: list[str] | None = None,
        filters_applied: dict[str, object] | None = None,
    ) -> IntegrationResult:
        warnings = list(warnings or [])
        filters_applied = dict(filters_applied or {})
        shortlist = list(shortlist)
        shortlist_ids = [c.id for c in shortlist]

        if not shortlist:
            return IntegrationResult(
                mode="gemini",
                summary="",
                items=[],
                warnings=warnings,
                filters_applied=filters_applied,
                empty=True,
                empty_message="No restaurants matched your preferences.",
                shortlist_ids=[],
            )

        system = self.prompt_builder.build_system()
        user_message = self.prompt_builder.build_user_message(prefs, shortlist)
        raw = self._generate_with_retry(system=system, user_message=user_message)

        ranking, parse_warnings = parse_ranking_response(
            raw,
            allowed_ids=shortlist_ids,
            top_n=prefs.top_n,
        )
        warnings.extend(parse_warnings)
        ranking = backfill_rankings(
            ranking,
            ordered_ids=shortlist_ids,
            top_n=prefs.top_n,
            default_explanation=self.prompt_builder.default_backfill_explanation(),
        )

        by_id = {c.id: c for c in shortlist}
        items = [
            hydrate_recommendation(item.rank, item.explanation, by_id[item.restaurant_id])
            for item in ranking.rankings
            if item.restaurant_id in by_id
        ]

        return IntegrationResult(
            mode="gemini",
            summary=ranking.summary,
            items=items,
            warnings=warnings,
            filters_applied=filters_applied,
            empty=False,
            empty_message=None,
            shortlist_ids=shortlist_ids,
        )

    def estimate_prompt_tokens(
        self,
        prefs: UserPreferences,
        shortlist: Sequence[RestaurantCandidate],
    ) -> int:
        """Rough token estimate (~4 chars/token) for observability."""
        system = self.prompt_builder.build_system()
        user_message = self.prompt_builder.build_user_message(prefs, shortlist)
        return max(1, (len(system) + len(user_message)) // 4)

    def _generate_with_retry(self, *, system: str, user_message: str) -> str:
        """Call Gemini once; retry only for malformed JSON (not 503/timeouts)."""
        client = self.llm_client
        try:
            raw = client.generate(system_instruction=system, user_message=user_message)
            _assert_json_shape(raw)
            return raw
        except GeminiClientError:
            # Capacity / timeout / network: fail fast so the engine can degrade.
            raise
        except LLMParseError as first_exc:
            logger.warning("Gemini JSON parse failed (%s); retrying once", first_exc)
            repair = self.prompt_builder.build_repair_message(user_message)
            raw = client.generate(system_instruction=system, user_message=repair)
            _assert_json_shape(raw)
            return raw


def hydrate_recommendation(
    rank: int,
    explanation: str,
    candidate: RestaurantCandidate,
) -> RankedRecommendation:
    return RankedRecommendation(
        rank=rank,
        restaurant_id=candidate.id,
        name=candidate.name,
        cuisines_display=", ".join(candidate.cuisines),
        rating=candidate.rating,
        estimated_cost_for_two=candidate.cost_for_two,
        cost_band=candidate.cost_band,
        neighborhood=candidate.neighborhood,
        explanation=explanation,
        url=candidate.url,
        dish_liked=candidate.dish_liked,
    )


def build_catalog_explanation(candidate: RestaurantCandidate) -> str:
    """Human-friendly blurb about the restaurant and its food (no LLM)."""
    return PromptBuilder().build_catalog_explanation(candidate)


def filter_only_result(
    prefs: UserPreferences,
    shortlist: Sequence[RestaurantCandidate],
    *,
    warnings: list[str] | None = None,
    filters_applied: dict[str, object] | None = None,
) -> IntegrationResult:
    """Deterministic top-N when Gemini is disabled or unavailable."""
    warnings = list(warnings or [])
    # Keep a quiet internal note; the UI hides technical filter-only messaging.
    warnings.append("Serving filter-only rankings (LLM unavailable or disabled).")
    prompt_builder = PromptBuilder()
    selected = list(shortlist)[: prefs.top_n]
    items = [
        hydrate_recommendation(
            rank=index,
            explanation=prompt_builder.build_catalog_explanation(candidate),
            candidate=candidate,
        )
        for index, candidate in enumerate(selected, start=1)
    ]
    summary = prompt_builder.build_filter_only_summary(items, selected)
    return IntegrationResult(
        mode="filter_only",
        summary=summary,
        items=items,
        warnings=warnings,
        filters_applied=dict(filters_applied or {}),
        empty=not bool(items),
        empty_message=None if items else prompt_builder.FILTER_ONLY_EMPTY_SUMMARY,
        shortlist_ids=[c.id for c in shortlist],
    )


def _assert_json_shape(raw: str) -> None:
    payload = extract_json_object(raw)
    try:
        LLMRankingResponse.model_validate(payload)
    except Exception as exc:  # noqa: BLE001 - normalize to LLMParseError
        raise LLMParseError(f"Ranking schema validation failed: {exc}") from exc
