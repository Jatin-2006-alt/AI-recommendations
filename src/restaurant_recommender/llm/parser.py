"""Parse and validate Gemini ranking JSON with shortlist ID guardrails."""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

from pydantic import ValidationError

from restaurant_recommender.catalog.models import LLMRankingItem, LLMRankingResponse
from restaurant_recommender.llm.prompts import PromptBuilder

_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


class LLMParseError(ValueError):
    """Raised when Gemini output cannot be parsed into the ranking schema."""


def extract_json_object(raw: str) -> Any:
    text = (raw or "").strip()
    if not text:
        raise LLMParseError("Empty LLM response")

    fenced = _FENCE_RE.search(text)
    if fenced:
        text = fenced.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError as exc:
                raise LLMParseError(f"Invalid JSON from LLM: {exc}") from exc
        raise LLMParseError("LLM response did not contain a JSON object")


def parse_ranking_response(
    raw: str,
    *,
    allowed_ids: Iterable[int],
    top_n: int,
) -> tuple[LLMRankingResponse, list[str]]:
    """
    Parse Gemini JSON, drop unknown IDs, re-number ranks, cap at top_n.

    Returns (response, warnings).
    """
    allowed = {int(i) for i in allowed_ids}
    warnings: list[str] = []
    payload = extract_json_object(raw)

    try:
        parsed = LLMRankingResponse.model_validate(payload)
    except ValidationError as exc:
        raise LLMParseError(f"Ranking schema validation failed: {exc}") from exc

    cleaned: list[LLMRankingItem] = []
    seen_ids: set[int] = set()
    for item in sorted(parsed.rankings, key=lambda row: row.rank):
        if item.restaurant_id not in allowed:
            warnings.append(
                f"Dropped unknown restaurant_id={item.restaurant_id} not in shortlist."
            )
            continue
        if item.restaurant_id in seen_ids:
            warnings.append(
                f"Dropped duplicate restaurant_id={item.restaurant_id}."
            )
            continue
        explanation = item.explanation.strip()
        if not explanation:
            warnings.append(
                f"Dropped restaurant_id={item.restaurant_id} with empty explanation."
            )
            continue
        seen_ids.add(item.restaurant_id)
        cleaned.append(
            LLMRankingItem(
                restaurant_id=item.restaurant_id,
                rank=len(cleaned) + 1,
                explanation=explanation,
            )
        )
        if len(cleaned) >= top_n:
            break

    return (
        LLMRankingResponse(summary=(parsed.summary or "").strip(), rankings=cleaned),
        warnings,
    )


def backfill_rankings(
    response: LLMRankingResponse,
    *,
    ordered_ids: list[int],
    top_n: int,
    default_explanation: str | None = None,
) -> LLMRankingResponse:
    """Ensure we have up to top_n items using retrieval order when Gemini under-fills."""
    have = {item.restaurant_id for item in response.rankings}
    rankings = list(response.rankings)
    explanation = default_explanation or PromptBuilder().default_backfill_explanation()
    for restaurant_id in ordered_ids:
        if len(rankings) >= top_n:
            break
        if restaurant_id in have:
            continue
        rankings.append(
            LLMRankingItem(
                restaurant_id=restaurant_id,
                rank=len(rankings) + 1,
                explanation=explanation,
            )
        )
        have.add(restaurant_id)
    return LLMRankingResponse(summary=response.summary, rankings=rankings)