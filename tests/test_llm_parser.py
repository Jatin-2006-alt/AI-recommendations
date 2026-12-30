import json

import pytest

from restaurant_recommender.llm.parser import (
    LLMParseError,
    backfill_rankings,
    extract_json_object,
    parse_ranking_response,
)


def test_extract_json_plain_and_fenced():
    payload = {"summary": "ok", "rankings": []}
    assert extract_json_object(json.dumps(payload))["summary"] == "ok"
    fenced = "```json\n" + json.dumps(payload) + "\n```"
    assert extract_json_object(fenced)["summary"] == "ok"


def test_extract_json_rejects_garbage():
    with pytest.raises(LLMParseError):
        extract_json_object("not json at all")


def test_parse_drops_unknown_and_duplicate_ids():
    raw = json.dumps(
        {
            "summary": "Top picks",
            "rankings": [
                {"restaurant_id": 1, "rank": 2, "explanation": "Great Italian."},
                {"restaurant_id": 999, "rank": 1, "explanation": "Hallucinated."},
                {"restaurant_id": 1, "rank": 3, "explanation": "Duplicate."},
                {"restaurant_id": 2, "rank": 4, "explanation": "Also good."},
            ],
        }
    )
    parsed, warnings = parse_ranking_response(raw, allowed_ids=[1, 2], top_n=5)
    assert [r.restaurant_id for r in parsed.rankings] == [1, 2]
    assert parsed.rankings[0].rank == 1
    assert parsed.rankings[1].rank == 2
    assert any("999" in w for w in warnings)
    assert any("duplicate" in w.lower() for w in warnings)


def test_parse_caps_at_top_n():
    raw = json.dumps(
        {
            "summary": "Many",
            "rankings": [
                {"restaurant_id": i, "rank": i, "explanation": f"Pick {i}"}
                for i in range(1, 8)
            ],
        }
    )
    parsed, _ = parse_ranking_response(raw, allowed_ids=list(range(1, 8)), top_n=3)
    assert len(parsed.rankings) == 3


def test_parse_drops_empty_explanation():
    raw = json.dumps(
        {
            "summary": "",
            "rankings": [
                {"restaurant_id": 1, "rank": 1, "explanation": "   "},
                {"restaurant_id": 2, "rank": 2, "explanation": "Solid choice."},
            ],
        }
    )
    parsed, warnings = parse_ranking_response(raw, allowed_ids=[1, 2], top_n=5)
    assert [r.restaurant_id for r in parsed.rankings] == [2]
    assert warnings


def test_backfill_rankings_fills_to_top_n():
    from restaurant_recommender.catalog.models import LLMRankingItem, LLMRankingResponse

    partial = LLMRankingResponse(
        summary="Partial",
        rankings=[
            LLMRankingItem(restaurant_id=5, rank=1, explanation="Best fit."),
        ],
    )
    filled = backfill_rankings(partial, ordered_ids=[5, 7, 9], top_n=3)
    assert [r.restaurant_id for r in filled.rankings] == [5, 7, 9]
    assert filled.rankings[1].rank == 2
