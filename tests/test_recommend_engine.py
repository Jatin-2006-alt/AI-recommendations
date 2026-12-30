from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from restaurant_recommender.catalog.models import UserPreferences
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.sqlite_writer import write_catalog
from restaurant_recommender.llm.client import GeminiClientError
from restaurant_recommender.llm.integration import IntegrationLayer
from restaurant_recommender.services.cache import RecommendationCache
from restaurant_recommender.services.recommend import RecommendationEngine


def _seed_db(tmp_path: Path) -> Path:
    frame = pd.DataFrame(
        [
            {
                "name": "Mid Italian Cafe",
                "city": "Bangalore",
                "neighborhood": "Indiranagar",
                "listed_in_city": "Indiranagar",
                "address": "Indiranagar, Bangalore",
                "rating": 4.5,
                "votes": 500,
                "cost_for_two": 700,
                "cuisines": ["Italian", "Cafe"],
                "rest_type": "Cafe",
                "online_order": 1,
                "book_table": 1,
                "url": "http://mid",
                "dish_liked": "Pizza",
                "source_row_hash": "e1",
                "usable": True,
            },
            {
                "name": "Cheap Italian",
                "city": "Bangalore",
                "neighborhood": "BTM",
                "listed_in_city": "BTM",
                "address": "BTM, Bangalore",
                "rating": 4.1,
                "votes": 80,
                "cost_for_two": 650,
                "cuisines": ["Italian"],
                "rest_type": "Quick Bites",
                "online_order": 1,
                "book_table": 0,
                "url": "http://cheap",
                "dish_liked": "Pasta",
                "source_row_hash": "e2",
                "usable": True,
            },
        ]
    )
    framed = assign_cost_bands(frame, min_city_rows=1)
    db = tmp_path / "catalog.db"
    write_catalog(framed, db, snapshot_version="vtest", force=True)
    return db


class FakeLLM:
    def __init__(self, responses: list[str] | None = None, *, fail: bool = False) -> None:
        self.responses = list(responses or [])
        self.fail = fail
        self.calls = 0

    def generate(self, *, system_instruction: str, user_message: str) -> str:
        self.calls += 1
        if self.fail:
            raise GeminiClientError("boom")
        if not self.responses:
            raise RuntimeError("no responses")
        return self.responses.pop(0)


def test_engine_filter_only_mode(tmp_path: Path):
    db = _seed_db(tmp_path)
    engine = RecommendationEngine(
        repository=RestaurantRepository(db),
        cache=RecommendationCache(tmp_path / "cache.db"),
        retrieval_only=True,
    )
    result = engine.recommend(
        UserPreferences(city="Bangalore", budget=700, cuisines=["Italian"], top_n=2)
    )
    assert result.mode == "filter_only"
    assert not result.empty
    assert result.request_id
    assert result.latency_ms >= 0
    assert len(result.items) <= 2
    assert result.items[0].explanation
    assert "Strong catalog match" not in result.items[0].explanation
    assert result.items[0].name.split()[0] in result.items[0].explanation or (
        "known for" in result.items[0].explanation.lower()
    )


def test_engine_uses_gemini_and_cache(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    shortlist = repo.search(
        UserPreferences(city="Bangalore", budget=700, cuisines=["Italian"])
    )
    rid = shortlist[0].id
    payload = json.dumps(
        {
            "summary": "Cached-worthy Italian picks.",
            "rankings": [
                {
                    "restaurant_id": rid,
                    "rank": 1,
                    "explanation": "Best Italian match for your budget.",
                }
            ],
        }
    )
    fake = FakeLLM([payload])
    integration = IntegrationLayer(repository=repo, llm_client=fake)
    cache = RecommendationCache(tmp_path / "cache.db", ttl_seconds=3600)
    engine = RecommendationEngine(
        repository=repo,
        integration=integration,
        cache=cache,
        retrieval_only=False,
        model_name="test-model",
    )

    # Force gemini path even if process env lacks key
    import restaurant_recommender.config as cfg

    previous = cfg.GEMINI_API_KEY
    cfg.GEMINI_API_KEY = "test-key"
    try:
        first = engine.recommend(
            UserPreferences(
                city="Bangalore",
                budget=700,
                cuisines=["Italian"],
                top_n=1,
            )
        )
        second = engine.recommend(
            UserPreferences(
                city="Bangalore",
                budget=700,
                cuisines=["Italian"],
                top_n=1,
            )
        )
    finally:
        cfg.GEMINI_API_KEY = previous

    assert first.mode == "gemini"
    assert first.cache_hit is False
    assert first.items[0].name
    assert second.cache_hit is True
    assert fake.calls == 1
    assert second.summary == first.summary


def test_engine_degrades_when_gemini_fails(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    fake = FakeLLM(fail=True)
    integration = IntegrationLayer(repository=repo, llm_client=fake)
    engine = RecommendationEngine(
        repository=repo,
        integration=integration,
        cache=RecommendationCache(tmp_path / "cache.db"),
        retrieval_only=False,
    )
    import restaurant_recommender.config as cfg

    previous = cfg.GEMINI_API_KEY
    cfg.GEMINI_API_KEY = "test-key"
    try:
        result = engine.recommend(
            UserPreferences(city="Bangalore", budget=700, cuisines=["Italian"], top_n=2)
        )
    finally:
        cfg.GEMINI_API_KEY = previous

    assert result.mode == "filter_only"
    assert result.items
    assert any("LLM error" in w or "filter-only" in w.lower() for w in result.warnings)


def test_cache_key_stable(tmp_path: Path):
    prefs = UserPreferences(city="Bangalore", budget=700, cuisines=["Italian"])
    key1 = RecommendationCache.make_key(
        prefs, dataset_version="v1", shortlist_ids=[3, 1, 2], model="m"
    )
    key2 = RecommendationCache.make_key(
        prefs, dataset_version="v1", shortlist_ids=[1, 2, 3], model="m"
    )
    assert key1 == key2
