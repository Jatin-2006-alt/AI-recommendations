from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from restaurant_recommender.catalog.models import UserPreferences
from restaurant_recommender.catalog.repository import RestaurantRepository
from restaurant_recommender.ingest.bands import assign_cost_bands
from restaurant_recommender.ingest.sqlite_writer import write_catalog
from restaurant_recommender.llm.client import (
    GeminiClient,
    GeminiClientError,
    GeminiConfigError,
)
from restaurant_recommender.llm.integration import IntegrationLayer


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
                "source_row_hash": "i1",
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
                "source_row_hash": "i2",
                "usable": True,
            },
        ]
    )
    framed = assign_cost_bands(frame, min_city_rows=1)
    db = tmp_path / "catalog.db"
    write_catalog(framed, db, snapshot_version="test", force=True)
    return db


class FakeLLM:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, str]] = []

    def generate(self, *, system_instruction: str, user_message: str) -> str:
        self.calls.append(
            {"system_instruction": system_instruction, "user_message": user_message}
        )
        if not self.responses:
            raise RuntimeError("No fake responses left")
        return self.responses.pop(0)


def test_gemini_client_requires_api_key(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("restaurant_recommender.config.GEMINI_API_KEY", "")
    with pytest.raises(GeminiConfigError):
        GeminiClient(api_key="")


def test_integration_skips_llm_when_shortlist_empty(tmp_path: Path):
    db = _seed_db(tmp_path)
    fake = FakeLLM([])
    layer = IntegrationLayer(
        repository=RestaurantRepository(db),
        llm_client=fake,
    )
    result = layer.rank(UserPreferences(city="Delhi", budget=500))
    assert result.empty
    assert fake.calls == []
    assert result.empty_message


def test_integration_ranks_with_mocked_gemini(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    # Discover real IDs from seed search
    shortlist = repo.search(
        UserPreferences(city="Bangalore", budget=800, cuisines=["Italian"])
    )
    assert shortlist
    first_id = shortlist[0].id
    second_id = shortlist[1].id if len(shortlist) > 1 else shortlist[0].id

    payload = {
        "summary": "Italian spots that fit a medium budget.",
        "rankings": [
            {
                "restaurant_id": 99999,
                "rank": 1,
                "explanation": "Should be dropped.",
            },
            {
                "restaurant_id": first_id,
                "rank": 2,
                "explanation": "Best rating match for Italian on a medium budget.",
            },
            {
                "restaurant_id": second_id,
                "rank": 3,
                "explanation": "Solid quick option with good value.",
            },
        ],
    }
    fake = FakeLLM([json.dumps(payload)])
    layer = IntegrationLayer(repository=repo, llm_client=fake)
    result = layer.rank(
        UserPreferences(
            city="Bangalore",
            budget=800,
            cuisines=["Italian"],
            top_n=2,
        )
    )

    assert not result.empty
    assert result.mode == "gemini"
    assert result.summary.startswith("Italian spots")
    assert len(result.items) == 2
    assert result.items[0].restaurant_id == first_id
    assert result.items[0].explanation
    assert result.items[0].name
    assert result.items[0].cuisines_display
    assert any("99999" in w for w in result.warnings)
    assert len(fake.calls) == 1


def test_integration_does_not_retry_on_capacity_error(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)

    class FailLLM:
        def __init__(self) -> None:
            self.calls = 0

        def generate(self, *, system_instruction: str, user_message: str) -> str:
            self.calls += 1
            raise GeminiClientError(
                "Gemini API call failed: 503 UNAVAILABLE. high demand"
            )

    fake = FailLLM()
    layer = IntegrationLayer(repository=repo, llm_client=fake)
    with pytest.raises(GeminiClientError):
        layer.rank(
            UserPreferences(city="Bangalore", budget=800, cuisines=["Italian"], top_n=1)
        )
    assert fake.calls == 1


def test_integration_retries_on_malformed_json(tmp_path: Path):
    db = _seed_db(tmp_path)
    repo = RestaurantRepository(db)
    shortlist = repo.search(
        UserPreferences(city="Bangalore", budget=800, cuisines=["Italian"])
    )
    rid = shortlist[0].id
    good = json.dumps(
        {
            "summary": "Recovered",
            "rankings": [
                {
                    "restaurant_id": rid,
                    "rank": 1,
                    "explanation": "Recovered after retry.",
                }
            ],
        }
    )
    fake = FakeLLM(["TOTALLY NOT JSON", good])
    layer = IntegrationLayer(repository=repo, llm_client=fake)
    result = layer.rank(
        UserPreferences(city="Bangalore", budget=800, cuisines=["Italian"], top_n=1)
    )
    assert result.items[0].explanation == "Recovered after retry."
    assert len(fake.calls) == 2
    assert "valid JSON" in fake.calls[1]["user_message"]
