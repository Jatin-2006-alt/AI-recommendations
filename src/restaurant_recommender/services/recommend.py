"""Phase 4 recommendation orchestrator."""

from __future__ import annotations

import logging
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Callable

from restaurant_recommender import config
from restaurant_recommender.catalog.models import (
    IntegrationResult,
    RankedRecommendation,
    RecommendationResponse,
    UserPreferences,
)
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.llm.client import GeminiClientError, GeminiConfigError
from restaurant_recommender.llm.integration import (
    IntegrationLayer,
    filter_only_result,
)
from restaurant_recommender.llm.parser import LLMParseError
from restaurant_recommender.retrieval.match_reasons import build_match_reasons
from restaurant_recommender.retrieval.service import RetrievalService
from restaurant_recommender.services.cache import RecommendationCache

logger = logging.getLogger(__name__)


class RecommendationEngine:
    """
    Orchestrate retrieve → (cache) → Gemini rank/explain/summary → response.

    Degrades to filter-only rankings when Gemini is disabled or fails.
    """

    def __init__(
        self,
        *,
        repository: RestaurantRepository | None = None,
        retrieval: RetrievalService | None = None,
        integration: IntegrationLayer | None = None,
        cache: RecommendationCache | None = None,
        db_path: Path | str | None = None,
        retrieval_only: bool | None = None,
        model_name: str | None = None,
    ) -> None:
        self.repository = repository or RestaurantRepository(db_path)
        self.retrieval = retrieval or RetrievalService(repository=self.repository)
        self.integration = integration or IntegrationLayer(
            repository=self.repository,
            retrieval=self.retrieval,
            db_path=db_path,
        )
        self.cache = cache if cache is not None else RecommendationCache()
        self.retrieval_only = (
            config.RETRIEVAL_ONLY if retrieval_only is None else retrieval_only
        )
        self.model_name = model_name or config.GEMINI_MODEL

    def recommend(self, prefs: UserPreferences) -> RecommendationResponse:
        request_id = str(uuid.uuid4())
        started = time.perf_counter()
        dataset_version = self._dataset_version()
        token_estimate: int | None = None
        cache_hit = False
        mode = "filter_only"
        model: str | None = None

        search = self.retrieval.search(prefs)
        warnings = list(search.warnings)
        shortlist = search.candidates
        shortlist_ids = [c.id for c in shortlist]

        if search.empty or not shortlist:
            latency_ms = (time.perf_counter() - started) * 1000
            message = search.empty_message or "No restaurants matched your preferences."
            response = RecommendationResponse(
                request_id=request_id,
                mode="filter_only",
                summary="",
                items=[],
                warnings=warnings,
                filters_applied=search.filters_applied,
                empty=True,
                empty_message=message,
                cache_hit=False,
                latency_ms=round(latency_ms, 2),
                model=None,
                dataset_version=dataset_version,
                shortlist_size=0,
                token_estimate=None,
            )
            self._log(response)
            return response

        token_estimate = self.integration.estimate_prompt_tokens(prefs, shortlist)
        cache_key = RecommendationCache.make_key(
            prefs,
            dataset_version=dataset_version or "unknown",
            shortlist_ids=shortlist_ids,
            model=self.model_name,
        )

        cached = None if self.retrieval_only else self.cache.get(cache_key)
        if cached is not None:
            cache_hit = True
            mode = str(cached.get("mode") or "gemini")
            model = cached.get("model")
            result = IntegrationResult(
                mode=mode if mode in {"gemini", "filter_only"} else "gemini",
                summary=str(cached.get("summary") or ""),
                items=[
                    RankedRecommendation.model_validate(item)
                    for item in cached.get("items") or []
                ],
                warnings=warnings + list(cached.get("warnings") or []),
                filters_applied=search.filters_applied,
                empty=False,
                shortlist_ids=shortlist_ids,
            )
        elif self.retrieval_only or not config.GEMINI_API_KEY:
            if not config.GEMINI_API_KEY and not self.retrieval_only:
                warnings.append("GEMINI_API_KEY missing; using filter-only mode.")
            result = filter_only_result(
                prefs,
                shortlist,
                warnings=warnings,
                filters_applied=search.filters_applied,
            )
            mode = "filter_only"
            model = None
        else:
            try:
                result = self.integration.rank_from_search(prefs, search)
                mode = result.mode
                model = self.model_name
                self.cache.set(
                    cache_key,
                    {
                        "mode": result.mode,
                        "summary": result.summary,
                        "items": [item.model_dump() for item in result.items],
                        "warnings": [],
                        "model": self.model_name,
                    },
                )
            except (GeminiConfigError, GeminiClientError, LLMParseError) as exc:
                logger.warning(
                    "request_id=%s Gemini failed (%s); degrading to filter_only",
                    request_id,
                    exc,
                )
                result = filter_only_result(
                    prefs,
                    shortlist,
                    warnings=[*warnings, f"LLM error: {exc}"],
                    filters_applied=search.filters_applied,
                )
                mode = "filter_only"
                model = self.model_name

        items = _with_match_reasons(prefs, result.items, shortlist)

        latency_ms = (time.perf_counter() - started) * 1000
        response = RecommendationResponse(
            request_id=request_id,
            mode=result.mode if result.mode in {"gemini", "filter_only"} else mode,  # type: ignore[arg-type]
            summary=result.summary,
            items=items,
            warnings=result.warnings,
            filters_applied=result.filters_applied or search.filters_applied,
            empty=result.empty,
            empty_message=result.empty_message,
            cache_hit=cache_hit,
            latency_ms=round(latency_ms, 2),
            model=model,
            dataset_version=dataset_version,
            shortlist_size=len(shortlist_ids),
            token_estimate=token_estimate,
        )
        self._log(response)
        return response

    def _dataset_version(self) -> str | None:
        try:
            with self.repository.connect() as conn:
                row = conn.execute(
                    "SELECT value FROM dataset_meta WHERE key = 'snapshot_version'"
                ).fetchone()
            if row is None:
                return config.DEFAULT_SNAPSHOT_VERSION
            return str(row["value"] if isinstance(row, sqlite3.Row) else row[0])
        except Exception:  # noqa: BLE001
            return config.DEFAULT_SNAPSHOT_VERSION

    @staticmethod
    def _log(response: RecommendationResponse) -> None:
        logger.info(
            "recommend request_id=%s mode=%s cache_hit=%s latency_ms=%.2f "
            "model=%s shortlist_size=%s items=%s token_estimate=%s empty=%s",
            response.request_id,
            response.mode,
            response.cache_hit,
            response.latency_ms,
            response.model,
            response.shortlist_size,
            len(response.items),
            response.token_estimate,
            response.empty,
        )


def _with_match_reasons(
    prefs: UserPreferences,
    items: list[RankedRecommendation],
    shortlist: list,
) -> list[RankedRecommendation]:
    by_id = {candidate.id: candidate for candidate in shortlist}
    enriched: list[RankedRecommendation] = []
    for item in items:
        reasons = build_match_reasons(prefs, by_id.get(item.restaurant_id))
        enriched.append(
            item.model_copy(update={"match_reasons": reasons or list(item.match_reasons)})
        )
    return enriched
